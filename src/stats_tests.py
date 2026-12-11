"""Statistical tests behind the two headline claims.

1. Late delivery raises the chance of a bad (1-2 star) review.
   - chi-square test on late vs on-time x bad vs not-bad review
   - logistic regression controlling for basket size, freight share,
     multi-seller orders, customer state and purchase month
   - the same regression on reviews written after the parcel arrived only.
     Olist asks for the review around the promised date, so most late orders are
     reviewed while the parcel is still on its way; the full-sample odds ratio
     mixes "the parcel came late" with "the parcel has not come yet".
2. Does a late first order lower the chance that the customer ever buys again?
   A repeat is another order 24+ hours after the first (dim_customer.is_repeat).
   - two-proportion z-test
   - logistic regression with state, cohort month and first-order value as controls.
     The first review is left out of this model: a late order is a main cause of a bad
     review, so controlling for the review would hide part of the effect of lateness.
   - a second regression for the first review itself, with lateness as a control
     (lateness comes before the review, so it is a confounder there, not a mediator).
   Sample: first orders before 2018-03 with a review and a positive value, so it is a little
   smaller than sql/analysis/14_first_experience_vs_repurchase.sql, which keeps unreviewed ones.
3. A rough revenue-at-risk estimate from (2).

Usage:
    uv run python src/stats_tests.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.stats import chi2_contingency
from statsmodels.stats.proportion import proportions_ztest

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "olist.duckdb"
OUT = ROOT / "reports" / "tables"


def odds_ratio_table(model, terms: list[str]) -> pd.DataFrame:
    ci = model.conf_int()
    rows = []
    for t in terms:
        rows.append({
            "term": t,
            "odds_ratio": np.exp(model.params[t]),
            "ci_low": np.exp(ci.loc[t, 0]),
            "ci_high": np.exp(ci.loc[t, 1]),
            "p_value": model.pvalues[t],
        })
    return pd.DataFrame(rows)


def group_small_states(df: pd.DataFrame, min_rows: int = 300) -> pd.DataFrame:
    """Fold states with few rows into 'other'; tiny states with no positives
    make the logistic regression fail to converge (perfect separation)."""
    counts = df["customer_state"].value_counts()
    small = counts[counts < min_rows].index
    df["customer_state"] = df["customer_state"].where(~df["customer_state"].isin(small), "other")
    return df


def analyse_late_vs_review(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    df = con.execute("""
        SELECT is_late::INTEGER AS late, is_bad_review::INTEGER AS bad_review,
               n_items, (n_sellers > 1)::INTEGER AS multi_seller,
               ln(gmv) AS log_gmv, freight_share,
               customer_state, strftime(purchase_month, '%Y-%m') AS month,
               review_before_delivery::INTEGER AS reviewed_in_transit
        FROM fct_orders
        WHERE is_valid_sale AND is_delivered AND review_score IS NOT NULL
          AND gmv > 0
        ORDER BY order_id  -- fixed row order, so the fitted numbers are identical run to run
    """).df().pipe(group_small_states)

    print("\n## 1. Late delivery vs bad review (1-2 stars)")
    rates = df.groupby("late")["bad_review"].agg(["count", "mean"])
    rates.index = ["on time", "late"]
    print(rates.rename(columns={"count": "orders", "mean": "bad_review_rate"}).to_string())

    table = pd.crosstab(df["late"], df["bad_review"])
    chi2, p, dof, _ = chi2_contingency(table)
    print(f"chi-square = {chi2:,.1f}, dof = {dof}, p = {p:.2e}")

    timing = df.groupby(["late", "reviewed_in_transit"])["bad_review"].agg(["count", "mean"])
    print("By review timing (reviewed_in_transit = review written before the parcel arrived):")
    print(timing.rename(columns={"count": "orders", "mean": "bad_review_rate"}).to_string())

    formula = ("bad_review ~ late + n_items + multi_seller + log_gmv + freight_share"
               " + C(customer_state) + C(month)")
    terms = ["late", "multi_seller", "n_items", "log_gmv", "freight_share"]
    out = []
    for label, part in [("bad_review_all", df),
                        ("bad_review_after_arrival", df[df["reviewed_in_transit"] == 0])]:
        model = smf.logit(formula, data=part).fit(disp=False, maxiter=500)
        ors = odds_ratio_table(model, terms)
        print(f"Logistic regression, {label} ({len(part):,} orders; controls: state, month):")
        print(ors.to_string(index=False, float_format=lambda x: f"{x:.3g}"))
        ors.insert(0, "model", label)
        out.append(ors)
    return pd.concat(out)


def analyse_first_order_vs_repeat(con: duckdb.DuckDBPyConnection) -> tuple[pd.DataFrame, dict]:
    df = con.execute("""
        SELECT is_repeat::INTEGER AS repeat, first_order_late::INTEGER AS first_late,
               (first_order_review <= 2)::INTEGER AS first_bad_review,
               ln(first_order_gmv) AS log_first_gmv,
               customer_state, strftime(cohort_month, '%Y-%m') AS cohort,
               lifetime_gmv - first_order_gmv AS follow_on_gmv
        FROM dim_customer
        WHERE cohort_month < DATE '2018-03-01'
          AND first_order_late IS NOT NULL
          AND first_order_review IS NOT NULL
          AND first_order_gmv > 0
        ORDER BY customer_unique_id
    """).df().pipe(group_small_states)

    print("\n## 2. Late first order vs ever buying again (first orders before 2018-03)")
    grp = df.groupby("first_late")["repeat"].agg(["count", "sum", "mean"])
    grp.index = ["on time", "late"]
    print(grp.rename(columns={"count": "customers", "sum": "repeaters", "mean": "repeat_rate"}).to_string())

    z, p = proportions_ztest(count=grp["sum"].values, nobs=grp["count"].values)
    print(f"two-proportion z = {z:.2f}, p = {p:.4f}")

    controls = " + log_first_gmv + C(customer_state) + C(cohort)"
    out = []
    for label, formula, terms in [
        ("repeat_purchase", "repeat ~ first_late" + controls, ["first_late", "log_first_gmv"]),
        ("repeat_purchase_review", "repeat ~ first_bad_review + first_late" + controls,
         ["first_bad_review"]),
    ]:
        model = smf.logit(formula, data=df).fit(disp=False, maxiter=500)
        ors = odds_ratio_table(model, terms)
        print(f"Logistic regression, {label} (controls: first-order value, state, cohort month"
              f"{', first order late' if 'first_bad_review' in formula else ''}):")
        print(ors.to_string(index=False, float_format=lambda x: f"{x:.3g}"))
        ors.insert(0, "model", label)
        out.append(ors)
    ors = pd.concat(out)

    # Revenue at risk: customers whose first order was late, had they come back
    # at the on-time rate, spending what an average repeater spends after the first order.
    on_time_rate = grp.loc["on time", "mean"]
    late_rate = grp.loc["late", "mean"]
    n_late = int(grp.loc["late", "count"])
    lost_repeaters = n_late * (on_time_rate - late_rate)
    follow_on = df.loc[df["repeat"] == 1, "follow_on_gmv"].mean()
    risk = {
        "late_first_order_customers": n_late,
        "repeat_rate_on_time_pct": round(100 * on_time_rate, 2),
        "repeat_rate_late_pct": round(100 * late_rate, 2),
        "z_test_p_value": p,
        "lost_repeat_customers": round(lost_repeaters, 1),
        "avg_follow_on_gmv_per_repeater": round(follow_on, 2),
        "follow_on_gmv_lost": round(lost_repeaters * follow_on, 0),
    }
    print("Revenue at risk (cohorts Jan 2017 - Feb 2018):")
    for k, v in risk.items():
        print(f"  {k:<32} {v}")
    return ors, risk


def main() -> int:
    if not DB.exists():
        print("Database not found. Run: uv run python src/build_db.py")
        return 1

    con = duckdb.connect(str(DB), read_only=True)
    ors1 = analyse_late_vs_review(con)
    ors2, risk = analyse_first_order_vs_repeat(con)
    con.close()

    OUT.mkdir(parents=True, exist_ok=True)
    pd.concat([ors1, ors2]).to_csv(OUT / "stats_odds_ratios.csv", index=False)
    pd.DataFrame([risk]).to_csv(OUT / "stats_revenue_at_risk.csv", index=False)
    print(f"\nSaved to {OUT.relative_to(ROOT)}/stats_*.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
