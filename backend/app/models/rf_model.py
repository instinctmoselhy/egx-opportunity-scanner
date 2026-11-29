"""Random Forest classifier + regressor (sklearn, always available)."""
from __future__ import annotations

from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

AVAILABLE = True


def make_classifier():
    return RandomForestClassifier(
        n_estimators=200, max_depth=8, min_samples_leaf=5,
        n_jobs=-1, random_state=42,
    )


def make_regressor():
    return RandomForestRegressor(
        n_estimators=200, max_depth=8, min_samples_leaf=5,
        n_jobs=-1, random_state=42,
    )
