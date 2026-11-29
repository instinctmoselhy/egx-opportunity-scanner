"""WS3 reproducibility check on the CURRENT parquet (post WS1 refresh):
1. production path (_factories lightgbm, n_jobs=-1) twice -> deterministic?
2. experiment wrapper (n_jobs=2, feature_fraction) with b4 params ->
   does it reproduce the experiment's 3.101 or the retrain's 2.638?
This pins down whether the 3.101-vs-2.638 gap is thread-count/params
or the refreshed dataset (values restated by Yahoo on re-download).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from experiment_ws3 import LGBMWrapper, load_prices
from app.models.train import _factories, build_dataset, walk_forward_metrics
from run_pipeline import effective_index_close, load_tickers


def main():
    prices = load_prices()
    meta = {r["ticker"]: dict(r) for _, r in load_tickers().iterrows()}
    sectors = {t: m.get("sector", "") for t, m in meta.items()}
    index_close, _ = effective_index_close(prices)
    X, y_cls, y_reg, m = build_dataset(prices, index_close, sectors=sectors,
                                       use_context=False, target_threshold=0.02)
    ta = m["ta_score"].to_numpy(dtype=float)
    dates = m["date"].to_numpy()
    print(f"[repro] dataset X={X.shape} P(up)={y_cls.mean():.3f}", flush=True)
    params = dict(n_estimators=200, learning_rate=0.05, num_leaves=63,
                  min_child_samples=50, feature_fraction=0.8, subsample=0.8)
    for label, fac in (
        ("prod-path run1 (n_jobs=-1, b4)", _factories()["lightgbm"]),
        ("prod-path run2 (n_jobs=-1, b4)", _factories()["lightgbm"]),
        ("wrapper (n_jobs=2, b4)", lambda: LGBMWrapper(params)),
    ):
        t0 = time.time()
        r = walk_forward_metrics(fac, X, y_cls, y_reg, n_folds=5, ta_scores=ta, dates=dates)
        hyb = r.get("strategies", {}).get("hybrid", {})
        print(f"[repro] {label}: ML hit {r['hit_rate']:.4f} sharpe {r['sharpe']:.3f} "
              f"auc {r.get('auc'):.4f} maxDD {r['max_drawdown']:.4f} folds {r['fold_sharpes']} "
              f"| hybrid hit {hyb.get('hit_rate'):.4f} sharpe {hyb.get('sharpe'):.3f} "
              f"maxDD {hyb.get('max_drawdown'):.4f} trades {hyb.get('n_trades')} ({time.time()-t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
