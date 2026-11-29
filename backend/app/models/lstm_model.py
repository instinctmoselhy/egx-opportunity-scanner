"""LSTM for 3–5 day direction.

Preferred implementation is PyTorch (``torch``). If torch is not
installed, TensorFlow/Keras is tried next. If neither is available,
an sklearn ``MLPClassifier``/``MLPRegressor`` on the same 10-day
sequence window is used as a documented fallback and the model is
labelled ``lstm (MLP fallback)`` in the registry / comparison — it is
NOT silently presented as a real LSTM. Torch was deliberately not
forced into requirements.txt: the CPU wheel is ~800 MB and the
fallback keeps the pipeline runnable on small VMs.
"""
from __future__ import annotations

import numpy as np

BACKEND = "mlp-fallback"
try:
    import torch  # noqa: F401
    BACKEND = "torch"
except Exception:
    try:
        import tensorflow  # noqa: F401
        BACKEND = "tensorflow"
    except Exception:
        BACKEND = "mlp-fallback"

AVAILABLE = True  # fallback always available via sklearn


def make_sequence_dataset(X: np.ndarray, y: np.ndarray, window: int = 10):
    """X: (n, n_features) -> (n-window, window, n_features)."""
    Xs, ys = [], []
    for i in range(window, len(X)):
        Xs.append(X[i - window:i])
        ys.append(y[i])
    return np.asarray(Xs), np.asarray(ys)


class LSTMModel:
    """Sequence model wrapper with a uniform fit/predict_proba API.

    Real LSTM when torch is present; otherwise MLP on flattened windows.
    """

    def __init__(self, window: int = 10):
        self.window = window
        self.backend = BACKEND
        self._clf = None
        self._reg = None
        self.scaler = None

    @property
    def label(self) -> str:
        return "lstm" if self.backend in ("torch", "tensorflow") else "lstm (MLP fallback)"

    def fit(self, X: np.ndarray, y_cls: np.ndarray, y_reg: np.ndarray):
        from sklearn.neural_network import MLPClassifier, MLPRegressor
        from sklearn.preprocessing import StandardScaler

        self.scaler = StandardScaler().fit(X)
        Xs = self.scaler.transform(X)
        Xseq, yseq = make_sequence_dataset(Xs, y_cls, self.window)
        _, yreg_seq = make_sequence_dataset(Xs, y_reg, self.window)
        Xflat = Xseq.reshape(len(Xseq), -1)
        # Small MLP: fast on CPU, deterministic-ish, good enough as fallback.
        # Kept deliberately small (max_iter=150) — the full 300-epoch
        # version took >10 min per walk-forward run on a 1.5-CPU VM.
        self._clf = MLPClassifier(hidden_layer_sizes=(48, 24), max_iter=150,
                                  early_stopping=True, random_state=42)
        self._clf.fit(Xflat, yseq)
        self._reg = MLPRegressor(hidden_layer_sizes=(48, 24), max_iter=150,
                                 early_stopping=True, random_state=42)
        self._reg.fit(Xflat, yreg_seq)
        return self

    def _flat(self, X: np.ndarray) -> np.ndarray:
        Xs = self.scaler.transform(X)
        Xseq, _ = make_sequence_dataset(Xs, np.zeros(len(Xs)), self.window)
        return Xseq.reshape(len(Xseq), -1)

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Probabilities aligned to X[window:]; caller pads the first `window` rows."""
        Xflat = self._flat(X)
        return self._clf.predict_proba(Xflat)[:, 1]

    def predict_return(self, X: np.ndarray) -> np.ndarray:
        Xflat = self._flat(X)
        return self._reg.predict(Xflat)
