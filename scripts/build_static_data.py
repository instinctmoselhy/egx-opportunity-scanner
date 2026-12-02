#!/usr/bin/env python3
"""Build the static dataset the web app reads from /data/*.json.

Reads the scanner's committed data (backend/data) and writes the JSON files the
frontend loads (frontend/public/data), plus the ticker index used for static
routes. No network, standard library only.

    python3 scripts/build_static_data.py

Re-run it whenever backend/data changes (new price files or model metrics).
"""
from __future__ import annotations

import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "backend", "data")
OUT = os.path.join(ROOT, "frontend", "public", "data")
LIB = os.path.join(ROOT, "frontend", "lib")

MODEL_NAMES = {
    "xgboost": "XGBoost",
    "lightgbm": "LightGBM",
    "random_forest": "Random Forest",
    "lstm": "LSTM",
    "ensemble": "Ensemble",
}


def load(name, default):
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump(name, payload):
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    return path


def rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fnum(value, default=0.0):
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    if out != out or out in (float("inf"), float("-inf")):
        return default
    return out


def short(ticker):
    return ticker.split(".")[0]


def stock_candles(ticker):
    out = []
    for r in rows(os.path.join(DATA, "stocks", f"{ticker}.csv")):
        date = (r.get("Date") or r.get("date") or "").strip()
        if not date:
            continue
        out.append(
            {
                "time": date[:10],
                "open": round(fnum(r.get("open") or r.get("Open")), 4),
                "high": round(fnum(r.get("high") or r.get("High")), 4),
                "low": round(fnum(r.get("low") or r.get("Low")), 4),
                "close": round(fnum(r.get("close") or r.get("Close")), 4),
                "volume": int(fnum(r.get("volume") or r.get("Volume"))),
            }
        )
    out.sort(key=lambda c: c["time"])
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(LIB, exist_ok=True)

    market = load("market.json", {})
    models_raw = load("models.json", {})
    coverage_raw = load("coverage.json", {})
    opportunities = load("opportunities.json", [])
    suppressed_raw = load("suppressed.json", {})

    # ---- tickers -------------------------------------------------------
    meta_rows = rows(os.path.join(DATA, "tickers.csv"))
    sector_en = {}
    for r in meta_rows:
        ar = (r.get("sector_ar") or "").strip()
        en = (r.get("sector") or "").strip()
        if ar and en:
            sector_en.setdefault(ar, en)

    tickers = []
    candles_by_ticker = {}
    for r in meta_rows:
        ticker = (r.get("ticker") or "").strip()
        if not ticker or (r.get("is_index") or "0").strip() == "1":
            continue
        candles = stock_candles(ticker)
        if len(candles) < 2:
            continue
        last, prev = candles[-1], candles[-2]
        price = last["close"]
        change_pct = ((price / prev["close"]) - 1) * 100 if prev["close"] else 0.0
        candles_by_ticker[short(ticker)] = candles
        tickers.append(
            {
                "ticker": short(ticker),
                "nameAr": (r.get("arabic_name") or short(ticker)).strip(),
                "nameEn": (r.get("english_name") or short(ticker)).strip(),
                "sector": (r.get("sector") or "").strip(),
                "sectorAr": (r.get("sector_ar") or "").strip(),
                "price": round(price, 4),
                "changePct": round(change_pct, 2),
                "volume": last["volume"],
                "turnover": round(price * last["volume"], 0),
                "dataDate": last["time"],
            }
        )
    tickers.sort(key=lambda t: t["ticker"])

    # ---- market overview ----------------------------------------------
    index = market.get("index", {}) or {}
    breadth = market.get("breadth", {}) or {}
    index_candles = []
    prev_close = None
    for r in rows(os.path.join(DATA, "index_proxy.csv")):
        date = (r.get("Date") or r.get("date") or "").strip()
        close = fnum(r.get("close") or r.get("Close"))
        if not date or not close:
            continue
        open_ = prev_close if prev_close is not None else close
        index_candles.append(
            {
                "time": date[:10],
                "open": round(open_, 4),
                "high": round(max(open_, close), 4),
                "low": round(min(open_, close), 4),
                "close": round(close, 4),
                "volume": 0,
            }
        )
        prev_close = close
    index_candles.sort(key=lambda c: c["time"])

    sectors = []
    for s in market.get("sector_heatmap", []) or []:
        ar = (s.get("sector_ar") or "").strip()
        sectors.append(
            {
                "nameAr": ar,
                "nameEn": sector_en.get(ar, ar),
                "changePct": round(fnum(s.get("avg_change_pct")), 2),
                "count": int(fnum(s.get("count"))),
            }
        )

    by_ticker = {t["ticker"]: t for t in tickers}

    def mover(row):
        t = by_ticker.get(short(str(row.get("ticker", ""))))
        if not t:
            return None
        return {
            "ticker": t["ticker"],
            "nameAr": t["nameAr"],
            "nameEn": t["nameEn"],
            "changePct": round(fnum(row.get("change_pct")), 2),
            "close": round(fnum(row.get("close")), 4),
            "volume": int(fnum(row.get("volume"))),
        }

    gainers = [m for m in (mover(r) for r in market.get("top_gainers", []) or []) if m]
    losers = [m for m in (mover(r) for r in market.get("top_losers", []) or []) if m]
    data_dates = [t["dataDate"] for t in tickers]
    data_as_of = max(data_dates) if data_dates else (index.get("date") or "")

    overview = {
        "egx30": round(fnum(index.get("last")), 2),
        "egx30ChangePct": round(fnum(index.get("change_pct")), 2),
        "turnover": round(fnum(market.get("turnover_egp")), 0),
        "advancers": int(fnum(breadth.get("advancers"))),
        "decliners": int(fnum(breadth.get("decliners"))),
        "unchanged": int(fnum(breadth.get("unchanged"))),
        "date": data_as_of,
        "generatedAt": market.get("generated_at", ""),
        "isProxy": bool(index.get("is_proxy")),
        "indexNote": index.get("note", ""),
        "tickersCovered": int(fnum(market.get("tickers_covered"))),
        "tickers": tickers,
        "sectors": sectors,
        "gainers": gainers,
        "losers": losers,
        "egx30Candles": index_candles,
    }
    dump("overview.json", overview)
    dump("tickers.json", tickers)

    # ---- models --------------------------------------------------------
    model_rows = []
    for key, m in (models_raw.get("models", {}) or {}).items():
        strategies = m.get("strategies", {}) or {}
        ml_only = strategies.get("ml_only", {}) or {}
        trades = ml_only.get("n_trades")
        if trades is None:
            trades = m.get("n_oos", 0)
        model_rows.append(
            {
                "name": MODEL_NAMES.get(key, key),
                "sharpe": round(fnum(m.get("sharpe")), 3),
                "hitRate": round(fnum(m.get("hit_rate")), 4),
                "maxDD": round(fnum(m.get("max_drawdown")), 4),
                "avgReturn": round(fnum(m.get("total_return")), 4),
                "trades": int(fnum(trades)),
                "walkForward": [round(fnum(x), 3) for x in (m.get("fold_sharpes") or [])],
            }
        )
    model_rows.sort(key=lambda m: m["sharpe"], reverse=True)
    dump(
        "models.json",
        {
            "generatedAt": models_raw.get("generated_at", ""),
            "bestModel": MODEL_NAMES.get(models_raw.get("best_model", ""), models_raw.get("best_model", "")),
            "rows": model_rows,
        },
    )

    # ---- coverage ------------------------------------------------------
    cov_rows = []
    for ticker, c in (coverage_raw.get("tickers", {}) or {}).items():
        status = c.get("status", "missing")
        last_date = c.get("last_date") or ""
        age = int(fnum(c.get("age_days")))
        if status == "ok":
            note_ar = f"بيانات كاملة حتى {last_date}" if last_date else "بيانات كاملة"
            note_en = f"Complete through {last_date}" if last_date else "Complete data"
        elif status == "stale":
            note_ar = f"آخر تحديث منذ {age} يوم"
            note_en = f"Last update {age} days ago"
        else:
            note_ar = "لا توجد بيانات يومية"
            note_en = "No daily data"
        cov_rows.append(
            {
                "ticker": short(ticker),
                "nameAr": c.get("name_ar") or short(ticker),
                "status": status,
                "lastUpdate": last_date or "—",
                "days": age,
                "noteAr": note_ar,
                "noteEn": note_en,
            }
        )
    cov_rows.sort(key=lambda r: (r["status"] != "ok", r["ticker"]))
    dump(
        "coverage.json",
        {
            "generatedAt": coverage_raw.get("generated_at", ""),
            "totalTickers": int(fnum(coverage_raw.get("total_tickers"))),
            "rows": cov_rows,
        },
    )

    # ---- opportunities / suppressed -----------------------------------
    if isinstance(opportunities, dict):
        opps = opportunities.get("opportunities", []) or []
    else:
        opps = opportunities or []
    dump("opportunities.json", {"generatedAt": "", "rows": opps})

    suppressed = []
    for s in (suppressed_raw.get("suppressed", []) if isinstance(suppressed_raw, dict) else []) or []:
        suppressed.append(
            {
                "ticker": short(str(s.get("ticker", ""))),
                "nameAr": s.get("name_ar") or "",
                "reason": s.get("reason") or "",
            }
        )
    dump(
        "suppressed.json",
        {
            "generatedAt": suppressed_raw.get("generated_at", "") if isinstance(suppressed_raw, dict) else "",
            "count": len(suppressed),
            "rows": suppressed,
        },
    )

    # ---- per-stock files ----------------------------------------------
    opp_by_ticker = {short(str(o.get("ticker", ""))): o for o in opps if o.get("ticker")}
    for ticker, candles in candles_by_ticker.items():
        dump(
            f"stock-{ticker}.json",
            {
                "ticker": ticker,
                "info": by_ticker.get(ticker),
                "candles": candles,
                "opportunity": opp_by_ticker.get(ticker),
            },
        )

    # ---- ticker index for static routes -------------------------------
    with open(os.path.join(LIB, "tickers.generated.ts"), "w", encoding="utf-8") as f:
        f.write("// Generated by scripts/build_static_data.py — do not edit by hand.\n")
        f.write("export interface TickerIndexRow { ticker: string; nameAr: string; nameEn: string }\n")
        f.write("export const TICKERS_INDEX: TickerIndexRow[] = ")
        json.dump(
            [{"ticker": t["ticker"], "nameAr": t["nameAr"], "nameEn": t["nameEn"]} for t in tickers],
            f,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        f.write(";\n")

    print(
        f"wrote {len(tickers)} tickers, {len(candles_by_ticker)} stock files, "
        f"{len(model_rows)} models, {len(cov_rows)} coverage rows, "
        f"{len(opps)} opportunities, {len(suppressed)} suppressed; data as of {data_as_of}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
