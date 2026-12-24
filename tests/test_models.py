"""
Automated model artifact, prediction output, and performance tests for ChurnIQ Phase 4.
"""
from pathlib import Path
import joblib
import pandas as pd

FEATURES_PATH = Path("data/processed/ml_features_snapshot_2026_03_31.csv")
MODEL_PATH = Path("models/churniq_best_model.joblib")
METRICS_PATH = Path("reports/model_metrics.csv")
PREDICTIONS_PATH = Path("reports/sql_outputs/ml_churn_predictions_snapshot.csv")
DROP_COLS = ["customer_id", "churn_next_90d", "snapshot_date", "horizon_end_date"]


def test_best_model_loads_and_predicts_valid_probabilities() -> None:
    assert MODEL_PATH.exists(), f"Missing model artifact: {MODEL_PATH}"
    model = joblib.load(MODEL_PATH)
    df = pd.read_csv(FEATURES_PATH)
    feature_cols = [c for c in df.columns if c not in DROP_COLS]
    probs = model.predict_proba(df[feature_cols].head(50))[:, 1]
    assert len(probs) == 50
    assert (probs >= 0.0).all() and (probs <= 1.0).all()


def test_predictions_snapshot_integrity() -> None:
    assert PREDICTIONS_PATH.exists(), f"Missing predictions file: {PREDICTIONS_PATH}"
    preds = pd.read_csv(PREDICTIONS_PATH)
    assert len(preds) == 9489
    assert preds["customer_id"].is_unique
    assert preds["predicted_churn_prob"].isna().sum() == 0
    assert set(preds["risk_tier"]).issubset({"High", "Medium", "Low"})
    assert (preds["revenue_exposure_90d_inr"] >= 0).all()


def test_best_model_beats_baseline_auc() -> None:
    assert METRICS_PATH.exists(), f"Missing metrics file: {METRICS_PATH}"
    metrics = pd.read_csv(METRICS_PATH)
    best_test_auc = float(metrics.iloc[0]["test_roc_auc"])
    assert best_test_auc > 0.699, f"Expected test ROC-AUC > 0.699 baseline, got {best_test_auc}"
