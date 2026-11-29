"""Ensemble — simple average of member models' probabilities / returns.

Members are (name, fitted-model) pairs exposing predict_proba / predict_return
in the same row alignment. Missing members are skipped, not imputed.
"""
from __future__ import annotations

import numpy as np


class EnsembleModel:
    def __init__(self, members: list[tuple[str, object]] | None = None):
        self.members: list[tuple[str, object]] = members or []

    def add(self, name: str, model) -> None:
        self.members.append((name, model))

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        probs = []
        for _, m in self.members:
            try:
                probs.append(np.asarray(m.predict_proba(X), dtype=float))
            except Exception:
                continue
        if not probs:
            return np.full(len(X), 0.5)
        # Align lengths (LSTM drops its first `window` rows)
        n = min(len(p) for p in probs)
        return np.mean([p[-n:] for p in probs], axis=0)

    def predict_return(self, X: np.ndarray) -> np.ndarray:
        rets = []
        for _, m in self.members:
            try:
                rets.append(np.asarray(m.predict_return(X), dtype=float))
            except Exception:
                continue
        if not rets:
            return np.zeros(len(X))
        n = min(len(r) for r in rets)
        return np.mean([r[-n:] for r in rets], axis=0)
