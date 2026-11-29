"""WS3: baseline LightGBM params with seeds 7/123, seed-matched
comparison against b4 (same seeds, already in ws3_results.json).
Judges whether b4's win survives seed variation or was seed luck.
Same 5-fold walk-forward protocol.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from experiment_ws3 import load_prices
from experiment_ws3_b4_seeds import SeededLGBM
from app.models.train import build_dataset, walk_forward_metrics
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
    params = dict(n_estimators=200, learning_rate=0.05, num_leaves=31,
                  min_child_samples=20, feature_fraction=0.8, subsample=0.8)
    out = {}
    for seed in (7, 123):
        t0 = time.time()
        r = walk_forward_metrics(lambda s=seed: SeededLGBM(params, s), X, y_cls, y_reg,
                                 n_folds=5, ta_scores=ta, dates=dates)
        dt = time.time() - t0
        hyb = r.get("strategies", {}).get("hybrid", {})
        out[f"b0_seed{seed}"] = {**r, "train_seconds": round(dt, 1)}
        print(f"b0 seed {seed}: ML hit {r['hit_rate']:.3f} sharpe {r['sharpe']:.3f} "
              f"auc {r.get('auc'):.3f} maxDD {r['max_drawdown']:.3f} folds {r['fold_sharpes']} "
              f"| hybrid hit {hyb.get('hit_rate'):.3f} sharpe {hyb.get('sharpe'):.3f} "
              f"maxDD {hyb.get('max_drawdown'):.3f} trades {hyb.get('n_trades')} ({dt:.0f}s)", flush=True)
    prev = json.load(open(os.path.join("data", "ws3_results.json")))
    prev["variants"].update(out)
    json.dump(prev, open(os.path.join("data", "ws3_results.json"), "w"), indent=2, ensure_ascii=False)
    print("[ws3] baseline seed check appended", flush=True)


if __name__ == "__main__":
    main()
