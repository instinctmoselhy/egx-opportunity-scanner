"""Training + walk-forward validation.

Target (per stock-day, pooled across the universe):
  - direction: 1 if 5-day forward return > +1%, else 0
  - expected return: the 5-day forward return itself

Walk-forward: 5 folds, expanding window (train grows, test is the next
chronological block). Metrics per model: Sharpe (of the signal strategy,
see backtest), hit rate, max drawdown, precision / recall, AUC.
A model is only marked "stable" if its hit rate > 0.50 and its walk-forward
Sharpe > 0 in at least 4 of 5 folds — otherwise the comparison page shows
it as unstable and the active model stays on the ensemble.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.metrics import precision_score, recall_score, roc_auc_score

from ..features.indicators import FEATURE_COLUMNS, add_features
from ..signals.hybrid import add_ta_scores, hybrid_decisions_vector
from . import lgbm_model, rf_model, xgb_model
from .ensemble import EnsembleModel
from .lstm_model import LSTMModel


class _SklearnWrapper:
    """Uniform predict_proba / predict_return around a sklearn classifier+regressor pair."""

    def __init__(self, clf, reg):
        self.clf, self.reg = clf, reg

    def fit(self, X, y_cls, y_reg):
        self.clf.fit(X, y_cls)
        self.reg.fit(X, y_reg)
        return self

    def predict_proba(self, X):
        return self.clf.predict_proba(X)[:, 1]

    def predict_return(self, X):
        return self.reg.predict(X)


MODEL_CLASSES = {
    "xgboost": (xgb_model, "XGBoost"),
    "lightgbm": (lgbm_model, "LightGBM"),
    "random_forest": (rf_model, "Random Forest"),
}


def build_dataset(prices: dict[str, pd.DataFrame], index_close: pd.Series | None = None,
                  sectors: dict[str, str] | None = None, use_context: bool = False,
                  target_threshold: float = 0.01):
    """Pool feature rows across tickers. Returns X, y_cls, y_reg, meta.

    use_context: add real sector-momentum / market-regime features
    (experiment 2a). When False the four context columns are zeros, so
    the feature matrix shape never changes between variants.
    target_threshold: "up" = 5-day forward return above this
    (experiment 2b uses 0.02, strong moves only).
    """
    from ..features.indicators import CONTEXT_COLUMNS, context_features

    ctx = context_features(prices, index_close, sectors) if use_context else {}
    frames = []
    for ticker, df in prices.items():
        if ticker.startswith("^") or df is None or len(df) < 120:
            continue
        feat = add_features(df, index_close)
        feat["ticker"] = ticker
        if ticker in ctx:
            feat = feat.join(ctx[ticker], how="left")
        for c in CONTEXT_COLUMNS:
            if c not in feat.columns:
                feat[c] = 0.0
        feat[CONTEXT_COLUMNS] = feat[CONTEXT_COLUMNS].fillna(0.0)
        # Winsorize the 5-day forward return at +/-50%: a handful of rows
        # are split / capital-change artefacts (e.g. EHDR.CA +443% and
        # MCRO.CA -82% in 5 days in Oct–Nov 2025) that would otherwise
        # dominate the return regressors. Direction is unaffected.
        feat["fwd_ret5"] = (feat["close"].shift(-5) / feat["close"] - 1).clip(-0.5, 0.5)
        feat["target"] = (feat["fwd_ret5"] > target_threshold).astype(int)
        frames.append(feat)
    if not frames:
        return None
    all_df = pd.concat(frames).sort_index()
    all_df = all_df.dropna(subset=FEATURE_COLUMNS + ["fwd_ret5"])
    # TA confluence score per row (NOT a model feature — it is the TA leg
    # of the hybrid signal, kept separate from the ML leg on purpose).
    all_df = add_ta_scores(all_df)
    X = all_df[FEATURE_COLUMNS].to_numpy(dtype=float)
    y_cls = all_df["target"].to_numpy(dtype=int)
    y_reg = all_df["fwd_ret5"].to_numpy(dtype=float)
    meta = all_df[["ticker", "ta_score"]].copy()
    meta["date"] = all_df.index
    return X, y_cls, y_reg, meta


def _daily_returns(pred: np.ndarray, ret: np.ndarray, dates) -> np.ndarray:
    """Daily portfolio return of a pooled signal strategy.

    Each row is one ticker-day signal with a 5-day forward return. A
    day's portfolio return is the mean 5-day return of that day's taken
    trades, divided by 5 (the return is spread over the holding period),
    and 0 on days with no signal. This is the fix for the scaling bug:
    the old code summed/compounded ~20,000 overlapping per-signal
    returns into one curve, which produced max_drawdown of -22..-39 and
    total_return of 28..37 — impossible for a portfolio. The dailyised
    curve is a real equity curve: drawdown in [-1, 0], total return a
    fraction.
    """
    ret = np.clip(np.asarray(ret, dtype=float), -0.5, 0.5)
    pred = np.asarray(pred, dtype=int)
    d = pd.to_datetime(pd.Series(dates))
    frame = pd.DataFrame({"pred": pred, "ret": ret, "date": d})
    taken = frame[frame["pred"] == 1]
    daily = (taken.groupby("date")["ret"].mean() / 5.0) if len(taken) else pd.Series(dtype=float)
    all_dates = pd.DatetimeIndex(sorted(frame["date"].unique()))
    return daily.reindex(all_dates, fill_value=0.0).to_numpy(dtype=float)


def _equity_metrics(daily: np.ndarray) -> tuple[float, float, float]:
    """(sharpe, max_drawdown, total_return) of a daily-return series.

    Sharpe is annualised with sqrt(252) on daily returns; max drawdown
    is peak-to-trough of the compounded equity curve, hence in [-1, 0];
    total return is equity[-1] - 1, a fraction.
    """
    daily = np.asarray(daily, dtype=float)
    if len(daily) < 5 or float(np.std(daily)) == 0:
        sharpe = 0.0
    else:
        sharpe = float(np.mean(daily) / np.std(daily) * np.sqrt(252))
    if len(daily) == 0:
        return sharpe, 0.0, 0.0
    equity = np.cumprod(1 + daily)
    peak = np.maximum.accumulate(equity)
    dd = float(np.min(equity / peak - 1))
    return sharpe, dd, float(equity[-1] - 1)


def _strategy_metrics(pred: np.ndarray, ret: np.ndarray, y_true: np.ndarray,
                      dates=None) -> dict:
    """Metrics for one binary strategy on pooled out-of-sample rows.

    hit_rate = accuracy vs the direction target; win_rate = share of
    taken trades with a positive realised return; Sharpe / max drawdown /
    total return from the dailyised equity curve (_daily_returns), so
    max_drawdown is in [-1, 0] and total_return is a fraction.
    """
    pred = np.asarray(pred, dtype=int)
    ret = np.clip(np.asarray(ret, dtype=float), -0.5, 0.5)
    y_true = np.asarray(y_true, dtype=int)
    if dates is not None:
        sharpe, dd, total = _equity_metrics(_daily_returns(pred, ret, dates))
    else:  # fallback (no dates): dailyise over row order, 5 rows = 1 day
        daily = np.array([np.mean(ret[i:i + 5][pred[i:i + 5] == 1]) / 5
                          if (pred[i:i + 5] == 1).any() else 0.0
                          for i in range(0, len(pred), 5)])
        sharpe, dd, total = _equity_metrics(daily)
    taken = pred == 1
    return {
        "n_trades": int(taken.sum()),
        "hit_rate": round(float(np.mean(pred == y_true)) if len(y_true) else 0.0, 4),
        "win_rate": round(float(np.mean(ret[taken] > 0)) if taken.sum() else 0.0, 4),
        "sharpe": round(sharpe, 3),
        "max_drawdown": round(dd, 4),
        "total_return": round(total, 4),
        "precision": round(float(precision_score(y_true, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, pred, zero_division=0)), 4),
    }


def walk_forward_metrics(model_factory, X, y_cls, y_reg, n_folds: int = 5,
                         ta_scores: np.ndarray | None = None,
                         dates=None) -> dict:
    """Expanding-window walk-forward. Returns pooled out-of-sample metrics.

    Besides the ML-only metrics (top level, backward compatible), it
    computes the same walk-forward for three strategies on the SAME
    out-of-sample rows — `strategies.ml_only`, `.ta_only`, `.hybrid` —
    so hybrid vs ML-only vs TA-only is an apples-to-apples comparison.
    Sharpe / max drawdown / total return come from the dailyised equity
    curve (see _daily_returns): max_drawdown in [-1, 0], total_return
    a fraction.
    """
    n = len(X)
    if n < 500:
        return {"error": "not enough data for walk-forward", "n": n}
    fold_size = n // (n_folds + 1)
    oos_prob, oos_true, oos_ret, oos_dates = [], [], [], []
    oos_ta_pred, oos_hyb_pred = [], []
    fold_sharpes, fold_hits = [], []
    for fold in range(n_folds):
        train_end = fold_size * (fold + 1)
        test_end = min(train_end + fold_size, n)
        if test_end - train_end < 20:
            break
        Xtr, ytr_c, ytr_r = X[:train_end], y_cls[:train_end], y_reg[:train_end]
        Xte, yte_c, yte_r = X[train_end:test_end], y_cls[train_end:test_end], y_reg[train_end:test_end]
        dates_te = None if dates is None else np.asarray(dates)[train_end:test_end]
        try:
            model = model_factory()
            model.fit(Xtr, ytr_c, ytr_r)
            prob = np.asarray(model.predict_proba(Xte), dtype=float)
            reg = np.asarray(model.predict_return(Xte), dtype=float)
        except Exception as e:
            return {"error": f"fold {fold} failed: {e}", "n": n}
        # Align LSTM (drops first `window` rows) — prob and reg alike
        k = min(len(prob), len(reg), len(yte_c))
        prob, reg, yte_c, yte_r = prob[-k:], reg[-k:], yte_c[-k:], yte_r[-k:]
        if dates_te is not None:
            dates_te = dates_te[-k:]
        pred = (prob > 0.5).astype(int)
        oos_prob.extend(prob.tolist())
        oos_true.extend(yte_c.tolist())
        oos_ret.extend(yte_r.tolist())
        if dates_te is not None:
            oos_dates.extend(list(dates_te))
        if ta_scores is not None:
            ta_te = np.asarray(ta_scores[train_end:test_end], dtype=float)[-k:]
            hyb = hybrid_decisions_vector(prob, reg, ta_te)
            oos_ta_pred.extend((ta_te >= 55).astype(int).tolist())
            oos_hyb_pred.extend(hyb["emit"].astype(int).tolist())
        fold_sharpes.append(_equity_metrics(_daily_returns(pred, yte_r, dates_te))[0]
                            if dates_te is not None else 0.0)
        fold_hits.append(float(np.mean(pred == yte_c)) if len(yte_c) else 0.0)
    if not oos_true:
        return {"error": "no out-of-sample folds", "n": n}
    oos_prob = np.array(oos_prob)
    oos_true = np.array(oos_true)
    oos_ret = np.clip(np.array(oos_ret), -0.5, 0.5)
    pred = (oos_prob > 0.5).astype(int)
    oos_dates_arr = np.array(oos_dates) if oos_dates else None
    ml = _strategy_metrics(pred, oos_ret, oos_true, dates=oos_dates_arr)
    hit = ml["hit_rate"]
    n_pos_folds = sum(1 for s in fold_sharpes if s > 0)
    out = {
        "n_oos": len(oos_true),
        "hit_rate": ml["hit_rate"],
        "sharpe": ml["sharpe"],
        "max_drawdown": ml["max_drawdown"],
        "precision": round(float(precision_score(oos_true, pred, zero_division=0)), 4),
        "recall": round(float(recall_score(oos_true, pred, zero_division=0)), 4),
        "auc": round(float(roc_auc_score(oos_true, oos_prob)) if len(set(oos_true.tolist())) > 1 else 0.5, 4),
        "fold_sharpes": [round(s, 3) for s in fold_sharpes],
        "fold_hit_rates": [round(h, 3) for h in fold_hits],
        # Stable: hit rate > 50% and Sharpe > 0 in all but at most one fold
        # (works for both 5-fold tree models and 3-fold LSTM).
        "stable": bool(hit > 0.50 and n_pos_folds >= len(fold_sharpes) - 1),
        "total_return": ml["total_return"],
    }
    if ta_scores is not None and oos_ta_pred:
        out["strategies"] = {
            "ml_only": ml,
            "ta_only": _strategy_metrics(np.array(oos_ta_pred), oos_ret, oos_true, dates=oos_dates_arr),
            "hybrid": _strategy_metrics(np.array(oos_hyb_pred), oos_ret, oos_true, dates=oos_dates_arr),
        }
    return out


def _factories() -> dict[str, callable]:
    factories: dict[str, callable] = {}

    def _sk(mod):
        return lambda: _SklearnWrapper(mod.make_classifier(), mod.make_regressor())

    if xgb_model.AVAILABLE:
        factories["xgboost"] = _sk(xgb_model)
    if lgbm_model.AVAILABLE:
        factories["lightgbm"] = _sk(lgbm_model)
    factories["random_forest"] = _sk(rf_model)
    factories["lstm"] = lambda: LSTMModel(window=10)
    return factories


def train_all(prices: dict[str, pd.DataFrame], index_close: pd.Series | None = None,
              registry_path: str | None = None,
              sectors: dict[str, str] | None = None,
              use_context: bool | None = None,
              target_threshold: float | None = None) -> dict:
    """Train every model with walk-forward validation; fit final models on
    all data; write model_registry.json. Returns comparison dict.

    use_context / target_threshold default to app.config (the values
    chosen by the (a)/(b) experiment) so training and live serving
    can never disagree about the feature set or the target definition.
    """
    from ..config import TARGET_THRESHOLD as CFG_THRESHOLD
    from ..config import USE_CONTEXT_FEATURES as CFG_CONTEXT

    if use_context is None:
        use_context = CFG_CONTEXT
    if target_threshold is None:
        target_threshold = CFG_THRESHOLD
    built = build_dataset(prices, index_close, sectors=sectors,
                          use_context=use_context, target_threshold=target_threshold)
    if built is None:
        return {"error": "no usable data to train on", "models": {}}
    X, y_cls, y_reg, meta = built
    ta_scores = meta["ta_score"].to_numpy(dtype=float)
    dates = meta["date"].to_numpy()
    factories = _factories()
    results: dict[str, dict] = {}
    fitted: dict[str, object] = {}
    for name, factory in factories.items():
        # LSTM (MLP fallback) is ~10x slower per fit on CPU; 3 folds
        # still gives a valid expanding-window read on it.
        folds = 3 if name == "lstm" else 5
        metrics = walk_forward_metrics(factory, X, y_cls, y_reg, n_folds=folds,
                                       ta_scores=ta_scores, dates=dates)
        results[name] = metrics
        # Final fit on all data (for live signals), best-effort
        try:
            m = factory()
            m.fit(X, y_cls, y_reg)
            fitted[name] = m
        except Exception as e:
            results[name]["final_fit_error"] = str(e)
    # Ensemble = average of fitted members; its reported metrics are the
    # mean of the members' walk-forward metrics (never NaN).
    try:
        ens = EnsembleModel([(n, m) for n, m in fitted.items()])
        scored = [r for r in results.values() if "hit_rate" in r and "sharpe" in r]
        if scored:
            ens_entry = {
                "note": "ensemble metrics = mean of member walk-forward metrics",
                "hit_rate": round(float(np.mean([r["hit_rate"] for r in scored])), 4),
                "sharpe": round(float(np.mean([r["sharpe"] for r in scored])), 3),
                "max_drawdown": round(float(np.mean([r["max_drawdown"] for r in scored])), 4),
                "total_return": round(float(np.mean([r["total_return"] for r in scored])), 4),
                "n_oos": sum(r.get("n_oos", 0) for r in scored),
                "stable": any(r.get("stable") for r in scored),
            }
            strat_keys = ("ml_only", "ta_only", "hybrid")
            if all("strategies" in r for r in scored):
                ens_entry["strategies"] = {
                    k: {m: round(float(np.mean([r["strategies"][k][m] for r in scored])), 4)
                        for m in ("hit_rate", "win_rate", "sharpe", "max_drawdown", "total_return")}
                    for k in strat_keys
                }
                # n_trades is a count: mean across members, rounded
                for k in strat_keys:
                    ens_entry["strategies"][k]["n_trades"] = int(
                        round(float(np.mean([r["strategies"][k]["n_trades"] for r in scored]))))
            results["ensemble"] = ens_entry
        else:
            results["ensemble"] = {"error": "no member model produced walk-forward metrics"}
        fitted["ensemble"] = ens
    except Exception as e:
        results["ensemble"] = {"error": str(e)}

    # Rank by Sharpe, then hit rate
    ranked = sorted(
        ((k, v) for k, v in results.items() if "sharpe" in v),
        key=lambda kv: (kv[1]["sharpe"], kv[1]["hit_rate"]), reverse=True,
    )
    best_name = ranked[0][0] if ranked else None
    # Headline strategy comparison: hybrid vs ML-only vs TA-only, taken
    # from the best single model (same OOS rows, apples to apples).
    strategy_comparison = None
    if best_name and "strategies" in results.get(best_name, {}):
        strategy_comparison = {
            "model": best_name,
            "note": ("Walk-forward on the same out-of-sample rows. "
                     "hybrid = 0.6*ML + 0.4*TA with the agreement gate; "
                     "ta_only = TA score >= 55; ml_only = ML prob > 0.5. "
                     "max_drawdown is in additive cumulative-return units."),
            **results[best_name]["strategies"],
        }
    comparison = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "n_rows": int(len(X)),
        "n_tickers": int(meta["ticker"].nunique()),
        "feature_config": {"use_context_features": bool(use_context),
                           "target_threshold": float(target_threshold)},
        "models": results,
        "ranking": [k for k, _ in ranked],
        "best_model": best_name,
        "strategy_comparison": strategy_comparison,
        "disclaimer": "Analysis only, not investment advice. No auto-trading.",
    }
    if registry_path:
        os.makedirs(os.path.dirname(registry_path) or ".", exist_ok=True)
        version = datetime.now(timezone.utc).strftime("v%Y%m%d-%H%M")
        registry = {"version": version, "trained_at": comparison["generated_at"],
                    "models": results, "best_model": comparison["best_model"],
                    "active_model": "ensemble"}
        if os.path.exists(registry_path):
            try:
                with open(registry_path) as f:
                    old = json.load(f)
                registry["history"] = (old.get("history") or [])[-9:] + [old.get("version")]
            except Exception:
                pass
        with open(registry_path, "w") as f:
            json.dump(registry, f, indent=2, ensure_ascii=False)
        comparison["registry_version"] = version
    return {"comparison": comparison, "fitted": fitted}


def _refit(factory, X, y_cls, y_reg):
    m = factory()
    m.fit(X, y_cls, y_reg)
    return m
