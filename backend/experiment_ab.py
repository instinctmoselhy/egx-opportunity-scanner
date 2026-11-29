"""Experiment (a) vs (b) — exactly two quick improvements, in order.

(a) sector-momentum + market-regime context features
(b) strong-move target: up if 5d return > +2% (instead of > +1%)

Method: LightGBM walk-forward (5 folds) on the full universe, same
out-of-sample rows for every variant. Decision metric: Sharpe first,
then hit rate. Keep whichever improves on baseline, drop the other.
The winning configuration is written to app/config.py
(USE_CONTEXT_FEATURES / TARGET_THRESHOLD) by hand after reading the
table below — this script never edits config itself.

Run: ../.venv/bin/python experiment_ab.py
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models.train import build_dataset, walk_forward_metrics, _factories
from run_pipeline import effective_index_close, load_tickers


def load_prices() -> dict[str, pd.DataFrame]:
    df = pd.read_parquet(os.path.join("data", "prices.parquet"))
    prices: dict[str, pd.DataFrame] = {}
    for tk, sub in df.groupby("ticker"):
        s = sub.copy()
        s["date"] = pd.to_datetime(s["date"])
        prices[tk] = s.set_index("date").sort_index().drop(columns=["ticker"])
    return prices


def main():
    prices = load_prices()
    meta = {r["ticker"]: dict(r) for _, r in load_tickers().iterrows()}
    sectors = {t: m.get("sector", "") for t, m in meta.items()}
    index_close, _ = effective_index_close(prices)
    factory = _factories()["lightgbm"]

    variants = {}
    # Build each context variant once; the +2% target is derived from
    # the same winsorized forward returns (threshold only relabels).
    for use_ctx in (False, True):
        built = build_dataset(prices, index_close, sectors=sectors,
                              use_context=use_ctx, target_threshold=0.01)
        X, _, y_reg, m = built
        ta = m["ta_score"].to_numpy(dtype=float)
        dates = m["date"].to_numpy()
        for thr, label in ((0.01, "thr+1%"), (0.02, "thr+2%")):
            y_cls = (y_reg > thr).astype(int)
            key = ("(a) context" if use_ctx else "baseline") + f" {label}"
            if not use_ctx and thr == 0.02:
                key = "(b) strong-move " + label
            if use_ctx and thr == 0.02:
                key = "(a)+(b) " + label
            variants[key] = (X, y_cls, y_reg, ta, dates)

    print(f"{'variant':<28} {'hit':>6} {'sharpe':>7} {'maxDD':>8} {'trades':>7}  hybrid hit/sharpe")
    results = {}
    for name, (X, y_cls, y_reg, ta, dates) in variants.items():
        m = walk_forward_metrics(factory, X, y_cls, y_reg, n_folds=5,
                                 ta_scores=ta, dates=dates)
        s = m.get("strategies", {}).get("hybrid", {})
        results[name] = m
        print(f"{name:<28} {m['hit_rate']:>6.3f} {m['sharpe']:>7.3f} "
              f"{m['max_drawdown']:>8.3f} {m['strategies']['ml_only']['n_trades']:>7}  "
              f"{s.get('hit_rate', 0):.3f}/{s.get('sharpe', 0):.3f}")
    print()
    print("Decision rule: keep a variant only if it beats baseline on "
          "Sharpe, then hit rate. Baseline = no context, thr +1%.")


if __name__ == "__main__":
    main()
