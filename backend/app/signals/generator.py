"""Opportunity generation — ONE hybrid signal (ML + TA), never two.

Every opportunity comes from a single hybrid decision (see hybrid.py):
  hybrid_prob    = 0.6 * ML prob + 0.4 * (TA score / 100)
  hybrid_return  = 0.6 * ML forecast + 0.4 * TA-implied return
  agreement gate: ML and TA must not disagree, else the ticker is
  suppressed (listed in suppressed.json, never shown as a buy).

Entry / target / stop are derived from that same decision:
  entry  = last close
  stop   = entry - 1.5*ATR, floored at -5%
  target = entry + max(2*ATR, hybrid expected move), capped at +25%;
           if the capped target cannot deliver risk:reward >= 1.5,
           the signal is suppressed instead of shown with a bad RR.
A buy therefore always has hybrid_prob >= 0.55 AND a positive hybrid
expected return AND target return >= expected return — the forecast,
the target and the stop can never contradict each other.

Backtest stats attached to each opportunity come from backtesting the
HYBRID signals themselves (fees 0.33% + slippage 0.10% per side);
only the no-model fallback uses the old TA-rule backtest, and the
pipeline never writes fallback opportunities over model-based ones.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..backtest.engine import backtest_rule, backtest_signals
from ..config import TARGET_THRESHOLD as CFG_THRESHOLD
from ..config import USE_CONTEXT_FEATURES as CFG_CONTEXT
from ..features.indicators import (CONTEXT_COLUMNS, FEATURE_COLUMNS,
                                   add_features, context_features)
from .hybrid import (add_ta_scores, hybrid_decision, hybrid_signal_frame,
                     ta_reason_bits)

MAX_TARGET_RETURN = 0.25
MIN_CONFIDENCE = 0.55
# Quality filter (Mohamed's decision): a listed opportunity must clear
# all three bars — hybrid confidence, and a profitable hybrid backtest.
QUALITY_MIN_CONFIDENCE = 0.60
QUALITY_MIN_BT_SHARPE = 0.0
QUALITY_MIN_BT_HIT_RATE = 0.50


def arabic_reason(row: pd.Series, vol_spike: float) -> str:
    parts: list[str] = []
    rsi = row.get("rsi14", np.nan)
    if pd.notna(rsi):
        if rsi < 35:
            parts.append(f"RSI ارتد من {rsi:.0f}")
        elif rsi < 50:
            parts.append(f"RSI عند {rsi:.0f} ويتعافى")
        else:
            parts.append(f"RSI عند {rsi:.0f}")
    if row.get("macd_hist", 0) > 0:
        parts.append("تقاطع إيجابي MACD")
    if row.get("ema9", 0) > row.get("ema20", 0):
        parts.append("متوسط 9 أيام فوق 20 يوم")
    if row.get("price_vs_sma50", 0) > 0:
        parts.append("السعر فوق متوسط 50 يوم")
    if row.get("rs_vs_index", 0) > 0:
        parts.append("أداء أقوى من مؤشر EGX30")
    if vol_spike and vol_spike > 1.5:
        parts.append(f"حجم أعلى {vol_spike:.1f}x من المتوسط")
    if row.get("bb_pct", 0.5) < 0.2:
        parts.append("قريب من الحد السفلي لبولنجر")
    return "، ".join(parts) if parts else "إشارات فنية مختلطة إيجابية"


def _rule_ml_proxy(last: pd.Series) -> tuple[float, float]:
    """No-model fallback: rule score as the ML leg (labelled rule-fallback)."""
    score = 0.5
    if last["rsi14"] < 35:
        score += 0.12
    if last["macd_hist"] > 0:
        score += 0.08
    if last["ema9"] > last["ema20"]:
        score += 0.07
    if last["rs_vs_index"] > 0:
        score += 0.05
    if last["vol_spike"] > 1.5:
        score += 0.05
    prob = float(min(0.92, max(0.3, score)))
    ret = float(last["ret5"]) if pd.notna(last["ret5"]) else 0.0
    return prob, ret


def generate_opportunities(prices: dict[str, pd.DataFrame],
                           index_close: pd.Series | None = None,
                           fitted_models: dict | None = None,
                           active_model: str = "ensemble",
                           tickers_meta: dict[str, dict] | None = None,
                           min_confidence: float = MIN_CONFIDENCE,
                           use_context: bool | None = None) -> tuple[list[dict], list[dict]]:
    """Score every ticker with the hybrid decision.

    Returns (opportunities, suppressed) — suppressed tickers are those
    the agreement gate, the consistency checks, or the quality filter
    rejected, with reasons. use_context must match training (config).
    """
    if use_context is None:
        use_context = CFG_CONTEXT
    sectors = {t: (m or {}).get("sector", "") for t, m in (tickers_meta or {}).items()}
    ctx = context_features(prices, index_close, sectors) if use_context else {}
    out: list[dict] = []
    suppressed: list[dict] = []
    for ticker, df in prices.items():
        if ticker.startswith("^") or df is None or len(df) < 60:
            continue
        feat = add_features(df, index_close)
        feat = add_ta_scores(feat)
        if ticker in ctx:
            feat = feat.join(ctx[ticker], how="left")
        for c in CONTEXT_COLUMNS:
            if c not in feat.columns:
                feat[c] = 0.0
        feat[CONTEXT_COLUMNS] = feat[CONTEXT_COLUMNS].fillna(0.0)
        feat = feat.dropna(subset=FEATURE_COLUMNS)
        if feat.empty:
            continue
        last = feat.iloc[-1]
        close = float(last["close"])
        atr = float(last["atr14"]) if pd.notna(last["atr14"]) else close * 0.02
        ta_score = float(last["ta_score"])
        meta = (tickers_meta or {}).get(ticker, {})

        # --- ML leg -------------------------------------------------
        model = None
        model_used = active_model
        if fitted_models:
            model = fitted_models.get(active_model) or fitted_models.get("ensemble")
        if model is not None:
            try:
                sig = hybrid_signal_frame(feat, model)
                last_sig = sig.iloc[-1]
                ml_prob = float(last_sig["ml_prob"])
                ml_return = float(last_sig["ml_return"])
                dec = hybrid_decision(ml_prob, ml_return, ta_score)
            except Exception as e:
                suppressed.append({"ticker": ticker, "reason": f"model prediction failed: {e}"})
                continue
            bt = None  # computed below from hybrid signals
        else:
            ml_prob, ml_return = _rule_ml_proxy(last)
            dec = hybrid_decision(ml_prob, ml_return, ta_score)
            model_used = "rule-fallback"
            sig = None

        if not dec["emit"]:
            suppressed.append({
                "ticker": ticker,
                "name_ar": meta.get("arabic_name", ticker),
                "reason": dec["suppressed_reason"],
                "ml_prob": dec["ml_prob"],
                "ta_score": dec["ta_score"],
                "hybrid_prob": dec["hybrid_prob"],
                "hybrid_return": dec["hybrid_return"],
                "agreement": dec["agreement"],
            })
            continue

        # --- entry / target / stop from the SAME decision -----------
        stop_ret = min(1.5 * atr / close, 0.05)  # -5% floor
        stop = close * (1 - stop_ret)
        risk = close - stop
        target_ret = max(2 * atr / close, dec["hybrid_return"])
        if target_ret > MAX_TARGET_RETURN:
            target_ret = MAX_TARGET_RETURN
        if risk > 0 and target_ret / stop_ret < 1.5:
            suppressed.append({
                "ticker": ticker, "name_ar": meta.get("arabic_name", ticker),
                "reason": f"target capped at +{MAX_TARGET_RETURN:.0%} cannot reach RR 1.5 (RR would be {target_ret / stop_ret:.2f})",
                "ml_prob": dec["ml_prob"], "ta_score": dec["ta_score"],
                "hybrid_prob": dec["hybrid_prob"], "hybrid_return": dec["hybrid_return"],
                "agreement": True,
            })
            continue
        target = close * (1 + target_ret)

        # --- backtest of the HYBRID signals themselves --------------
        if sig is not None:
            sig_series = pd.Series(False, index=df.index)
            sig_series.loc[sig.index] = sig["emit"].to_numpy(dtype=bool)
            bt = backtest_signals(df, sig_series)
            bt_strategy = "hybrid"
        else:
            bt = backtest_rule(df)
            bt_strategy = "ta-rule"

        bits = ta_reason_bits(last)
        reason_ar = (
            f"النموذج يتوقع {dec['hybrid_return']:+.1%} خلال 5 أيام "
            f"(احتمال الصعود {dec['ml_prob']:.0%} من النموذج)، "
            f"وتأكيد فني {ta_score:.0f}/100: " + ("، ".join(bits) if bits else "لا توجد إشارات فنية قوية")
        )
        out.append({
            "ticker": ticker,
            "name_ar": meta.get("arabic_name", ticker),
            "name_en": meta.get("english_name", ticker),
            "sector": meta.get("sector", ""),
            "sector_ar": meta.get("sector_ar", ""),
            "signal": "hybrid",
            "confidence": round(float(dec["hybrid_prob"]), 4),
            "ml_prob": dec["ml_prob"],
            "ml_expected_return": dec["ml_return"],
            "ta_score": dec["ta_score"],
            "ta_direction": dec["ta_direction"],
            "ml_direction": dec["ml_direction"],
            "agreement": True,
            "expected_return_5d": round(float(dec["hybrid_return"]), 4),
            "entry": round(close, 3),
            "target": round(float(target), 3),
            "target_return_pct": round(float(target_ret * 100), 2),
            "stop_loss": round(float(stop), 3),
            "risk_reward": round(float(target_ret / stop_ret), 2) if stop_ret > 0 else 0.0,
            "atr": round(atr, 3),
            "rsi14": round(float(last["rsi14"]), 1) if pd.notna(last["rsi14"]) else None,
            "vol_spike": round(float(last["vol_spike"]), 2) if pd.notna(last["vol_spike"]) else None,
            "reason_ar": reason_ar,
            "model": f"{model_used}+ta",
            # Backtest stats — mandatory, never omitted
            "backtest_strategy": bt_strategy,
            "backtest_sharpe": bt.as_dict()["sharpe"],
            "backtest_hit_rate": bt.as_dict()["hit_rate"],
            "backtest_max_dd": bt.as_dict()["max_drawdown"],
            "backtest_n_trades": bt.as_dict()["n_trades"],
            "backtest_total_return": bt.as_dict()["total_return"],
            "last_date": str(feat.index[-1].date()),
        })
    # --- quality filter: confidence >= 0.60 AND hybrid backtest
    # Sharpe > 0 AND hit rate > 0.50. Rejected tickers are reported in
    # `suppressed`, not silently dropped.
    filtered: list[dict] = []
    for o in out:
        reason = None
        if o["confidence"] < QUALITY_MIN_CONFIDENCE:
            reason = f"quality filter: confidence {o['confidence']:.2f} < {QUALITY_MIN_CONFIDENCE}"
        elif o["backtest_sharpe"] <= QUALITY_MIN_BT_SHARPE:
            reason = f"quality filter: hybrid backtest Sharpe {o['backtest_sharpe']:.2f} <= 0"
        elif o["backtest_hit_rate"] <= QUALITY_MIN_BT_HIT_RATE:
            reason = f"quality filter: hybrid backtest hit rate {o['backtest_hit_rate']:.2f} <= 0.50"
        if reason:
            suppressed.append({
                "ticker": o["ticker"], "name_ar": o["name_ar"], "reason": reason,
                "ml_prob": o["ml_prob"], "ta_score": o["ta_score"],
                "hybrid_prob": o["confidence"], "hybrid_return": o["expected_return_5d"],
                "agreement": True,
            })
        else:
            filtered.append(o)
    out = filtered
    out.sort(key=lambda o: (o["confidence"], o["backtest_sharpe"]), reverse=True)
    return out, suppressed
