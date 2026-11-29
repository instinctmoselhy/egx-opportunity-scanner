"""LightGBM classifier + regressor (optional import).

Params chosen by Workstream 3 (2026-11-29, see VERIFICATION.md §11
and backend/data/ws3_results.json): 8-config grid, same 5-fold
walk-forward protocol as the baseline, seed-matched check on seeds
42/7/123. Winner: num_leaves=63, min_child_samples=50 (was 31/20).
Seed-matched vs old params — ML Sharpe 3.101/2.389/2.565 vs
2.660/1.868/1.159; hybrid Sharpe 3.420/2.732/2.663 vs 2.279/2.360/1.426.
Costs: hit rate ~1.5pp lower (0.60 vs 0.61), AUC ~0.003 lower.
Absolute Sharpe is seed-sensitive (±0.7), but the paired win held
on all 3 seeds, so the params were kept. random_state stays 42:
the shipped models.json reproduces the seed-42 run exactly.
"""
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
        n_estimators=200, max_depth=-1, num_leaves=63, learning_rate=0.05,
        min_child_samples=50,
        subsample=0.8, colsample_bytree=0.8, verbose=-1, n_jobs=-1, random_state=42,
    )


def make_regressor():
    if not AVAILABLE:
        raise ImportError("lightgbm not installed")
    return LGBMRegressor(
        n_estimators=200, num_leaves=63, learning_rate=0.05,
        min_child_samples=50,
        subsample=0.8, colsample_bytree=0.8, verbose=-1, n_jobs=-1, random_state=42,
    )
