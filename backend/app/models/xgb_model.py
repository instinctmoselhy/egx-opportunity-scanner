"""XGBoost classifier + regressor (optional import — falls back gracefully)."""
from __future__ import annotations

try:
    from xgboost import XGBClassifier, XGBRegressor
    AVAILABLE = True
except Exception:  # pragma: no cover
    XGBClassifier = XGBRegressor = None  # type: ignore
    AVAILABLE = False


def make_classifier():
    if not AVAILABLE:
        raise ImportError("xgboost not installed")
    return XGBClassifier(
        n_estimators=200, max_depth=4, learning_rate=0.05, subsample=0.8,
        colsample_bytree=0.8, eval_metric="logloss", n_jobs=-1, random_state=42,
    )


def make_regressor():
    if not AVAILABLE:
        raise ImportError("xgboost not installed")
    return XGBRegressor(
        n_estimators=200, max_depth=4, learning_rate=0.05, subsample=0.8,
        colsample_bytree=0.8, n_jobs=-1, random_state=42,
    )
