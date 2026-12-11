"""Checks that the numbers quoted in the README and the executive memo still match the result
tables in reports/tables/. The prose is written by hand, so a rerun that changes a result
must fail here until the text is updated.

Needs only the committed CSVs, not the database, so it runs on a fresh clone.

Usage:
    uv run pytest tests/test_docs.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables"
README = (ROOT / "README.md").read_text(encoding="utf-8")
MEMO = (ROOT / "reports" / "executive_memo.md").read_text(encoding="utf-8")


def table(name: str) -> pd.DataFrame:
    return pd.read_csv(TABLES / f"{name}.csv")


def odds_ratio(model: str, term: str) -> pd.Series:
    t = table("stats_odds_ratios")
    return t[(t["model"] == model) & (t["term"] == term)].iloc[0]


def pct(x: float, digits: int = 0) -> str:
    return f"{100 * x:.{digits}f}%"


def quoted(text: str, *snippets: str) -> None:
    missing = [s for s in snippets if s not in text]
    assert not missing, f"not found in text: {missing}"


# --- customers ---------------------------------------------------------------------------------

def test_repeat_rate_and_gmv_share():
    r = table("12_repeat_purchase_summary").iloc[0]
    rate, share = f"**{r['repeat_rate_pct']:.1f}%**", f"**{r['repeat_gmv_share_pct']:.1f}%**"
    quoted(README, f"{rate} of {int(r['customers']):,} customers", f"{share} of GMV")
    quoted(MEMO, f"Only {rate} of customers", f"bring only {share} of GMV")


def test_late_first_order_vs_repeat():
    risk = table("stats_revenue_at_risk").iloc[0]
    quoted(MEMO, f"({risk['repeat_rate_late_pct']:.1f}% against {risk['repeat_rate_on_time_pct']:.1f}%, "
                 f"p = {risk['z_test_p_value']:.3f})",
           f"about {risk['lost_repeat_customers']:.0f} repeat customers")
    r = odds_ratio("repeat_purchase", "first_late")
    ci = f"95% CI {r['ci_low']:.2f}–{r['ci_high']:.2f}, p = {r['p_value']:.2f}"
    quoted(README, f"OR {r['odds_ratio']:.2f}, {ci}")
    quoted(MEMO, f"odds ratio {r['odds_ratio']:.2f}, {ci}")
    assert r["p_value"] > 0.05, "the memo says this effect is not significant"


def test_first_bad_review_vs_repeat():
    r = odds_ratio("repeat_purchase_review", "first_bad_review")
    quoted(MEMO, f"odds ratio {r['odds_ratio']:.2f}, 95% CI {r['ci_low']:.2f}–{r['ci_high']:.2f}, "
                 f"p = {r['p_value']:.2f}")


def test_lost_high_value_segment():
    seg = table("18_rfm_segments").set_index("segment").loc["Lost - high value (win-back)"]
    quoted(MEMO, f"{int(seg['customers']):,} customers ({seg['customer_share_pct']:.0f}%)",
           f"the {int(seg['customers']):,} lost high-value customers")


# --- delivery and reviews ----------------------------------------------------------------------

def test_after_arrival_odds_ratio():
    r = odds_ratio("bad_review_after_arrival", "late")
    quoted(README, f"odds ratio **{r['odds_ratio']:.1f}** (95% CI {r['ci_low']:.1f}–{r['ci_high']:.1f})")
    quoted(MEMO, f"**{r['odds_ratio']:.1f} times the odds**")


def test_worst_state_vs_sao_paulo():
    s = table("15_delivery_by_state").set_index("customer_state")["late_rate_pct"]
    assert s.idxmax() == "AL"
    quoted(README, f"AL **{s['AL']:.1f}%**, SP **{s['SP']:.1f}%**")
    quoted(MEMO, f"AL at **{s['AL']:.1f}%**", f"SP at **{s['SP']:.1f}%**")


# --- sellers -----------------------------------------------------------------------------------

def test_seller_tiers():
    tiers = table("16_seller_scorecard").set_index("tier")
    d = tiers.loc["D - at risk"]
    quoted(README, f"At-risk sellers ({int(d['sellers'])})",
           f"late on **{d['avg_late_rate_pct']:.0f}%**",
           f"ship-by date on **{d['avg_missed_ship_limit_pct']:.0f}%**")
    for tier, r in tiers.iterrows():
        quoted(MEMO, f"| {tier} | {int(r['sellers'])} | {r['revenue_share_pct']:.1f}% | {r['avg_review']:.2f} | "
                     f"{r['avg_late_rate_pct']:.1f}% | {r['avg_missed_ship_limit_pct']:.1f}% | "
                     f"{r['avg_days_to_ship']:.1f} |")


# --- late-delivery model -----------------------------------------------------------------------

def test_model_results():
    m = table("late_model_metrics").set_index(["split", "model"])
    trees = m.loc[("test", "gradient-boosted trees")]
    logistic = m.loc[("test", "logistic regression")]
    recall, precision = pct(trees["recall_top10pct"]), pct(trees["precision_top10pct"])
    quoted(README, f"**{recall}**, with **{precision}** of flagged orders late "
                   f"(base rate {pct(trees['late_rate'], 1)})",
           f"({pct(logistic['recall_top10pct'])} of late orders caught)")
    quoted(MEMO, f"it finds **{recall}** of the late ones")
    # The README keeps the validation choice even though logistic regression won on test.
    valid = m.loc["validation"]
    assert valid["pr_auc"].idxmax() == "gradient-boosted trees"
    assert logistic["pr_auc"] > trees["pr_auc"]


@pytest.mark.parametrize("month", ["2018-02", "2018-03"])
def test_wave_months_do_not_beat_calm_months_on_lift(month):
    # The docs say the model's lift over random is about the same in bad and calm months.
    by_month = table("late_model_by_month").set_index("month")
    assert by_month.loc[month, "pr_auc_lift"] < by_month["pr_auc_lift"].max()
    assert by_month.loc["2018-08", "pr_auc_lift"] < 1.1, "the docs say August was no better than random"
