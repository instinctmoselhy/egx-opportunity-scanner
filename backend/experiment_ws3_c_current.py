"""WS3 (c) re-run on the CURRENT parquet (post WS1 refresh at 19:44).
The first (c) run used the pre-refresh parquet; re-checking here so
the 3-day verdict is not confounded by the dataset change.
Same horizon-aware walk-forward as experiment_ws3.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from experiment_ws3 import LGBMWrapper, build_dataset_h, load_prices, walk_forward_h
from run_pipeline import effective_index_close, load_tickers


def main():
    prices = load_prices()
    index_close, _ = effective_index_close(prices)
    fac = lambda: LGBMWrapper(dict(n_estimators=200, learning_rate=0.05, num_leaves=31,
                                   min_child_samples=20, feature_fraction=0.8, subsample=0.8))
    out = {}
    for thr, label in ((0.02, "c1_3d_thr+2%_current"), (0.012, "c2_3d_thr+1.2%_current")):
        t0 = time.time()
        X3, y3c, y3r, m3 = build_dataset_h(prices, index_close, horizon=3, target_threshold=thr)
        ta3 = m3["ta_score"].to_numpy(dtype=float)
        dates3 = m3["date"].to_numpy()
        r = walk_forward_h(fac, X3, y3c, y3r, n_folds=5, ta_scores=ta3, dates=dates3, horizon=3)
        dt = time.time() - t0
        hyb = r.get("strategies", {}).get("hybrid", {})
        out[label] = {**r, "train_seconds": round(dt, 1)}
        print(f"[ws3-c] {label}: ML hit {r['hit_rate']:.3f} sharpe {r['sharpe']:.3f} "
              f"auc {r.get('auc'):.3f} maxDD {r['max_drawdown']:.3f} folds {r['fold_sharpes']} "
              f"| hybrid hit {hyb.get('hit_rate'):.3f} sharpe {hyb.get('sharpe'):.3f} "
              f"maxDD {hyb.get('max_drawdown'):.3f} trades {hyb.get('n_trades')} ({dt:.0f}s)", flush=True)
    prev = json.load(open(os.path.join("data", "ws3_results.json")))
    prev["variants"].update(out)
    json.dump(prev, open(os.path.join("data", "ws3_results.json"), "w"), indent=2, ensure_ascii=False)
    print("[ws3-c] appended to data/ws3_results.json", flush=True)


if __name__ == "__main__":
    main()
