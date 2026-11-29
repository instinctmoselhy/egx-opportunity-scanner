"""WS3 (a) — real torch LSTM vs the sklearn-MLP fallback.

Same walk-forward protocol as the baseline, but 3 folds (as the
MLP fallback uses in train_all — LSTM-class models are ~10x slower
per fit). Target 5d return > +2%, hybrid gate unchanged.

Caveat (honest): sequences are pooled 10-day windows over the
date-sorted pooled rows, exactly as the MLP fallback builds them
(lstm_model.make_sequence_dataset). A window can therefore span
tickers, so the "sequence" is only approximately temporal. A
per-ticker sequence build would need ticker ids plumbed through
walk_forward_metrics — out of scope for this timeboxed check; the
comparison vs the MLP fallback is still apples-to-apples because
both use the same window construction.

Run: ../.venv/bin/python experiment_ws3_lstm.py
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import torch
    import torch.nn as nn
    TORCH = True
except Exception as e:  # noqa
    TORCH = False
    TORCH_ERROR = str(e)

from app.models.lstm_model import make_sequence_dataset
from app.models.train import build_dataset, walk_forward_metrics
from experiment_ws3 import load_prices
from run_pipeline import effective_index_close, load_tickers

WINDOW = 10
EPOCHS = int(os.environ.get("WS3_LSTM_EPOCHS", "12"))
HIDDEN = int(os.environ.get("WS3_LSTM_HIDDEN", "32"))
LR = float(os.environ.get("WS3_LSTM_LR", "0.002"))
TAG = os.environ.get("WS3_LSTM_TAG", "a_torch_lstm_3fold")
BATCH = 512


class _Net(nn.Module):
    def __init__(self, n_feat, hidden=HIDDEN):
        super().__init__()
        self.lstm = nn.LSTM(n_feat, hidden, num_layers=1, batch_first=True)
        self.head = nn.Linear(hidden, 1)

    def forward(self, x):
        _, (h, _) = self.lstm(x)
        return self.head(h[-1]).squeeze(-1)


class TorchLSTMModel:
    """Real LSTM (torch CPU). Two nets: classifier + regressor."""

    def __init__(self, window=WINDOW, epochs=EPOCHS):
        self.window = window
        self.epochs = epochs
        self.scaler = None
        self._clf = None
        self._reg = None

    def _train_one(self, Xseq, y, kind):
        torch.manual_seed(42)
        torch.set_num_threads(2)
        net = _Net(Xseq.shape[2])
        opt = torch.optim.Adam(net.parameters(), lr=LR, weight_decay=1e-4)
        Xt = torch.tensor(Xseq, dtype=torch.float32)
        if kind == "clf":
            yt = torch.tensor(y, dtype=torch.float32)
            loss_fn = nn.BCEWithLogitsLoss()
        else:
            yt = torch.tensor(y * 10.0, dtype=torch.float32)  # scale returns for MSE
            loss_fn = nn.MSELoss()
        n = len(Xt)
        for _ in range(self.epochs):
            perm = torch.randperm(n)
            net.train()
            for i in range(0, n, BATCH):
                idx = perm[i:i + BATCH]
                opt.zero_grad()
                out = net(Xt[idx])
                loss = loss_fn(out, yt[idx])
                loss.backward()
                opt.step()
        net.eval()
        return net

    def fit(self, X, y_cls, y_reg):
        from sklearn.preprocessing import StandardScaler
        self.scaler = StandardScaler().fit(X)
        Xs = self.scaler.transform(X)
        Xseq, yseq = make_sequence_dataset(Xs, y_cls, self.window)
        _, yreg_seq = make_sequence_dataset(Xs, y_reg, self.window)
        self._clf = self._train_one(Xseq, yseq.astype(float), "clf")
        self._reg = self._train_one(Xseq, yreg_seq.astype(float), "reg")
        return self

    def _seq(self, X):
        Xs = self.scaler.transform(X)
        Xseq, _ = make_sequence_dataset(Xs, np.zeros(len(Xs)), self.window)
        return torch.tensor(Xseq, dtype=torch.float32)

    def predict_proba(self, X):
        with torch.no_grad():
            logits = self._clf(self._seq(X)).numpy()
        return 1 / (1 + np.exp(-logits))

    def predict_return(self, X):
        with torch.no_grad():
            return (self._reg(self._seq(X)).numpy() / 10.0)


def main():
    if not TORCH:
        print(f"[ws3-lstm] torch NOT available: {TORCH_ERROR}")
        print("[ws3-lstm] RESULT: real LSTM not attempted — MLP fallback stays.")
        return
    print(f"[ws3-lstm] torch {torch.__version__} CPU, threads=2", flush=True)
    prices = load_prices()
    meta = {r["ticker"]: dict(r) for _, r in load_tickers().iterrows()}
    sectors = {t: m.get("sector", "") for t, m in meta.items()}
    index_close, _ = effective_index_close(prices)
    X, y_cls, y_reg, m = build_dataset(prices, index_close, sectors=sectors,
                                       use_context=False, target_threshold=0.02)
    ta = m["ta_score"].to_numpy(dtype=float)
    dates = m["date"].to_numpy()
    t0 = time.time()
    r = walk_forward_metrics(lambda: TorchLSTMModel(), X, y_cls, y_reg,
                             n_folds=3, ta_scores=ta, dates=dates)
    dt = time.time() - t0
    print(f"[ws3-lstm] 3-fold walk-forward took {dt:.0f}s", flush=True)
    print(f"[ws3-lstm] ML: hit {r.get('hit_rate')} sharpe {r.get('sharpe')} "
          f"auc {r.get('auc')} maxDD {r.get('max_drawdown')} folds {r.get('fold_sharpes')}", flush=True)
    s = r.get("strategies", {})
    for k, v in s.items():
        print(f"[ws3-lstm] {k}: hit {v['hit_rate']} sharpe {v['sharpe']} "
              f"maxDD {v['max_drawdown']} trades {v['n_trades']}", flush=True)
    import json
    prev = json.load(open(os.path.join("data", "ws3_results.json")))
    prev["variants"][TAG] = {**r, "train_seconds": round(dt, 1),
                             "torch_version": torch.__version__,
                             "epochs": EPOCHS, "hidden": HIDDEN, "lr": LR}
    json.dump(prev, open(os.path.join("data", "ws3_results.json"), "w"), indent=2, ensure_ascii=False)
    print("[ws3-lstm] appended to data/ws3_results.json", flush=True)


if __name__ == "__main__":
    main()
