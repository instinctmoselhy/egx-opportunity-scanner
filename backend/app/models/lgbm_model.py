"""LightGBM classifier + regressor (optional import)."""
from __future__ import annotations

try:
    from lightgbm import LGBMClassifier, LGBMRegressor
    AVAILABLE = True
except Exception:  # pragma: no cover
    LGBMClassifier = LGBMRegressor = None  # type: ignore
    AVAILABLE = False


def make_classifier():
    if not AVAILABLE:
        raise ImportError("lightgbm not installed")
    return LGBMClassifier(
        n_estimators=200, max_depth=-1, num_leaves=31, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, verbose=-1, n_jobs=-1, random_state=42,
    )


def make_regressor():
    if not AVAILABLE:
        raise ImportError("lightgbm not installed")
    return LGBMRegressor(
        n_estimators=200, num_leaves=31, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, verbose=-1, n_jobs=-1, random_state=42,
    )
