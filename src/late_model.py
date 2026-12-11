"""Predict at checkout which orders will arrive late.

Features come from sql/ml/20_late_delivery_features.sql and use only what is known when the
customer checks out. Every split is by time, never random:

  * choose:  fit on Jan-Sep 2017, compare models on Oct-Dec 2017 (validation)
  * report:  refit on all of 2017, score once on Jan-Aug 2018 (test)

Month of year is not a feature: with one year of history it would only memorise 2017.

Two models are compared:
  * logistic regression on scaled numeric features and one-hot categories (baseline)
  * gradient-boosted trees (scikit-learn HistGradientBoostingClassifier)

Only about 7% of orders are late, so the main metric is PR-AUC (average precision), along with
ROC-AUC and what happens if operations reviews the riskiest 10% of orders.

Usage:
    uv run python src/late_model.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "olist.duckdb"
FEATURES_SQL = ROOT / "sql" / "ml" / "20_late_delivery_features.sql"
TABLES = ROOT / "reports" / "tables"
FIGS = ROOT / "reports" / "figures"

VALID_START = pd.Timestamp("2017-10-01")
TEST_START = pd.Timestamp("2018-01-01")
TOP_SHARE = 0.10  # share of orders operations would review
SEED = 42

CATEGORICAL = ["customer_state", "seller_state", "main_category", "main_payment_type"]
NUMERIC = [
    "n_items", "n_sellers", "items_value", "freight_value", "freight_share", "total_weight_g",
    "total_volume_cm3", "max_installments", "same_state", "distance_km", "purchase_dow", "purchase_hour", "promised_days", "seller_prior_delivered",
    "seller_prior_late_rate", "state_recent_late_rate", "all_recent_late_rate", "orders_in_transit",
    "in_transit_share",
]
FEATURES = CATEGORICAL + NUMERIC

BLUE = "#257de0"
GREY = "#9a9a9a"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"


def load_features() -> pd.DataFrame:
    con = duckdb.connect(str(DB), read_only=True)
    df = con.execute(FEATURES_SQL.read_text(encoding="utf-8")).df()
    con.close()
    df["same_state"] = df["same_state"].astype(float)
    df["is_late"] = df["is_late"].astype(int)
    for col in CATEGORICAL:
        df[col] = df[col].fillna("unknown").astype("category")
    return df


def logistic_baseline() -> Pipeline:
    pre = ColumnTransformer([
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), NUMERIC),
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=50), CATEGORICAL),
    ])
    return make_pipeline(pre, LogisticRegression(max_iter=2000))


def boosted_trees() -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(
        categorical_features="from_dtype",
        learning_rate=0.05,
        max_iter=600,
        max_leaf_nodes=31,
        l2_regularization=1.0,
        early_stopping=True,
        validation_fraction=0.15,
        n_iter_no_change=30,
        random_state=SEED,
    )


def top_share_stats(y: np.ndarray, score: np.ndarray, share: float) -> tuple[float, float]:
    """Precision and recall if the `share` highest-scored orders are flagged."""
    n_flag = int(round(share * len(y)))
    flagged = np.argsort(-score)[:n_flag]
    hits = y[flagged].sum()
    return hits / n_flag, hits / y.sum()


def evaluate(name: str, split: str, y: np.ndarray, s: np.ndarray) -> dict:
    prec, rec = top_share_stats(y, s, TOP_SHARE)
    pct = int(TOP_SHARE * 100)
    return {"split": split, "model": name, "orders": len(y), "late_rate": y.mean(),
            "pr_auc": average_precision_score(y, s), "roc_auc": roc_auc_score(y, s),
            f"precision_top{pct}pct": prec, f"recall_top{pct}pct": rec}


def main() -> int:
    if not DB.exists():
        print("Database not found. Run: uv run python src/build_db.py")
        return 1

    df = load_features()
    ts = df["order_purchase_ts"]
    fit, valid = df[ts < VALID_START], df[(ts >= VALID_START) & (ts < TEST_START)]
    train, test = df[ts < TEST_START], df[ts >= TEST_START]
    for label, part in [("fit   Jan-Sep 2017", fit), ("valid Oct-Dec 2017", valid),
                        ("train Jan-Dec 2017", train), ("test  Jan-Aug 2018", test)]:
        print(f"{label}: {len(part):>6,} orders, late rate {part['is_late'].mean():.1%}")

    builders = {"logistic regression": logistic_baseline, "gradient-boosted trees": boosted_trees}
    rows = []

    # 1. Choose on the validation period.
    for name, build in builders.items():
        model = build().fit(fit[FEATURES], fit["is_late"])
        rows.append(evaluate(name, "validation", valid["is_late"].to_numpy(),
                             model.predict_proba(valid[FEATURES])[:, 1]))
    chosen = max((r for r in rows if r["split"] == "validation"), key=lambda r: r["pr_auc"])["model"]
    print(f"\nChosen on validation PR-AUC: {chosen}")

    # 2. Refit on all of 2017 and score the 2018 test period once.
    y_te = test["is_late"].to_numpy()
    scores, models = {}, {}
    for name, build in builders.items():
        models[name] = build().fit(train[FEATURES], train["is_late"])
        scores[name] = models[name].predict_proba(test[FEATURES])[:, 1]
        rows.append(evaluate(name, "test", y_te, scores[name]))
    metrics = pd.DataFrame(rows)
    print("\nResults:")
    print(metrics.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

    # Month by month: the late rate swings a lot in 2018.
    by_month = (
        test.assign(score=scores[chosen])
        .groupby(test["order_purchase_ts"].dt.to_period("M").astype(str))
        .apply(lambda g: pd.Series({
            "orders": len(g),
            "late_rate": g["is_late"].mean(),
            "pr_auc": average_precision_score(g["is_late"], g["score"]),
            "roc_auc": roc_auc_score(g["is_late"], g["score"]),
            # PR-AUC rises with the late rate on its own; lift over a random guess compares months fairly.
            "pr_auc_lift": average_precision_score(g["is_late"], g["score"]) / g["is_late"].mean(),
        }), include_groups=False)
        .reset_index(names="month")
    )
    print(f"\n{chosen}, by test month:")
    print(by_month.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

    # Which features matter: drop in test PR-AUC when one feature is shuffled.
    imp = permutation_importance(models[chosen], test[FEATURES], y_te, scoring="average_precision",
                                 n_repeats=5, random_state=SEED, n_jobs=1)
    importance = (
        pd.DataFrame({"feature": FEATURES, "pr_auc_drop": imp.importances_mean,
                      "pr_auc_drop_std": imp.importances_std})
        .sort_values("pr_auc_drop", ascending=False)
    )
    print("\nPermutation importance (drop in test PR-AUC):")
    print(importance.head(10).to_string(index=False, float_format=lambda x: f"{x:.4f}"))

    TABLES.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(TABLES / "late_model_metrics.csv", index=False)
    by_month.to_csv(TABLES / "late_model_by_month.csv", index=False)
    importance.to_csv(TABLES / "late_model_importance.csv", index=False)

    draw_figure(y_te, scores, importance, chosen)
    print("\nSaved reports/tables/late_model_*.csv and reports/figures/05_late_model.png")
    return 0


def draw_figure(y: np.ndarray, scores: dict[str, np.ndarray], importance: pd.DataFrame,
                chosen: str) -> None:
    FIGS.mkdir(parents=True, exist_ok=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1, 1.1]})

    colors = {"logistic regression": GREY, "gradient-boosted trees": BLUE}
    for name, s in scores.items():
        p, r, _ = precision_recall_curve(y, s)
        ax1.plot(r, p, color=colors[name], lw=2,
                 label=f"{name} (PR-AUC {average_precision_score(y, s):.2f})")
    ax1.axhline(y.mean(), color=INK_2, lw=1, ls="--")
    ax1.text(0.02, y.mean() - 0.045, f"random guess ({y.mean():.1%} late)", ha="left",
             color=INK_2, fontsize=9)
    ax1.set(xlabel="Recall (share of late orders caught)", ylabel="Precision (flagged orders that are late)",
            xlim=(0, 1), ylim=(0, 1))
    ax1.set_title("Test set, Jan-Aug 2018", loc="left", fontsize=11, color=INK)
    ax1.legend(frameon=False, loc="upper right", fontsize=9)

    top = importance.head(10).iloc[::-1]
    ax2.barh(top["feature"], top["pr_auc_drop"], color=BLUE, xerr=top["pr_auc_drop_std"],
             error_kw={"ecolor": INK_2, "lw": 1})
    ax2.set_xlabel("Drop in test PR-AUC when the feature is shuffled")
    ax2.set_title(f"What the {chosen} model relies on", loc="left", fontsize=11, color=INK)

    for ax in (ax1, ax2):
        ax.grid(color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)

    fig.suptitle("Which orders will arrive late? Predicted at checkout", x=0.01, ha="left",
                 fontsize=13, color=INK)
    fig.tight_layout()
    fig.savefig(FIGS / "05_late_model.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    sys.exit(main())
