"""Workstream 3 — model strengthening experiments (NOT production training).

Same walk-forward protocol as the baseline (VERIFICATION.md §5-6):
  expanding window, 5 folds (3 for LSTM), pooled OOS rows, target
  5d return > +2% unless a variant says otherwise, hybrid gate
  0.6*ML + 0.4*TA, buy needs hybrid_prob >= 0.55 and hybrid_return > 0.
Ranking metric: Sharpe; keep only if Sharpe beats baseline without
material degradation of hit rate / AUC / maxDD. Never cherry-pick a fold.

Variants:
  (b) LightGBM hyperparameter grid (8 configs incl. baseline params)
  (c) 3-day horizon: same features/protocol, fwd return shift(-3),
      thresholds +2% (literal same threshold) and +1.2% (pro-rata 2%*3/5).
      Dailyisation divides by the horizon (3 not 5) — Sharpe is
      scale-invariant to that divisor, total_return/maxDD are not, so
      the horizon-aware divisor is used here for (c).
  (a) Real torch LSTM is a separate script (experiment_ws3_lstm.py)
      because it needs torch installed first.

Run: ../.venv/bin/python experiment_ws3.py
Outputs: printed table + backend/data/ws3_results.json (experiment only,
never overwrites models.json / opportunities.json).
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from sklearn.metrics import precision_score, recall_score, roc_auc_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.features.indicators import FEATURE_COLUMNS, add_features
from app.models.train import (
    _equity_metrics, _strategy_metrics, build_dataset, walk_forward_metrics,
)
from app.signals.hybrid import add_ta_scores, hybrid_decisions_vector
from run_pipeline import effective_index_close, load_tickers

BASELINE = {"ml_sharpe": 2.660, "ml_hit": 0.6121, "ml_auc": 0.5191,
            "ml_maxdd": -0.2037, "hyb_hit": 0.6496, "hyb_sharpe": 2.279,
            "hyb_maxdd": -0.1703, "last_fold_sharpe": -1.694}


def load_prices():
    df = pd.read_parquet(os.path.join("data", "prices.parquet"))
    prices = {}
    for tk, sub in df.groupby("ticker"):
        s = sub.copy()
        s["date"] = pd.to_datetime(s["date"])
        prices[tk] = s.set_index("date").sort_index().drop(columns=["ticker"])
    return prices


# ---------- horizon-aware walk-forward (for (c)) ----------
def _daily_returns_h(pred, ret, dates, horizon):
    ret = np.clip(np.asarray(ret, dtype=float), -0.5, 0.5)
    pred = np.asarray(pred, dtype=int)
    d = pd.to_datetime(pd.Series(dates))
    frame = pd.DataFrame({"pred": pred, "ret": ret, "date": d})
    taken = frame[frame["pred"] == 1]
    daily = (taken.groupby("date")["ret"].mean() / float(horizon)) if len(taken) else pd.Series(dtype=float)
    all_dates = pd.DatetimeIndex(sorted(frame["date"].unique()))
    return daily.reindex(all_dates, fill_value=0.0).to_numpy(dtype=float)


def _strategy_h(pred, ret, y_true, dates, horizon):
    pred = np.asarray(pred, dtype=int)
    ret = np.clip(np.asarray(ret, dtype=float), -0.5, 0.5)
    y_true = np.asarray(y_true, dtype=int)
    sharpe, dd, total = _equity_metrics(_daily_returns_h(pred, ret, dates, horizon))
    taken = pred == 1
    return {
        "n_trades": int(taken.sum()),
        "hit_rate": round(float(np.mean(pred == y_true)) if len(y_true) else 0.0, 4),
        "win_rate": round(float(np.mean(ret[taken] > 0)) if taken.sum() else 0.0, 4),
        "sharpe": round(sharpe, 3), "max_drawdown": round(dd, 4),
        "total_return": round(total, 4),
        "precision": round(float(precision_score(y_true, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, pred, zero_division=0)), 4),
    }


def walk_forward_h(model_factory, X, y_cls, y_reg, n_folds=5, ta_scores=None,
                   dates=None, horizon=3):
    n = len(X)
    fold_size = n // (n_folds + 1)
    oos_prob, oos_true, oos_ret, oos_dates, oos_ta, oos_hyb = [], [], [], [], [], []
    fold_sharpes, fold_hits = [], []
    for fold in range(n_folds):
        train_end = fold_size * (fold + 1)
        test_end = min(train_end + fold_size, n)
        if test_end - train_end < 20:
            break
        Xtr, ytr_c, ytr_r = X[:train_end], y_cls[:train_end], y_reg[:train_end]
        Xte, yte_c, yte_r = X[train_end:test_end], y_cls[train_end:test_end], y_reg[train_end:test_end]
        dates_te = None if dates is None else np.asarray(dates)[train_end:test_end]
        model = model_factory()
        model.fit(Xtr, ytr_c, ytr_r)
        prob = np.asarray(model.predict_proba(Xte), dtype=float)
        reg = np.asarray(model.predict_return(Xte), dtype=float)
        k = min(len(prob), len(reg), len(yte_c))
        prob, reg, yte_c, yte_r = prob[-k:], reg[-k:], yte_c[-k:], yte_r[-k:]
        if dates_te is not None:
            dates_te = dates_te[-k:]
        pred = (prob > 0.5).astype(int)
        oos_prob.extend(prob.tolist()); oos_true.extend(yte_c.tolist())
        oos_ret.extend(yte_r.tolist())
        if dates_te is not None:
            oos_dates.extend(list(dates_te))
        if ta_scores is not None:
            ta_te = np.asarray(ta_scores[train_end:test_end], dtype=float)[-k:]
            hyb = hybrid_decisions_vector(prob, reg, ta_te)
            oos_ta.extend((ta_te >= 55).astype(int).tolist())
            oos_hyb.extend(hyb["emit"].astype(int).tolist())
        fold_sharpes.append(_equity_metrics(_daily_returns_h(pred, yte_r, dates_te, horizon))[0]
                            if dates_te is not None else 0.0)
        fold_hits.append(float(np.mean(pred == yte_c)) if len(yte_c) else 0.0)
    oos_prob = np.array(oos_prob); oos_true = np.array(oos_true)
    oos_ret = np.clip(np.array(oos_ret), -0.5, 0.5)
    pred = (oos_prob > 0.5).astype(int)
    dates_arr = np.array(oos_dates) if oos_dates else None
    ml = _strategy_h(pred, oos_ret, oos_true, dates_arr, horizon)
    out = {"n_oos": len(oos_true), "n_rows": n,
           "hit_rate": ml["hit_rate"], "sharpe": ml["sharpe"],
           "max_drawdown": ml["max_drawdown"],
           "precision": round(float(precision_score(oos_true, pred, zero_division=0)), 4),
           "recall": round(float(recall_score(oos_true, pred, zero_division=0)), 4),
           "auc": round(float(roc_auc_score(oos_true, oos_prob)) if len(set(oos_true.tolist())) > 1 else 0.5, 4),
           "fold_sharpes": [round(s, 3) for s in fold_sharpes],
           "fold_hit_rates": [round(h, 3) for h in fold_hits],
           "stable": bool(ml["hit_rate"] > 0.50 and sum(1 for s in fold_sharpes if s > 0) >= len(fold_sharpes) - 1),
           "total_return": ml["total_return"],
           "strategies": {
               "ml_only": ml,
               "ta_only": _strategy_h(np.array(oos_ta), oos_ret, oos_true, dates_arr, horizon),
               "hybrid": _strategy_h(np.array(oos_hyb), oos_ret, oos_true, dates_arr, horizon),
           }}
    return out


def build_dataset_h(prices, index_close, horizon, target_threshold):
    """Same as train.build_dataset but with a configurable horizon."""
    frames = []
    for ticker, df in prices.items():
        if ticker.startswith("^") or df is None or len(df) < 120:
            continue
        feat = add_features(df, index_close)
        feat["ticker"] = ticker
        for c in ("sector_mom20", "sector_rel", "regime_above_sma50", "index_ret20"):
            if c not in feat.columns:
                feat[c] = 0.0
        feat[f"fwd_ret{horizon}"] = (feat["close"].shift(-horizon) / feat["close"] - 1).clip(-0.5, 0.5)
        feat["target"] = (feat[f"fwd_ret{horizon}"] > target_threshold).astype(int)
        frames.append(feat)
    all_df = pd.concat(frames).sort_index()
    all_df = all_df.dropna(subset=FEATURE_COLUMNS + [f"fwd_ret{horizon}"])
    all_df = add_ta_scores(all_df)
    X = all_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_cls = all_df["target"].to_numpy(dtype=int)
    y_reg = all_df[f"fwd_ret{horizon}"].to_numpy(dtype=float)
    meta = all_df[["ticker", "ta_score"]].copy()
    meta["date"] = all_df.index
    return X, y_cls, y_reg, meta


class LGBMWrapper:
    def __init__(self, params):
        from lightgbm import LGBMClassifier, LGBMRegressor
        p = dict(params)
        self.clf = LGBMClassifier(**p, verbose=-1, n_jobs=2, random_state=42)
        self.reg = LGBMRegressor(**p, verbose=-1, n_jobs=2, random_state=42)

    def fit(self, X, y_cls, y_reg):
        self.clf.fit(X, y_cls)
        self.reg.fit(X, y_reg)
        return self

    def predict_proba(self, X):
        return self.clf.predict_proba(X)[:, 1]

    def predict_return(self, X):
        return self.reg.predict(X)


def main():
    prices = load_prices()
    meta = {r["ticker"]: dict(r) for _, r in load_tickers().iterrows()}
    sectors = {t: m.get("sector", "") for t, m in meta.items()}
    index_close, _ = effective_index_close(prices)
    results = {"baseline_from_models_json": BASELINE, "variants": {}}

    # --- (b) LightGBM grid, 5d / +2% (identical protocol to baseline) ---
    X, y_cls, y_reg, m = build_dataset(prices, index_close, sectors=sectors,
                                       use_context=False, target_threshold=0.02)
    ta = m["ta_score"].to_numpy(dtype=float)
    dates = m["date"].to_numpy()
    print(f"[ws3] baseline dataset: X={X.shape} P(up>2%)={y_cls.mean():.3f}", flush=True)
    grid = [
        ("b0 baseline lr.05 leaves31 min20 ff.8 n200", dict(n_estimators=200, learning_rate=0.05, num_leaves=31, min_child_samples=20, feature_fraction=0.8, subsample=0.8)),
        ("b1 lr.03 leaves31 n300", dict(n_estimators=300, learning_rate=0.03, num_leaves=31, min_child_samples=20, feature_fraction=0.8, subsample=0.8)),
        ("b2 lr.03 leaves63 n300", dict(n_estimators=300, learning_rate=0.03, num_leaves=63, min_child_samples=20, feature_fraction=0.8, subsample=0.8)),
        ("b3 lr.05 leaves15 n200", dict(n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=20, feature_fraction=0.8, subsample=0.8)),
        ("b4 lr.05 leaves63 min50 n200", dict(n_estimators=200, learning_rate=0.05, num_leaves=63, min_child_samples=50, feature_fraction=0.8, subsample=0.8)),
        ("b5 lr.10 leaves31 n200", dict(n_estimators=200, learning_rate=0.10, num_leaves=31, min_child_samples=20, feature_fraction=0.8, subsample=0.8)),
        ("b6 lr.05 leaves31 min100 ff.6 n200", dict(n_estimators=200, learning_rate=0.05, num_leaves=31, min_child_samples=100, feature_fraction=0.6, subsample=0.8)),
        ("b7 lr.02 leaves31 n400", dict(n_estimators=400, learning_rate=0.02, num_leaves=31, min_child_samples=20, feature_fraction=0.8, subsample=0.8)),
    ]
    print(f"\n{'variant':<42} {'hit':>6} {'sharpe':>7} {'AUC':>6} {'maxDD':>8} {'lastFold':>8}  hybrid hit/sharpe/maxDD", flush=True)
    for name, params in grid:
        t0 = time.time()
        fac = lambda p=params: LGBMWrapper(p)
        r = walk_forward_metrics(fac, X, y_cls, y_reg, n_folds=5, ta_scores=ta, dates=dates)
        dt = time.time() - t0
        hyb = r.get("strategies", {}).get("hybrid", {})
        results["variants"][name] = {**r, "train_seconds": round(dt, 1)}
        print(f"{name:<42} {r['hit_rate']:>6.3f} {r['sharpe']:>7.3f} {r.get('auc', 0):>6.3f} "
              f"{r['max_drawdown']:>8.3f} {r['fold_sharpes'][-1]:>8.3f}  "
              f"{hyb.get('hit_rate', 0):.3f}/{hyb.get('sharpe', 0):.3f}/{hyb.get('max_drawdown', 0):.3f}  ({dt:.0f}s)", flush=True)

    # --- (c) 3-day horizon, LightGBM baseline params, same protocol ---
    for thr, label in ((0.02, "c1 3d thr+2% (same threshold)"),
                       (0.012, "c2 3d thr+1.2% (pro-rata)")):
        t0 = time.time()
        X3, y3c, y3r, m3 = build_dataset_h(prices, index_close, horizon=3, target_threshold=thr)
        ta3 = m3["ta_score"].to_numpy(dtype=float)
        dates3 = m3["date"].to_numpy()
        print(f"[ws3] {label}: X={X3.shape} P(up)={y3c.mean():.3f}", flush=True)
        fac = lambda: LGBMWrapper(dict(n_estimators=200, learning_rate=0.05, num_leaves=31, min_child_samples=20, feature_fraction=0.8, subsample=0.8))
        r = walk_forward_h(fac, X3, y3c, y3r, n_folds=5, ta_scores=ta3, dates=dates3, horizon=3)
        dt = time.time() - t0
        hyb = r.get("strategies", {}).get("hybrid", {})
        results["variants"][label] = {**r, "train_seconds": round(dt, 1)}
        print(f"{label:<42} {r['hit_rate']:>6.3f} {r['sharpe']:>7.3f} {r.get('auc', 0):>6.3f} "
              f"{r['max_drawdown']:>8.3f} {r['fold_sharpes'][-1]:>8.3f}  "
              f"{hyb.get('hit_rate', 0):.3f}/{hyb.get('sharpe', 0):.3f}/{hyb.get('max_drawdown', 0):.3f}  ({dt:.0f}s)", flush=True)

    with open(os.path.join("data", "ws3_results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("\n[ws3] wrote data/ws3_results.json (experiment only)", flush=True)


if __name__ == "__main__":
    main()
