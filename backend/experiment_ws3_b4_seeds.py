"""WS3 robustness check: b4 params (lr .05, leaves 63, min_child 50)
re-run with different random_states. If Sharpe stays above the
baseline 2.660 (ML) / 2.279 (hybrid) across seeds, the b4 win is not
a one-seed fluke. Same 5-fold walk-forward protocol as experiment_ws3.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from experiment_ws3 import LGBMWrapper, load_prices
from app.models.train import build_dataset, walk_forward_metrics
from run_pipeline import effective_index_close, load_tickers


class SeededLGBM(LGBMWrapper):
    def __init__(self, params, seed):
        from lightgbm import LGBMClassifier, LGBMRegressor
        p = dict(params)
        self.clf = LGBMClassifier(**p, verbose=-1, n_jobs=2, random_state=seed)
        self.reg = LGBMRegressor(**p, verbose=-1, n_jobs=2, random_state=seed)

    def fit(self, X, y_cls, y_reg):
        self.clf.fit(X, y_cls)
        self.reg.fit(X, y_reg)
        return self


def main():
    prices = load_prices()
    meta = {r["ticker"]: dict(r) for _, r in load_tickers().iterrows()}
    sectors = {t: m.get("sector", "") for t, m in meta.items()}
    index_close, _ = effective_index_close(prices)
    X, y_cls, y_reg, m = build_dataset(prices, index_close, sectors=sectors,
                                       use_context=False, target_threshold=0.02)
    ta = m["ta_score"].to_numpy(dtype=float)
    dates = m["date"].to_numpy()
    params = dict(n_estimators=200, learning_rate=0.05, num_leaves=63,
                  min_child_samples=50, feature_fraction=0.8, subsample=0.8)
    out = {}
    for seed in (7, 123):
        t0 = time.time()
        r = walk_forward_metrics(lambda s=seed: SeededLGBM(params, s), X, y_cls, y_reg,
                                 n_folds=5, ta_scores=ta, dates=dates)
        dt = time.time() - t0
        hyb = r.get("strategies", {}).get("hybrid", {})
        out[f"b4_seed{seed}"] = {**r, "train_seconds": round(dt, 1)}
        print(f"b4 seed {seed}: ML hit {r['hit_rate']:.3f} sharpe {r['sharpe']:.3f} "
              f"auc {r.get('auc'):.3f} maxDD {r['max_drawdown']:.3f} folds {r['fold_sharpes']} "
              f"| hybrid hit {hyb.get('hit_rate'):.3f} sharpe {hyb.get('sharpe'):.3f} "
              f"maxDD {hyb.get('max_drawdown'):.3f} trades {hyb.get('n_trades')} ({dt:.0f}s)", flush=True)
    prev = json.load(open(os.path.join("data", "ws3_results.json")))
    prev["variants"].update(out)
    json.dump(prev, open(os.path.join("data", "ws3_results.json"), "w"), indent=2, ensure_ascii=False)
    print("[ws3] seed check appended to data/ws3_results.json", flush=True)


if __name__ == "__main__":
    main()
