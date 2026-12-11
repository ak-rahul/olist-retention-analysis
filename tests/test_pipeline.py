"""Checks on the built database: keys, joins, business rules, headline numbers, and the
leakage rules of the late-delivery features.

Needs data/olist.duckdb (run src/build_db.py first); every test is skipped without it.

Usage:
    uv run pytest
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "olist.duckdb"
SQL = ROOT / "sql"

pytestmark = pytest.mark.skipif(not DB.exists(), reason="data/olist.duckdb not built")

# Quality checks that are allowed to find rows; the note in 02_quality_checks.sql explains each.
EXPECTED_NONZERO = {
    "orders with no items",
    "orders with no payment",
    "delivered orders missing delivery date",
    "orders with more than one review",
    "payment total differs from items + freight by > 1 BRL",
    "products with no category",
}


@pytest.fixture(scope="module")
def con():
    c = duckdb.connect(str(DB), read_only=True)
    yield c
    c.close()


def scalar(con, sql: str):
    return con.execute(sql).fetchone()[0]


@pytest.fixture(scope="module")
def features(con) -> pd.DataFrame:
    return con.execute((SQL / "ml" / "20_late_delivery_features.sql").read_text(encoding="utf-8")).df()


# --- keys and joins ---------------------------------------------------------------------------

@pytest.mark.parametrize("table, key", [
    ("fct_orders", "order_id"),
    ("dim_customer", "customer_unique_id"),
    ("fct_seller", "seller_id"),
])
def test_primary_keys_are_unique(con, table, key):
    assert scalar(con, f"SELECT count(*) - count(DISTINCT {key}) FROM {table}") == 0


def test_every_valid_order_has_a_customer_and_a_seller(con):
    assert scalar(con, """
        SELECT count(*) FROM fct_orders o
        LEFT JOIN dim_customer c USING (customer_unique_id)
        WHERE o.is_valid_sale AND c.customer_unique_id IS NULL""") == 0
    assert scalar(con, """
        SELECT count(*) FROM fct_orders o
        LEFT JOIN fct_seller s ON s.seller_id = o.main_seller_id
        WHERE o.is_valid_sale AND s.seller_id IS NULL""") == 0


def test_quality_checks_only_flag_expected_issues(con):
    checks = con.execute((SQL / "02_quality_checks.sql").read_text(encoding="utf-8")).df()
    unexpected = checks[(checks["problem_rows"] > 0) & ~checks["check_name"].isin(EXPECTED_NONZERO)]
    assert unexpected.empty, unexpected.to_string()


# --- business rules ---------------------------------------------------------------------------

def test_valid_sales_fall_inside_the_analysis_window(con):
    lo, hi = con.execute("""
        SELECT min(order_purchase_ts), max(order_purchase_ts)
        FROM fct_orders WHERE is_valid_sale""").fetchone()
    assert lo >= pd.Timestamp("2017-01-01")
    assert hi < pd.Timestamp("2018-09-01")


def test_late_flag_exists_only_for_delivered_orders(con):
    assert scalar(con, """
        SELECT count(*) FROM fct_orders
        WHERE (is_late IS NULL) <> (NOT is_delivered)""") == 0


def test_customer_order_seq_counts_valid_sales_only(con):
    assert scalar(con, "SELECT count(*) FROM fct_orders WHERE NOT is_valid_sale AND customer_order_seq IS NOT NULL") == 0
    assert scalar(con, """
        SELECT count(*) FROM fct_orders f JOIN dim_customer d ON f.order_id = d.first_order_id
        WHERE f.customer_order_seq IS DISTINCT FROM 1""") == 0
    assert scalar(con, """
        SELECT count(*) FROM dim_customer d
        WHERE n_orders <> (SELECT max(customer_order_seq) FROM fct_orders f
                           WHERE f.customer_unique_id = d.customer_unique_id)""") == 0


def test_gmv_is_items_plus_freight(con):
    assert scalar(con, """
        SELECT count(*) FROM fct_orders
        WHERE is_valid_sale AND abs(gmv - (items_value + freight_value)) > 0.005""") == 0


def test_lateness_buckets_cover_every_delivered_reviewed_order(con):
    buckets = con.execute(
        (SQL / "analysis" / "13_late_delivery_vs_review.sql").read_text(encoding="utf-8")).df()
    expected = scalar(con, """
        SELECT count(*) FROM fct_orders
        WHERE is_valid_sale AND is_delivered AND review_score IS NOT NULL""")
    assert buckets["orders"].sum() == expected
    assert buckets["share_of_orders_pct"].sum() == pytest.approx(100, abs=0.05)


# --- headline numbers quoted in the README and memo --------------------------------------------

def test_headline_numbers(con):
    orders, customers = con.execute("""
        SELECT count(*), count(DISTINCT customer_unique_id)
        FROM fct_orders WHERE is_valid_sale""").fetchone()
    assert orders == 97_905
    assert customers == 94_703
    repeat = scalar(con, "SELECT avg(is_repeat::INTEGER) FROM dim_customer")
    assert repeat == pytest.approx(0.0214, abs=0.0005)
    late = scalar(con, """
        SELECT avg(is_late::INTEGER) FROM fct_orders WHERE is_valid_sale AND is_delivered""")
    assert late == pytest.approx(0.0679, abs=0.0005)


def test_repeat_needs_an_order_24_hours_after_the_first(con):
    # Orders split across checkouts in one shopping trip must not make a customer "repeat".
    wrong = scalar(con, """
        SELECT count(*) FROM dim_customer d
        WHERE d.is_repeat <> EXISTS (
            SELECT 1 FROM fct_orders o
            WHERE o.is_valid_sale AND o.customer_unique_id = d.customer_unique_id
              AND o.order_purchase_ts >= d.first_purchase_ts + INTERVAL 24 HOUR)""")
    assert wrong == 0
    same_day_only = scalar(con, "SELECT count(*) FROM dim_customer WHERE n_orders > 1 AND NOT is_repeat")
    assert same_day_only > 0


def test_review_timing_flag(con):
    missing = scalar(con, """
        SELECT count(*) FROM fct_orders
        WHERE is_delivered AND review_score IS NOT NULL AND review_before_delivery IS NULL""")
    assert missing == 0
    share = scalar(con, """
        SELECT avg(review_before_delivery::INTEGER) FROM fct_orders
        WHERE is_valid_sale AND is_late AND review_score IS NOT NULL""")
    assert share == pytest.approx(0.745, abs=0.005)


def test_seller_measures_count_each_order_once(con):
    n_orders = scalar(con, "SELECT sum(n_orders) FROM fct_seller")
    pairs = scalar(con, """
        SELECT count(*) FROM (SELECT DISTINCT i.order_id, i.seller_id FROM order_items i
                              JOIN fct_orders o USING (order_id) WHERE o.is_valid_sale)""")
    assert n_orders == pairs


# --- late-delivery features: no information from after checkout ---------------------------------

FORBIDDEN = {"delivery_days", "days_late", "review_score", "is_bad_review", "has_comment",
             "delivered_customer_ts", "delivered_carrier_ts"}


def test_features_cover_every_delivered_valid_order(con, features):
    expected = scalar(con, "SELECT count(*) FROM fct_orders WHERE is_valid_sale AND is_delivered")
    assert len(features) == expected
    assert features["order_id"].is_unique


def test_features_hold_no_post_checkout_columns(features):
    assert FORBIDDEN.isdisjoint(features.columns)


def test_seller_history_only_counts_orders_delivered_before_purchase(con, features):
    orders = con.execute("""
        SELECT f.order_id, f.main_seller_id, f.order_purchase_ts, o.delivered_customer_ts,
               f.is_late::INTEGER AS is_late
        FROM fct_orders f JOIN orders o USING (order_id)
        WHERE f.is_valid_sale AND f.is_delivered""").df()
    sample = features.sample(200, random_state=0).merge(
        orders[["order_id", "main_seller_id"]], on="order_id")
    for row in sample.itertuples():
        prior = orders[(orders["main_seller_id"] == row.main_seller_id)
                       & (orders["delivered_customer_ts"] < row.order_purchase_ts)]
        assert row.seller_prior_delivered == len(prior)
        if len(prior):
            assert row.seller_prior_late_rate == pytest.approx(prior["is_late"].mean())
        else:
            assert np.isnan(row.seller_prior_late_rate)


def test_recent_late_rate_uses_only_earlier_days(con, features):
    delivered = con.execute("""
        SELECT f.customer_state, o.delivered_customer_ts::DATE AS dd, f.is_late::INTEGER AS is_late
        FROM fct_orders f JOIN orders o USING (order_id)
        WHERE f.is_valid_sale AND f.is_delivered""").df()
    delivered["dd"] = pd.to_datetime(delivered["dd"])
    sample = features.sample(100, random_state=1)
    for row in sample.itertuples():
        day = row.order_purchase_ts.normalize()
        window = delivered[(delivered["customer_state"] == row.customer_state)
                           & (delivered["dd"] >= day - pd.Timedelta(days=14))
                           & (delivered["dd"] < day)]
        if len(window):
            assert row.state_recent_late_rate == pytest.approx(window["is_late"].mean())
        else:
            assert pd.isna(row.state_recent_late_rate)
