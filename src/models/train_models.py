"""
Phase 4: Train, compare, and evaluate Scikit-learn churn prediction models on
data/processed/ml_features_snapshot_2026_03_31.csv, generate diagnostic figures,
score 90-day revenue exposure in INR, and load predictions into PostgreSQL.
"""
from pathlib import Path
import time
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    ConfusionMatrixDisplay,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy import text

from src.database.db_connection import get_engine
from src.utils.config import (
    BEST_MODEL_PATH,
    FEATURES_SNAPSHOT_PATH,
    FIGURES_DIR as CONFIG_FIGURES_DIR,
    MODEL_METRICS_PATH,
    MONTHLY_TREND_PATH as CONFIG_MONTHLY_TREND_PATH,
    POWERBI_ML_VIEW_SQL_PATH,
    PREDICTIONS_SNAPSHOT_PATH,
    RANDOM_SEED,
    RISK_TIER_HIGH_THRESHOLD,
    RISK_TIER_MEDIUM_THRESHOLD,
    SYNTHETIC_DATA_FOOTNOTE,
)
from src.utils.logging_config import get_logger

FEATURES_PATH: Path = FEATURES_SNAPSHOT_PATH
METRICS_PATH: Path = MODEL_METRICS_PATH
MODEL_PATH: Path = BEST_MODEL_PATH
PREDICTIONS_PATH: Path = PREDICTIONS_SNAPSHOT_PATH
MONTHLY_TREND_PATH: Path = CONFIG_MONTHLY_TREND_PATH
FIGURES_DIR: Path = CONFIG_FIGURES_DIR
ML_VIEW_SQL_PATH: Path = POWERBI_ML_VIEW_SQL_PATH

RANDOM_STATE = RANDOM_SEED
FOOTNOTE = SYNTHETIC_DATA_FOOTNOTE
DROP_COLS = ["customer_id", "churn_next_90d", "snapshot_date", "horizon_end_date"]
logger = get_logger(__name__)


def assign_risk_tier(prob: float) -> str:
    if prob >= RISK_TIER_HIGH_THRESHOLD:
        return "High"
    if prob >= RISK_TIER_MEDIUM_THRESHOLD:
        return "Medium"
    return "Low"


def build_preprocessor(X: pd.DataFrame) -> ColumnTransformer:
    cat_cols = X.select_dtypes(include=["object", "category", "string"]).columns.tolist()
    num_cols = [c for c in X.columns if c not in cat_cols]
    return ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), num_cols),
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
        ],
        remainder="drop",
    )


def get_candidate_models() -> dict[str, object]:
    return {
        "LogisticRegression": LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            random_state=RANDOM_STATE,
        ),
        "RandomForest": RandomForestClassifier(
            n_estimators=300,
            max_depth=10,
            min_samples_leaf=20,
            class_weight="balanced",
            random_state=RANDOM_STATE,
            n_jobs=-1,
        ),
        "HistGradientBoosting": HistGradientBoostingClassifier(
            max_iter=200,
            max_depth=5,
            learning_rate=0.05,
            min_samples_leaf=30,
            class_weight="balanced",
            random_state=RANDOM_STATE,
        ),
    }


def plot_roc_pr_curves(curves: dict[str, dict], y_test: pd.Series) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))

    for name, data in curves.items():
        fpr, tpr, _ = roc_curve(y_test, data["y_prob"])
        axes[0].plot(fpr, tpr, lw=2, label=f"{name} (AUC={data['roc_auc']:.3f})")
        prec, rec, _ = precision_recall_curve(y_test, data["y_prob"])
        axes[1].plot(rec, prec, lw=2, label=f"{name} (AP={data['pr_auc']:.3f})")

    axes[0].plot([0, 1], [0, 1], "k--", alpha=0.5, label="Random")
    axes[0].set_title("ROC Curves (Test Set)")
    axes[0].set_xlabel("False Positive Rate")
    axes[0].set_ylabel("True Positive Rate")
    axes[0].legend(loc="lower right")
    axes[0].grid(alpha=0.25)

    baseline_pos = float(y_test.mean())
    axes[1].axhline(baseline_pos, color="k", linestyle="--", alpha=0.5, label=f"Baseline ({baseline_pos:.3f})")
    axes[1].set_title("Precision-Recall Curves (Test Set)")
    axes[1].set_xlabel("Recall")
    axes[1].set_ylabel("Precision")
    axes[1].legend(loc="upper right")
    axes[1].grid(alpha=0.25)

    fig.suptitle("ChurnIQ 90-Day Churn Model Comparison", fontsize=13, fontweight="bold")
    fig.text(0.5, 0.01, FOOTNOTE, ha="center", fontsize=8.5, color="#555555")
    fig.tight_layout(rect=[0, 0.04, 1, 0.94])
    fig.savefig(FIGURES_DIR / "roc_pr_curves.png", dpi=150)
    plt.close(fig)


def plot_confusion_matrix(best_name: str, y_test: pd.Series, y_pred: np.ndarray) -> None:
    fig, ax = plt.subplots(figsize=(6, 5))
    cm = confusion_matrix(y_test, y_pred)
    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=["Retained (0)", "Churned (1)"])
    disp.plot(ax=ax, cmap="Blues", colorbar=False)
    ax.set_title(f"Confusion Matrix — {best_name} (Test Set)")
    fig.text(0.5, 0.01, FOOTNOTE, ha="center", fontsize=8.5, color="#555555")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(FIGURES_DIR / "confusion_matrix_best.png", dpi=150)
    plt.close(fig)


def plot_feature_importance(best_name: str, pipeline: Pipeline, X_test: pd.DataFrame, y_test: pd.Series) -> None:
    perm = permutation_importance(
        pipeline,
        X_test,
        y_test,
        scoring="roc_auc",
        n_repeats=10,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )
    imp_df = (
        pd.DataFrame({"feature": X_test.columns, "importance": perm.importances_mean})
        .sort_values("importance", ascending=False)
        .head(15)
        .iloc[::-1]
    )

    fig, ax = plt.subplots(figsize=(9, 6))
    sns.barplot(data=imp_df, x="importance", y="feature", color="#2B6CB0", ax=ax)
    ax.set_title(f"Top 15 Predictors by Permutation Importance (ROC-AUC) — {best_name}")
    ax.set_xlabel("Mean Decrease in Test ROC-AUC")
    ax.set_ylabel("")
    ax.grid(axis="x", alpha=0.25)
    fig.text(0.5, 0.01, FOOTNOTE, ha="center", fontsize=8.5, color="#555555")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(FIGURES_DIR / "feature_importance_top15.png", dpi=150)
    plt.close(fig)


def plot_monthly_churn_vs_winbacks() -> None:
    if not MONTHLY_TREND_PATH.exists():
        return
    df = pd.read_csv(MONTHLY_TREND_PATH)
    fig, ax1 = plt.subplots(figsize=(11, 5))

    x = np.arange(len(df))
    ax1.bar(x, df["winback_events"], color="#90CDF4", alpha=0.85, label="Win-Back Events")
    ax1.set_ylabel("Win-Back Events (Count)", color="#2B6CB0")
    ax1.tick_params(axis="y", labelcolor="#2B6CB0")
    ax1.set_xticks(x)
    ax1.set_xticklabels(df["month"], rotation=45, ha="right")

    ax2 = ax1.twinx()
    ax2.plot(x, df["monthly_churn_rate_pct"], color="#C53030", marker="o", lw=2.2, label="Monthly Churn Rate (%)")
    ax2.set_ylabel("Monthly Churn Rate (%)", color="#C53030")
    ax2.tick_params(axis="y", labelcolor="#C53030")

    ax1.set_title("Monthly Churn Rate (%) vs. Customer Win-Backs")
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left")
    ax1.grid(axis="y", alpha=0.2)

    fig.text(0.5, 0.01, FOOTNOTE, ha="center", fontsize=8.5, color="#555555")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(FIGURES_DIR / "monthly_churn_vs_winbacks.png", dpi=150)
    plt.close(fig)


def main() -> None:
    start_time = time.perf_counter()
    logger.info("Starting model training and scoring pipeline")
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    PREDICTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(FEATURES_PATH)
    logger.info("Loaded feature matrix from %s (shape=%s)", FEATURES_PATH, df.shape)
    feature_cols = [c for c in df.columns if c not in DROP_COLS]
    X = df[feature_cols]
    y = df["churn_next_90d"].astype(int)

    X_train, X_test, y_train, y_test, idx_train, idx_test = train_test_split(
        X,
        y,
        df.index,
        test_size=0.20,
        stratify=y,
        random_state=RANDOM_STATE,
    )

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    metrics_rows = []
    pipelines = {}
    curves = {}

    for name, clf in get_candidate_models().items():
        pipe = Pipeline(
            steps=[
                ("preprocessor", build_preprocessor(X_train)),
                ("classifier", clf),
            ]
        )
        cv_scores = cross_val_score(pipe, X_train, y_train, cv=skf, scoring="roc_auc", n_jobs=-1)
        pipe.fit(X_train, y_train)

        y_prob = pipe.predict_proba(X_test)[:, 1]
        y_pred = (y_prob >= 0.5).astype(int)

        roc_auc = roc_auc_score(y_test, y_prob)
        pr_auc = average_precision_score(y_test, y_prob)

        metrics_rows.append(
            {
                "model": name,
                "cv_roc_auc_mean": round(float(cv_scores.mean()), 4),
                "cv_roc_auc_std": round(float(cv_scores.std()), 4),
                "test_roc_auc": round(float(roc_auc), 4),
                "test_pr_auc": round(float(pr_auc), 4),
                "test_precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
                "test_recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
                "test_f1": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
                "test_brier_score": round(float(brier_score_loss(y_test, y_prob)), 4),
            }
        )
        pipelines[name] = pipe
        curves[name] = {"y_prob": y_prob, "y_pred": y_pred, "roc_auc": roc_auc, "pr_auc": pr_auc}

    metrics_df = pd.DataFrame(metrics_rows).sort_values(
        by=["cv_roc_auc_mean", "test_roc_auc", "test_pr_auc"],
        ascending=False,
    )
    metrics_df.to_csv(METRICS_PATH, index=False)
    logger.info("Saved model metrics to %s", METRICS_PATH)
    print("\n=== Model Comparison ===")
    print(metrics_df.to_string(index=False))

    best_name = str(metrics_df.iloc[0]["model"])
    best_pipe = pipelines[best_name]
    joblib.dump(best_pipe, MODEL_PATH)
    logger.info("Saved winning model (%s) to %s", best_name, MODEL_PATH)

    # Diagnostic figures
    plot_roc_pr_curves(curves, y_test)
    plot_confusion_matrix(best_name, y_test, curves[best_name]["y_pred"])
    plot_feature_importance(best_name, best_pipe, X_test, y_test)
    plot_monthly_churn_vs_winbacks()
    logger.info("Saved diagnostic figures to %s", FIGURES_DIR)

    # Out-of-sample / held-out full-snapshot scoring
    train_oof_prob = cross_val_predict(
        best_pipe, X_train, y_train, cv=skf, method="predict_proba", n_jobs=-1
    )[:, 1]
    test_prob = curves[best_name]["y_prob"]

    full_probs = pd.Series(index=df.index, dtype=float)
    full_probs.loc[idx_train] = train_oof_prob
    full_probs.loc[idx_test] = test_prob

    full_split = pd.Series(index=df.index, dtype=object)
    full_split.loc[idx_train] = "train_oof"
    full_split.loc[idx_test] = "test"

    preds_df = pd.DataFrame(
        {
            "customer_id": df["customer_id"],
            "churn_next_90d": y,
            "predicted_churn_prob": full_probs.round(4),
            "risk_tier": full_probs.map(assign_risk_tier),
            "monthly_equiv_price": df["monthly_equiv_price"].round(2),
            "revenue_exposure_90d_inr": (full_probs * df["monthly_equiv_price"] * 3.0).round(2),
            "subscription_plan": df["subscription_plan"],
            "auto_renew": df["auto_renew"].astype(int),
            "data_split": full_split,
        }
    )
    preds_df.to_csv(PREDICTIONS_PATH, index=False)
    logger.info("Saved predictions to %s (%s rows)", PREDICTIONS_PATH, f"{len(preds_df):,}")

    # Print 90-day revenue exposure by risk tier
    tier_summary = (
        preds_df.groupby("risk_tier", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_churn_prob=("predicted_churn_prob", "mean"),
            actual_churn_rate=("churn_next_90d", "mean"),
            total_exposure_90d_inr=("revenue_exposure_90d_inr", "sum"),
        )
    )
    print("\n=== 90-Day Revenue Exposure by Risk Tier (INR) ===")
    print(tier_summary.to_string(index=False))

    # Load into PostgreSQL and create vw_ml_risk_overview
    engine = get_engine()
    preds_df.to_sql(
        name="ml_churn_predictions",
        con=engine,
        if_exists="replace",
        index=False,
        method="multi",
        chunksize=5000,
    )
    logger.info("Loaded PostgreSQL table ml_churn_predictions (%s rows)", f"{len(preds_df):,}")

    if ML_VIEW_SQL_PATH.exists():
        with engine.begin() as conn:
            conn.execute(text(ML_VIEW_SQL_PATH.read_text(encoding="utf-8")))
        logger.info("Applied Power BI ML view from %s", ML_VIEW_SQL_PATH)

    logger.info("Model training and scoring pipeline complete in %.2fs", time.perf_counter() - start_time)


if __name__ == "__main__":
    main()
