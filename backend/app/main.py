"""FastAPI — EGX Opportunity Scanner backend.

Endpoints:
  GET  /api/health
  GET  /api/market/overview
  GET  /api/opportunities?model=ensemble&limit=20
  GET  /api/stocks/{ticker}
  GET  /api/models/comparison
  POST /api/models/active
  GET  /api/coverage
  GET  /api/alerts
  POST /api/data/refresh
  GET  /api/portfolio/valuate?holdings=COMI.CA:10@50,ETEL.CA:20@30

All responses carry the disclaimer footer. No auto-trading, no order
placement anywhere in this service.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .config import DATA_DIR, DISCLAIMER, REGISTRY_PATH
from .db import init_db
from .features.indicators import breadth, detect_anomalies

app = FastAPI(title="EGX Opportunity Scanner", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

ACTIVE_MODEL = {"name": "ensemble"}
_refresh_lock = threading.Lock()


def _sanitize(obj):
    """Replace non-finite floats (NaN/Inf) with None — FastAPI's strict
    JSON encoder rejects them with a 500 (seen with a failed first
    training run's models.json)."""
    import math

    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj


def _load_json(name: str, default):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return _sanitize(json.load(f))
    except Exception:
        return default


def _with_disclaimer(payload: dict) -> dict:
    payload["disclaimer"] = DISCLAIMER
    return payload


def _tickers_meta() -> dict[str, dict]:
    path = os.path.join(DATA_DIR, "tickers.csv")
    meta: dict[str, dict] = {}
    if os.path.exists(path):
        df = pd.read_csv(path, dtype=str).fillna("")
        for _, r in df.iterrows():
            meta[r["ticker"]] = dict(r)
    return meta


def _prices(ticker: str):
    """Load cached prices for one ticker from parquet if present."""
    pq = os.path.join(DATA_DIR, "prices.parquet")
    if os.path.exists(pq):
        try:
            df = pd.read_parquet(pq)
            if "ticker" in df.columns:
                sub = df[df["ticker"] == ticker].copy()
                if not sub.empty:
                    sub["date"] = pd.to_datetime(sub["date"])
                    return sub.set_index("date").sort_index()
        except Exception:
            pass
    csv_path = os.path.join(DATA_DIR, "stocks", f"{ticker.replace('^', '').replace('/', '_')}.csv")
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path, parse_dates=["date"])
        return df.set_index("date").sort_index()
    return None


@app.on_event("startup")
def _startup():
    init_db()
    try:
        from .scheduler import start_scheduler
        start_scheduler()
    except Exception:
        pass  # scheduler is best-effort when running under uvicorn --reload


@app.get("/api/health")
def health():
    return _with_disclaimer({
        "status": "ok",
        "service": "egx-opportunity-scanner",
        "time": datetime.now(timezone.utc).isoformat(),
        "data_source": os.environ.get("DATA_SOURCE", "yfinance"),
        "active_model": ACTIVE_MODEL["name"],
        "market_json_exists": os.path.exists(os.path.join(DATA_DIR, "market.json")),
        "opportunities_json_exists": os.path.exists(os.path.join(DATA_DIR, "opportunities.json")),
    })


@app.get("/api/market/overview")
def market_overview():
    market = _load_json("market.json", {})
    if not market:
        raise HTTPException(503, "market data not ready yet — run the pipeline (POST /api/data/refresh)")
    return _with_disclaimer(market)


@app.get("/api/opportunities")
def opportunities(model: str = Query("ensemble"), limit: int = Query(20, ge=1, le=100)):
    opps = _load_json("opportunities.json", [])
    if isinstance(opps, dict):
        opps = opps.get("opportunities", [])
    if model and model != "all":
        filtered = [o for o in opps if o.get("model") in (model, "rule-fallback") or model == "ensemble"]
        # ensemble request returns everything ranked (ensemble is the default ranker)
        opps = filtered if model != "ensemble" else opps
    suppressed = _load_json("suppressed.json", {})
    return _with_disclaimer({
        "model": model, "active_model": ACTIVE_MODEL["name"],
        "count": len(opps[:limit]), "opportunities": opps[:limit],
        "suppressed_count": suppressed.get("count", 0) if isinstance(suppressed, dict) else 0,
        "signal": "hybrid (0.6*ML + 0.4*TA, agreement gate)",
    })


@app.get("/api/stocks/{ticker}")
def stock_detail(ticker: str):
    ticker = ticker.upper()
    meta = _tickers_meta().get(ticker, {})
    df = _prices(ticker)
    if df is None or df.empty:
        raise HTTPException(404, f"no cached data for {ticker} — see /api/coverage")
    from .features.indicators import add_features

    feat = add_features(df)
    tail = feat.tail(120).reset_index()
    candles = [{
        "date": str(pd.to_datetime(r["date"]).date()),
        "open": round(float(r["open"]), 3), "high": round(float(r["high"]), 3),
        "low": round(float(r["low"]), 3), "close": round(float(r["close"]), 3),
        "volume": float(r["volume"]) if pd.notna(r.get("volume")) else 0,
        "rsi14": round(float(r["rsi14"]), 1) if pd.notna(r.get("rsi14")) else None,
        "ema20": round(float(r["ema20"]), 3) if pd.notna(r.get("ema20")) else None,
        "ema50": round(float(r["ema50"]), 3) if pd.notna(r.get("ema50")) else None,
        "bb_upper": round(float(r["bb_upper"]), 3) if pd.notna(r.get("bb_upper")) else None,
        "bb_lower": round(float(r["bb_lower"]), 3) if pd.notna(r.get("bb_lower")) else None,
        "macd": round(float(r["macd"]), 3) if pd.notna(r.get("macd")) else None,
    } for _, r in tail.iterrows()]
    last = feat.iloc[-1]
    opps = _load_json("opportunities.json", [])
    signal = next((o for o in opps if o.get("ticker") == ticker), None)
    # Forecast band: last close +/- 1 ATR (5-day horizon, from ATR)
    atr = float(last["atr14"]) if pd.notna(last.get("atr14")) else 0.0
    close = float(last["close"])
    return _with_disclaimer({
        "ticker": ticker, "name_ar": meta.get("arabic_name", ticker),
        "name_en": meta.get("english_name", ticker),
        "sector": meta.get("sector", ""), "sector_ar": meta.get("sector_ar", ""),
        "last_close": close, "last_date": str(feat.index[-1].date()),
        "candles": candles,
        "indicators": {
            "rsi14": round(float(last["rsi14"]), 1) if pd.notna(last.get("rsi14")) else None,
            "macd": round(float(last["macd"]), 3) if pd.notna(last.get("macd")) else None,
            "atr14": round(atr, 3),
            "vol_spike": round(float(last["vol_spike"]), 2) if pd.notna(last.get("vol_spike")) else None,
        },
        "forecast_band_5d": {"low": round(close - atr, 3), "high": round(close + atr, 3),
                             "expected_return_5d": signal["expected_return_5d"] if signal else None},
        "signal": signal,
        "anomalies": detect_anomalies(df),
        "signal_history": [o for o in opps if o.get("ticker") == ticker],
    })


@app.get("/api/models/comparison")
def models_comparison():
    models = _load_json("models.json", {})
    registry = _load_json("model_registry.json", {})
    return _with_disclaimer({
        "active_model": ACTIVE_MODEL["name"],
        "registry_version": registry.get("version"),
        "comparison": models.get("comparison", models),
        "models": (models.get("comparison") or {}).get("models", {}),
    })


@app.post("/api/models/active")
def set_active_model(payload: dict):
    name = str(payload.get("model", "")).lower()
    known = {"ensemble", "xgboost", "lightgbm", "random_forest", "lstm"}
    if name not in known:
        raise HTTPException(400, f"unknown model {name!r}; known: {sorted(known)}")
    ACTIVE_MODEL["name"] = name
    return _with_disclaimer({"active_model": name, "status": "ok"})


@app.get("/api/sources")
def sources():
    """Data-source statement (free-first decision).

    yfinance = the free automatic primary source (plus its rename
    aliases MNHD->MASR, PIOH->ASPI, same source). TradingView =
    embedded chart widget for display ONLY — it is not a data source:
    the TradingView data-feed adapter was removed 2026-11-29 per
    Mohamed's charts-only decision. No paid API is integrated.
    Full text lives in backend/data/sources.md.
    """
    return _with_disclaimer({
        "primary_source": {
            "name": "Yahoo Finance (yfinance)",
            "cost": "free",
            "mode": "automatic, scheduled daily refresh (16:00 Africa/Cairo)",
            "tickers": "EGX *.CA, index ^CASE30",
            "manual_entry": False,
        },
        "fallback_sources": {
            "yahoo_renames": {
                "tickers": ["MNHD.CA via MASR.CA", "PIOH.CA via ASPI.CA"],
                "note": "Same Yahoo source, current Reuters symbols (see backend/data/sources.md).",
            },
        },
        "charting": {
            "name": "TradingView",
            "role": "embedded chart widget (frontend display) only",
            "is_data_source": False,
            "note": "Charts-only since 2026-11-29 (Mohamed's decision). TradingView supplies no price data to the backend; no TradingView credentials exist.",
        },
        "paid_apis": {
            "integrated": False,
            "note": "EODHD / Twelve Data / other paid APIs are NOT integrated, per the free-first decision.",
        },
        "known_limits": [
            "Yahoo returns only today's bar for ^CASE30, so relative strength and the index chart use a labelled equal-weighted proxy built from real downloaded closes.",
            "5 of 67 tickers stay missing: EKHO.CA, QNBA.CA, SUCE.CA and GTHE.CA (no Yahoo history; TradingView is charts-only so its feed is not used) and ESRS.CA (delisted Mar 2025, no free source — EODHD free-key signup is the known option, not approved); OTMT.CA was removed from the universe as a duplicate of OIH.CA (renamed 2018). See /api/coverage — no prices are invented.",
        ],
        "details_md": "backend/data/sources.md",
    })


@app.get("/api/coverage")
def coverage():
    cov = _load_json("coverage.json", {})
    return _with_disclaimer(cov or {"status": "no coverage report yet — run the pipeline"})


@app.get("/api/alerts")
def alerts():
    return _with_disclaimer({"alerts": _load_json("alerts.json", [])})


@app.post("/api/data/refresh")
def refresh():
    if not _refresh_lock.acquire(blocking=False):
        return _with_disclaimer({"status": "already running"})
    try:
        import run_pipeline
        result = run_pipeline.refresh_data_and_signals()
        return _with_disclaimer({"status": "ok", **result})
    finally:
        _refresh_lock.release()


@app.get("/api/portfolio/valuate")
def portfolio_valuate(holdings: str = Query(..., description="COMI.CA:10@50,ETEL.CA:20@30")):
    """Manual holdings: TICKER:qty@avg_cost comma-separated.
    Returns P&L, distance to stop (1.5*ATR below last close) and
    hold / trim / exit suggestions."""
    market = _load_json("market.json", {})
    opps = {o["ticker"]: o for o in _load_json("opportunities.json", [])}
    rows, total_cost, total_value = [], 0.0, 0.0
    for item in holdings.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            sym, rest = item.split(":", 1)
            qty_s, cost_s = rest.split("@")
            qty, cost = float(qty_s), float(cost_s)
        except ValueError:
            raise HTTPException(400, f"bad holding {item!r}; use TICKER:qty@avg_cost")
        sym = sym.upper()
        df = _prices(sym)
        if df is None or df.empty:
            rows.append({"ticker": sym, "qty": qty, "avg_cost": cost, "error": "no price data"})
            continue
        from .features.indicators import add_features
        feat = add_features(df)
        last_close = float(feat["close"].iloc[-1])
        atr = float(feat["atr14"].iloc[-1]) if pd.notna(feat["atr14"].iloc[-1]) else last_close * 0.02
        stop = last_close - 1.5 * atr
        value = qty * last_close
        cost_total = qty * cost
        pnl = value - cost_total
        total_cost += cost_total
        total_value += value
        dist_stop = (last_close - stop) / last_close * 100
        if last_close <= stop:
            suggestion, suggestion_ar = "exit", "خروج — السعر كسر وقف الخسارة"
        elif pnl / cost_total < -0.05 if cost_total else False:
            suggestion, suggestion_ar = "trim", "تقليص — خسارة تتجاوز 5%"
        elif opps.get(sym) and opps[sym]["confidence"] < 0.5:
            suggestion, suggestion_ar = "hold", "احتفاظ — لا إشارة خروج قوية"
        else:
            suggestion, suggestion_ar = "hold", "احتفاظ"
        rows.append({
            "ticker": sym, "qty": qty, "avg_cost": cost,
            "last_price": round(last_close, 3), "value": round(value, 2),
            "pnl": round(pnl, 2), "pnl_pct": round(100 * pnl / cost_total, 2) if cost_total else 0,
            "stop_loss": round(stop, 3), "distance_to_stop_pct": round(dist_stop, 2),
            "suggestion": suggestion, "suggestion_ar": suggestion_ar,
        })
    return _with_disclaimer({
        "holdings": rows,
        "total_cost": round(total_cost, 2), "total_value": round(total_value, 2),
        "total_pnl": round(total_value - total_cost, 2),
        "total_pnl_pct": round(100 * (total_value - total_cost) / total_cost, 2) if total_cost else 0,
    })
