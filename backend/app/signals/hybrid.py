"""Hybrid signal — ONE signal combining ML prediction and technical analysis.

The bug this fixes: the ML leg and the TA leg used to speak separately.
The ensemble regressor could forecast -0.79% over 5 days while the TA
rule still said "buy, target +16%" — a buy signal contradicting its own
forecast. Now there is a single decision:

  1. TA confluence score (0-100) from the same indicators the models
     already use as features (RSI, MACD, EMA/SMA, Bollinger, volume,
     relative strength vs the index).
  2. Hybrid probability  = 0.6 * ML prob  + 0.4 * (TA score / 100)
     Hybrid expected ret = 0.6 * ML forecast + 0.4 * TA-implied return
  3. Agreement gate: if the ML direction and the TA direction disagree,
     the signal is SUPPRESSED (recorded in suppressed.json, never shown
     as a buy). No downgraded half-signal is emitted.
  4. A buy is emitted only if: gate passes, hybrid prob >= 0.55, and
     hybrid expected return > 0. Entry / target / stop are then derived
     from that same decision, so forecast, target and stop can never
     contradict each other.

This module is the single source of truth: walk-forward training
(train.py), the live generator (generator.py) and the hybrid backtest
(backtest/engine.py) all call these functions.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ML_WEIGHT = 0.6
TA_WEIGHT = 0.4
MIN_HYBRID_PROB = 0.55
TA_BULL = 55
TA_BEAR = 45


# ---------------------------------------------------------------- TA score
def add_ta_scores(feat: pd.DataFrame) -> pd.DataFrame:
    """Add `ta_score` (0-100) and `ta_direction` (+1/0/-1) columns.

    Weights sum to 100. NaN inputs contribute 0 (conservative) — early
    rows with incomplete history therefore score low, never high.
    """
    out = feat.copy()
    rsi = out.get("rsi14", pd.Series(50.0, index=out.index))
    macd_hist = out.get("macd_hist", pd.Series(0.0, index=out.index))
    macd_prev = macd_hist.shift(1)
    ema9 = out.get("ema9", pd.Series(np.nan, index=out.index))
    ema20 = out.get("ema20", pd.Series(np.nan, index=out.index))
    ema50 = out.get("ema50", pd.Series(np.nan, index=out.index))
    vs_sma50 = out.get("price_vs_sma50", pd.Series(0.0, index=out.index))
    bb = out.get("bb_pct", pd.Series(0.5, index=out.index))
    vol = out.get("vol_spike", pd.Series(1.0, index=out.index))
    rs = out.get("rs_vs_index", pd.Series(0.0, index=out.index))

    rsi_s = np.select(
        [rsi < 30, rsi < 40, rsi < 50, rsi < 60, rsi < 70],
        [20, 16, 10, 6, 3], default=0).astype(float)
    macd_s = np.where(macd_hist > 0, 12, 0) + np.where(macd_hist > macd_prev, 3, 0)
    ema_s = np.where(ema9 > ema20, 8, 0) + np.where(ema20 > ema50, 7, 0)
    sma_s = np.select([vs_sma50 > 0.02, vs_sma50 > 0], [10, 6], default=0).astype(float)
    bb_s = np.select(
        [bb < 0.2, bb < 0.4, bb < 0.6, bb < 0.8],
        [15, 10, 6, 3], default=0).astype(float)
    vol_s = np.select([vol > 2, vol > 1.5, vol > 1.2], [10, 7, 4], default=0).astype(float)
    rs_s = np.select([rs > 0.02, rs > 0, rs > -0.02], [15, 10, 5], default=0).astype(float)

    score = rsi_s + macd_s + ema_s + sma_s + bb_s + vol_s + rs_s
    out["ta_score"] = np.clip(score, 0, 100)
    out["ta_direction"] = np.where(out["ta_score"] >= TA_BULL, 1,
                                   np.where(out["ta_score"] <= TA_BEAR, -1, 0))
    out["ta_implied_return"] = np.clip((out["ta_score"] - 50) / 50 * 0.05, -0.05, 0.05)
    return out


def ta_reason_bits(row: pd.Series) -> list[str]:
    """Arabic TA confirmation bits for reason_ar."""
    bits: list[str] = []
    rsi = row.get("rsi14", np.nan)
    if pd.notna(rsi):
        bits.append(f"RSI {rsi:.0f}" + (" ارتد من منطقة تشبع بيعي" if rsi < 35 else " يتعافى" if rsi < 50 else ""))
    if row.get("macd_hist", 0) > 0:
        bits.append("MACD إيجابي")
    if row.get("ema9", 0) > row.get("ema20", 0):
        bits.append("متوسط 9 أيام فوق 20 يوم")
    if row.get("price_vs_sma50", 0) > 0:
        bits.append("السعر فوق متوسط 50 يوم")
    if row.get("bb_pct", 0.5) < 0.2:
        bits.append("قريب من الحد السفلي لبولنجر")
    vs = row.get("vol_spike", 0)
    if pd.notna(vs) and vs > 1.5:
        bits.append(f"حجم أعلى {vs:.1f}x")
    if row.get("rs_vs_index", 0) > 0:
        bits.append("أداء أقوى من المؤشر")
    return [b for b in bits if b]


# ------------------------------------------------------------- hybrid rule
def hybrid_decision(ml_prob: float, ml_return: float, ta_score: float) -> dict:
    """One hybrid decision from ML prob/return forecast + TA score.

    Returns dict with hybrid_prob, hybrid_return, ml/ta directions,
    agreement flag, emit flag and, when suppressed, the reason.
    """
    ml_prob = float(np.clip(ml_prob, 0.0, 1.0))
    ml_return = float(np.clip(ml_return, -0.10, 0.10))
    ta_score = float(np.clip(ta_score, 0, 100))
    ml_dir = 1 if ml_prob > 0.5 else -1
    ta_dir = 1 if ta_score >= TA_BULL else (-1 if ta_score <= TA_BEAR else 0)
    agree = not (ta_dir != 0 and ml_dir != ta_dir)
    hybrid_prob = ML_WEIGHT * ml_prob + TA_WEIGHT * (ta_score / 100)
    ta_implied = float(np.clip((ta_score - 50) / 50 * 0.05, -0.05, 0.05))
    hybrid_return = float(np.clip(ML_WEIGHT * ml_return + TA_WEIGHT * ta_implied, -0.10, 0.10))

    suppressed_reason = None
    if not agree:
        suppressed_reason = "disagreement: ML says {} but TA says {} (score {})".format(
            "up" if ml_dir > 0 else "down", "up" if ta_dir > 0 else "down", round(ta_score))
        # Downgraded sharply (shrunk toward 0.5) for reporting, never emitted.
        hybrid_prob = 0.5 + (hybrid_prob - 0.5) * 0.3
    elif ml_dir != 1:
        # A buy must be bullish on the ML leg itself. (At the 0.55 bar
        # this is already implied — 0.6*0.5 + 0.4*0.54 < 0.55 — but the
        # check must hold at any threshold, e.g. in tests.)
        suppressed_reason = f"ML direction is down (prob {ml_prob:.2f} <= 0.5)"
    elif hybrid_prob < MIN_HYBRID_PROB:
        suppressed_reason = f"hybrid prob {hybrid_prob:.2f} below {MIN_HYBRID_PROB}"
    elif hybrid_return <= 0:
        suppressed_reason = f"hybrid expected return {hybrid_return:+.2%} not positive"

    return {
        "ml_prob": round(ml_prob, 4),
        "ml_return": round(ml_return, 4),
        "ml_direction": ml_dir,
        "ta_score": round(ta_score, 1),
        "ta_direction": ta_dir,
        "ta_implied_return": round(ta_implied, 4),
        "agreement": bool(agree),
        "hybrid_prob": round(float(hybrid_prob), 4),
        "hybrid_return": round(float(hybrid_return), 4),
        "emit": bool(agree and ml_dir == 1 and hybrid_prob >= MIN_HYBRID_PROB and hybrid_return > 0),
        "suppressed_reason": suppressed_reason,
    }


def hybrid_signal_frame(feat: pd.DataFrame, model) -> pd.DataFrame:
    """Hybrid decision for every row of one ticker's feature frame.

    Returns a frame indexed by the rows predictions exist for (the tail
    of `feat` — LSTM members drop their first `window` rows) with
    columns ml_prob, ml_return, ta_score, hybrid_prob, hybrid_return,
    agreement, emit. Used by the live generator (last row) and by the
    hybrid backtest (whole series) so both use identical logic.
    """
    from ..features.indicators import FEATURE_COLUMNS

    scored = add_ta_scores(feat)
    X = scored[FEATURE_COLUMNS].to_numpy(dtype=float)
    prob = np.asarray(model.predict_proba(X), dtype=float)
    ret = np.asarray(model.predict_return(X), dtype=float)
    k = min(len(prob), len(ret), len(scored))
    idx = scored.index[-k:]
    out = pd.DataFrame(index=idx)
    out["ml_prob"] = np.clip(prob[-k:], 0, 1)
    out["ml_return"] = np.clip(ret[-k:], -0.10, 0.10)
    out["ta_score"] = scored["ta_score"].to_numpy(dtype=float)[-k:]
    vec = hybrid_decisions_vector(out["ml_prob"].to_numpy(),
                                  out["ml_return"].to_numpy(),
                                  out["ta_score"].to_numpy())
    out["hybrid_prob"] = vec["hybrid_prob"]
    out["hybrid_return"] = vec["hybrid_return"]
    out["agreement"] = vec["agree"]
    out["emit"] = vec["emit"]
    return out


def hybrid_decisions_vector(ml_prob: np.ndarray, ml_return: np.ndarray,
                            ta_score: np.ndarray) -> dict[str, np.ndarray]:
    """Vectorised hybrid_decision for walk-forward (same rules)."""
    ml_prob = np.clip(np.asarray(ml_prob, dtype=float), 0, 1)
    ml_return = np.clip(np.asarray(ml_return, dtype=float), -0.10, 0.10)
    ta_score = np.clip(np.asarray(ta_score, dtype=float), 0, 100)
    ml_dir = np.where(ml_prob > 0.5, 1, -1)
    ta_dir = np.where(ta_score >= TA_BULL, 1, np.where(ta_score <= TA_BEAR, -1, 0))
    agree = ~((ta_dir != 0) & (ml_dir != ta_dir))
    hybrid_prob = ML_WEIGHT * ml_prob + TA_WEIGHT * (ta_score / 100)
    ta_implied = np.clip((ta_score - 50) / 50 * 0.05, -0.05, 0.05)
    hybrid_return = np.clip(ML_WEIGHT * ml_return + TA_WEIGHT * ta_implied, -0.10, 0.10)
    emit = agree & (ml_dir == 1) & (hybrid_prob >= MIN_HYBRID_PROB) & (hybrid_return > 0)
    return {
        "ml_dir": ml_dir, "ta_dir": ta_dir, "agree": agree,
        "hybrid_prob": hybrid_prob, "hybrid_return": hybrid_return,
        "emit": emit,
    }
