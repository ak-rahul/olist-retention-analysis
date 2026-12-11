"""Draw the report figures from reports/tables/*.csv into reports/figures/.

Run src/run_analysis.py first.

Usage:
    uv run python src/make_charts.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables"
FIGS = ROOT / "reports" / "figures"

# Palette (light mode)
BLUE = "#257de0"
ORANGE = "#f47230"
BLUE_LIGHT = "#84b9f3"
CRITICAL = "#dc3c3d"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SEQ_BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "text.color": INK,
    "axes.edgecolor": AXIS,
    "axes.labelcolor": INK_2,
    "axes.titlecolor": INK,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "xtick.color": INK_2,
    "ytick.color": INK_2,
    "figure.dpi": 150,
    "savefig.bbox": "tight",
    "savefig.facecolor": "white",
})


def save(fig: plt.Figure, name: str) -> None:
    out = FIGS / name
    fig.savefig(out)
    plt.close(fig)
    print(f"  {out.relative_to(ROOT)}")


def fig_monthly(df: pd.DataFrame) -> None:
    df = df.copy()
    df["month"] = pd.to_datetime(df["purchase_month"])
    labels = df["month"].dt.strftime("%b\n%y")
    x = np.arange(len(df))

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6.2), sharex=True,
                                   gridspec_kw={"height_ratios": [3, 2], "hspace": 0.35})
    ax1.bar(x, df["gmv"] / 1e6, color=BLUE, width=0.72)
    ax1.set_title("Monthly GMV (million BRL)")
    ax1.grid(axis="x", visible=False)
    peak = df["gmv"].idxmax()
    ax1.annotate("Black Friday\nNov 2017", (x[peak], df["gmv"][peak] / 1e6),
                 xytext=(0, 8), textcoords="offset points", ha="center", fontsize=9, color=INK_2)

    ax2.plot(x, df["late_rate_pct"], color=CRITICAL, linewidth=2, marker="o", markersize=4)
    ax2.set_title("Share of delivered orders that arrived late (%)")
    ax2.set_ylim(0, df["late_rate_pct"].max() * 1.3)
    ax2.grid(axis="x", visible=False)
    for i in df.index[df["late_rate_pct"] >= 12]:
        ax2.annotate(f"{df['late_rate_pct'][i]:.0f}%", (x[i], df["late_rate_pct"][i]),
                     xytext=(0, 7), textcoords="offset points", ha="center", fontsize=9)
    ax2.set_xticks(x, labels, fontsize=8)
    fig.suptitle("Sales grew fast in 2017 and flattened in 2018; delivery broke down twice",
                 x=0.125, ha="left", fontsize=12, fontweight="bold", y=0.99)
    save(fig, "01_monthly_gmv_and_late_rate.png")


def fig_lateness(df: pd.DataFrame) -> None:
    """Bad-review rate by lateness, split by whether the review was written after the
    parcel arrived or while it was still on its way. Groups with < 50 reviews are left out."""
    df = df.copy()
    df["label"] = df["lateness_bucket"].str.slice(3).str.replace(" days ", " days\n", regex=False)
    x = np.arange(len(df))
    w = 0.38
    MIN_N = 50
    series = [
        ("Reviewed after the parcel arrived", "bad_review_pct_after_arrival",
         "orders_reviewed_after_arrival", BLUE, -w / 2),
        ("Reviewed while the parcel was still on its way", "bad_review_pct_before_arrival",
         "orders_reviewed_before_arrival", ORANGE, w / 2),
    ]

    fig, ax = plt.subplots(figsize=(10, 5.2))
    for name, col, ncol, color, dx in series:
        keep = df[ncol] >= MIN_N
        vals = df[col].where(keep)
        ax.bar(x[keep] + dx, vals[keep], width=w - 0.03, color=color, label=name)
        for xi, v in zip(x[keep] + dx, vals[keep]):
            ax.annotate(f"{v:.0f}%", (xi, v), xytext=(0, 3), textcoords="offset points",
                        ha="center", fontsize=8.5, color=INK)
    def pct(v: float) -> str:
        return "<1%" if 0 < v < 1 else ">99%" if 99 < v < 100 else f"{v:.0f}%"

    for xi, share in zip(x, df["reviewed_before_arrival_pct"]):
        ax.annotate(f"{pct(share)} reviewed\nbefore arrival", (xi, 0), xytext=(0, -46),
                    textcoords="offset points", ha="center", fontsize=7.5, color=INK_2)
    ax.set_xticks(x, df["label"], fontsize=9)
    ax.set_ylabel("Orders with a 1-2 star review (%)")
    ax.set_ylim(0, 95)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    ax.set_title("Most bad reviews of late orders are written before the parcel arrives\n"
                 "1-2 star review rate by arrival vs the promised date, split by when the review\n"
                 "was written (groups with fewer than 50 reviews hidden)", fontsize=11)
    save(fig, "02_lateness_vs_bad_review.png")


def fig_cohorts(df: pd.DataFrame) -> None:
    df = df[(df["months_since_first"].between(1, 12))].copy()
    df["cohort"] = pd.to_datetime(df["cohort_month"]).dt.strftime("%b %Y")
    order = pd.to_datetime(df["cohort_month"]).sort_values().dt.strftime("%b %Y").unique()
    grid = df.pivot(index="cohort", columns="months_since_first", values="retention_pct")
    grid = grid.reindex(index=order, columns=range(1, 13))
    # Mask cells the data cannot have seen yet (window ends Aug 2018).
    last = pd.Timestamp("2018-08-01")
    for c in grid.index:
        start = pd.Timestamp(pd.to_datetime(c, format="%b %Y"))
        for m in grid.columns:
            if start + pd.DateOffset(months=m) > last:
                grid.loc[c, m] = np.nan
            elif pd.isna(grid.loc[c, m]):
                grid.loc[c, m] = 0.0

    cmap = LinearSegmentedColormap.from_list("seq_blue", SEQ_BLUE)
    cmap.set_bad("#f9f9f9")
    fig, ax = plt.subplots(figsize=(10, 7))
    im = ax.imshow(grid.values, cmap=cmap, aspect="auto", vmin=0, vmax=0.8)
    for i in range(grid.shape[0]):
        for j in range(grid.shape[1]):
            v = grid.values[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.5,
                        color="white" if v > 0.45 else INK)
    ax.set_xticks(range(12), range(1, 13))
    ax.set_yticks(range(len(grid.index)), grid.index, fontsize=8.5)
    ax.set_xlabel("Months after first purchase")
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.set_label("% of cohort buying again that month", color=INK_2)
    cb.outline.set_visible(False)
    ax.set_title("Fewer than 1 in 100 customers buy again in any later month\n"
                 "Monthly retention by first-purchase cohort (%)", fontsize=11)
    save(fig, "03_cohort_retention.png")


def fig_states(df: pd.DataFrame) -> None:
    df = df.sort_values("late_rate_pct")
    fig, ax = plt.subplots(figsize=(8, 7))
    ax.barh(df["customer_state"], df["late_rate_pct"], color=BLUE, height=0.7)
    for y, (v, d) in enumerate(zip(df["late_rate_pct"], df["median_delivery_days"])):
        ax.annotate(f"{v:.1f}%  ·  {d:.0f} days", (v, y), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=8, color=INK_2)
    ax.set_xlabel("Delivered orders that arrived late (%)   ·   label: late rate · median delivery days")
    ax.set_xlim(0, df["late_rate_pct"].max() * 1.35)
    ax.grid(axis="y", visible=False)
    ax.set_title("The worst north-east states get late orders 3-5x as often as Sao Paulo\n"
                 "Late-delivery rate by customer state (states with 100+ orders)", fontsize=11)
    save(fig, "04_late_rate_by_state.png")


def main() -> int:
    needed = ["10_monthly_kpis", "13_late_delivery_vs_review", "11_cohort_retention",
              "15_delivery_by_state"]
    missing = [n for n in needed if not (TABLES / f"{n}.csv").exists()]
    if missing:
        print(f"Missing tables {missing}. Run: uv run python src/run_analysis.py")
        return 1
    FIGS.mkdir(parents=True, exist_ok=True)
    print("Figures:")
    fig_monthly(pd.read_csv(TABLES / "10_monthly_kpis.csv"))
    fig_lateness(pd.read_csv(TABLES / "13_late_delivery_vs_review.csv"))
    fig_cohorts(pd.read_csv(TABLES / "11_cohort_retention.csv"))
    fig_states(pd.read_csv(TABLES / "15_delivery_by_state.csv"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
