"""Debug script for the training-data bug (2026-11-29).

Symptom: models.json had n_rows=0, every model errored
"not enough data for walk-forward", final fit on shape (0, 29) —
even though data/prices.parquet held 28,439 real rows (60 tickers).

Root cause (found by running this script):
  Yahoo returns only ONE bar for ^CASE30 (today's bar, all periods).
  add_features() therefore produced rs_vs_index / rs_20d = NaN for
  EVERY row, and build_dataset()'s dropna(subset=FEATURE_COLUMNS)
  deleted the whole dataset.

Fix (in app/features/indicators.py + run_pipeline.py):
  - RS columns are neutralised to 0.0 when the index has no usable
    history, instead of NaN-ing out all rows.
  - A labelled equal-weighted proxy index (base 100, built only from
    real downloaded closes) replaces ^CASE30 history for RS features
    and the market overview.
  - build_dataset() also winsorizes 5-day forward returns at +/-50%
    (split artefacts: EHDR.CA +443%, MCRO.CA -82% in 5 days).
  - walk_forward_metrics() uses an additive cumulative-P&L curve,
    not cumprod(), for max drawdown / total return.

Run:  ../.venv/bin/python debug_dataset.py
Expected: X=(~24800, 29), 0 NaNs, 58 tickers.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd

from app.models.train import build_dataset
from run_pipeline import effective_index_close


def main():
    df = pd.read_parquet(os.path.join("data", "prices.parquet"))
    prices = {}
    for tk, sub in df.groupby("ticker"):
        s = sub.copy()
        s["date"] = pd.to_datetime(s["date"])
        prices[tk] = s.set_index("date").sort_index().drop(columns=["ticker"])
    print(f"tickers loaded: {len(prices)}, rows total: {sum(len(v) for v in prices.values())}")
    idx, is_proxy = effective_index_close(prices)
    print(f"index is_proxy: {is_proxy}, len: {len(idx) if idx is not None else None}")
    built = build_dataset(prices, idx)
    assert built is not None, "build_dataset returned None — no usable data"
    X, y_cls, y_reg, meta = built
    print(f"X={X.shape}  NaNs={int(np.isnan(X).sum())}  "
          f"tickers={meta['ticker'].nunique()}  P(up>1%)={y_cls.mean():.3f}  "
          f"fwd_ret5 range=[{y_reg.min():.3f}, {y_reg.max():.3f}]")
    assert len(X) > 1000, "dataset still too small"
    assert int(np.isnan(X).sum()) == 0, "NaNs remain in features"
    print("OK: dataset builder healthy")


if __name__ == "__main__":
    main()
