"""Pipeline: download -> cache -> features -> train -> backtest -> outputs.

Outputs (backend/data/):
  prices.parquet / prices.csv   all tickers' daily OHLCV (real data only)
  stocks/{TICKER}.csv           per-ticker cache
  market.json                   index, breadth, sector heatmap, gainers/losers, turnover
  opportunities.json            ranked signals, each with backtest stats
  models.json                   walk-forward comparison of all models
  coverage.json                 missing / stale tickers (never invented)
  alerts.json                   entry/target/stop/anomaly alerts
  model_registry.json           model versions + metrics

Run:  python run_pipeline.py [--refresh-only] [--retrain-only]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.config import DATA_DIR, DATA_SOURCE, REGISTRY_PATH, TICKERS_CSV
from app.data.aliases import YAHOO_ALIASES
from app.data.base import FetchResult
from app.data.registry import get_adapter
from app.db import init_db, save_prices
from app.features.indicators import breadth, detect_anomalies, add_features
from app.models.train import train_all
from app.signals.generator import generate_opportunities

STALE_DAYS = 7


def load_tickers() -> pd.DataFrame:
    return pd.read_csv(TICKERS_CSV, dtype=str).fillna("")


def _sanitize(obj):
    import math

    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj


def _write_json(name: str, payload) -> None:
    with open(os.path.join(DATA_DIR, name), "w", encoding="utf-8") as f:
        json.dump(_sanitize(payload), f, indent=2, ensure_ascii=False, allow_nan=False)


def download_all(period: str = "2y") -> tuple[dict, dict, list]:
    """Download all tickers. Returns (prices, coverage_entries, tickers_meta)."""
    tickers_df = load_tickers()
    tickers = tickers_df["ticker"].tolist()
    meta = {r["ticker"]: dict(r) for _, r in tickers_df.iterrows()}
    adapter = get_adapter()
    print(f"[pipeline] adapter={adapter.name} tickers={len(tickers)} period={period}", flush=True)
    results = adapter.fetch_batch(tickers, period=period)
    # Fallback 1 — Yahoo renames (app/data/aliases.py): a ticker Yahoo
    # dropped may still trade under a new symbol. Re-fetch under the new
    # symbol, keep the ORIGINAL ticker as the key, record via= in
    # coverage. Only for tickers the primary fetch missed, so the 60
    # working tickers are untouched.
    for old, new in YAHOO_ALIASES.items():
        cur = results.get(old)
        if old in tickers and new not in tickers and (cur is None or cur.df is None or cur.df.empty):
            try:
                res = adapter.fetch_history(new, period=period)
            except Exception as e:  # pragma: no cover - defensive
                res = FetchResult(old, pd.DataFrame(), adapter.name, 0, "error", str(e))
            if res is not None and res.df is not None and not res.df.empty:
                print(f"  ALIAS {old} -> {new}: {len(res.df)} rows", flush=True)
                results[old] = FetchResult(old, res.df, res.source, res.rows, res.status, res.error, via=new)
    prices: dict[str, pd.DataFrame] = {}
    coverage: dict[str, dict] = {}
    now = datetime.now(timezone.utc)
    for tk in tickers:
        res = results.get(tk)
        if res is None or res.df is None or res.df.empty:
            coverage[tk] = {"ticker": tk, "status": "missing",
                            "rows": 0, "error": (res.error if res else "no result"),
                            "name_ar": meta.get(tk, {}).get("arabic_name", tk)}
            print(f"  MISSING {tk}: {coverage[tk]['error']}", flush=True)
            continue
        df = res.df
        last_date = pd.to_datetime(df.index[-1])
        age_days = (now - last_date.tz_localize("UTC") if last_date.tzinfo is None else now - last_date).days \
            if hasattr(last_date, "tzinfo") else 0
        # last_date is tz-naive from yfinance; compare as naive UTC
        age_days = (datetime.now(timezone.utc).replace(tzinfo=None) - last_date.replace(tzinfo=None)).days
        status = "ok" if age_days <= STALE_DAYS else "stale"
        coverage[tk] = {"ticker": tk, "status": status, "rows": int(len(df)),
                        "last_date": str(last_date.date()), "age_days": int(age_days),
                        "source": res.source,
                        "name_ar": meta.get(tk, {}).get("arabic_name", tk)}
        if getattr(res, "via", None):
            coverage[tk]["via"] = res.via
        prices[tk] = df
        print(f"  {'OK ' if status == 'ok' else 'STALE'} {tk}: {len(df)} rows, last {last_date.date()}", flush=True)
    return prices, coverage, meta


def cache_prices(prices: dict[str, pd.DataFrame]) -> None:
    os.makedirs(os.path.join(DATA_DIR, "stocks"), exist_ok=True)
    frames = []
    for tk, df in prices.items():
        safe = tk.replace("^", "").replace("/", "_")
        df.to_csv(os.path.join(DATA_DIR, "stocks", f"{safe}.csv"))
        tmp = df.reset_index().rename(columns={"index": "date", "Date": "date"})
        tmp["ticker"] = tk
        frames.append(tmp)
        try:
            save_prices(tk, df)
        except Exception as e:
            print(f"  [db] save {tk} failed: {e}", flush=True)
    if frames:
        all_df = pd.concat(frames, ignore_index=True)
        all_df.to_csv(os.path.join(DATA_DIR, "prices.csv"), index=False)
        try:
            all_df.to_parquet(os.path.join(DATA_DIR, "prices.parquet"), index=False)
        except Exception as e:
            print(f"  [cache] parquet failed ({e}); CSV cache kept", flush=True)


def synthetic_index(prices: dict[str, pd.DataFrame]) -> pd.Series | None:
    """Equal-weighted proxy index (base 100) from the universe.

    Yahoo returns only today's bar for ^CASE30, so its history is
    unusable for relative strength / index charts. The proxy is built
    ONLY from real downloaded stock closes and is always labelled as
    a proxy — it never pretends to be the official EGX30 level.
    """
    closes = []
    for tk, df in prices.items():
        if tk.startswith("^") or df is None or len(df) < 100:
            continue
        closes.append(df["close"].rename(tk))
    if not closes:
        return None
    aligned = pd.concat(closes, axis=1)
    normed = aligned.div(aligned.iloc[0])
    proxy = normed.mean(axis=1) * 100
    return proxy.dropna()


def effective_index_close(prices: dict) -> tuple[pd.Series | None, bool]:
    """Real ^CASE30 close when it has history, else the synthetic proxy."""
    index = prices.get("^CASE30")
    if index is not None and len(index) >= 30:
        return index["close"], False
    return synthetic_index(prices), True


def build_market(prices: dict, coverage: dict, meta: dict,
                 index_close: pd.Series | None = None, index_is_proxy: bool = False) -> dict:
    index = prices.get("^CASE30")
    idx_ret = None
    idx_last = idx_date = None
    if index is not None and len(index) >= 2:
        idx_last = float(index["close"].iloc[-1])
        idx_ret = float(index["close"].iloc[-1] / index["close"].iloc[-2] - 1)
        idx_date = str(index.index[-1].date())
    elif index_close is not None and len(index_close) >= 2:
        idx_last = float(index_close.iloc[-1])
        idx_ret = float(index_close.iloc[-1] / index_close.iloc[-2] - 1)
        idx_date = str(index_close.index[-1].date())
    stocks = {k: v for k, v in prices.items() if not k.startswith("^")}
    br = breadth(stocks)
    # Gainers / losers / turnover (last session)
    moves = []
    turnover = 0.0
    for tk, df in stocks.items():
        if len(df) < 2:
            continue
        r = float(df["close"].iloc[-1] / df["close"].iloc[-2] - 1)
        vol = float(df["volume"].iloc[-1]) if "volume" in df.columns and pd.notna(df["volume"].iloc[-1]) else 0
        turnover += vol * float(df["close"].iloc[-1])
        moves.append({"ticker": tk, "name_ar": meta.get(tk, {}).get("arabic_name", tk),
                      "sector": meta.get(tk, {}).get("sector", ""),
                      "sector_ar": meta.get(tk, {}).get("sector_ar", ""),
                      "change_pct": round(100 * r, 2), "close": round(float(df["close"].iloc[-1]), 3),
                      "volume": vol})
    moves.sort(key=lambda m: m["change_pct"], reverse=True)
    # Sector heatmap: mean change + count per sector
    sectors: dict[str, dict] = {}
    for m in moves:
        s = sectors.setdefault(m["sector_ar"] or m["sector"] or "أخرى",
                               {"sector_ar": m["sector_ar"] or m["sector"], "count": 0, "total_change": 0.0})
        s["count"] += 1
        s["total_change"] += m["change_pct"]
    heatmap = [{"sector_ar": v["sector_ar"], "count": v["count"],
                "avg_change_pct": round(v["total_change"] / v["count"], 2)} for v in sectors.values()]
    heatmap.sort(key=lambda h: h["avg_change_pct"], reverse=True)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "index": {"ticker": "^CASE30", "name_ar": "مؤشر إيجي إكس 30",
                  "last": idx_last, "change_pct": round(100 * idx_ret, 2) if idx_ret is not None else None,
                  "date": idx_date,
                  "is_proxy": index_is_proxy,
                  "note": ("Yahoo returns only today's bar for ^CASE30, so the index "
                           "history/chart uses an equal-weighted proxy built from the "
                           "real downloaded stock closes (base 100).")
                          if index_is_proxy else None},
        "breadth": br,
        "sector_heatmap": heatmap,
        "top_gainers": moves[:10],
        "top_losers": moves[-10:][::-1],
        "turnover_egp": round(turnover, 2),
        "tickers_covered": len(stocks),
    }


def build_alerts(prices: dict, opportunities: list) -> list[dict]:
    alerts: list[dict] = []
    opp_by_ticker = {o["ticker"]: o for o in opportunities}
    for tk, df in prices.items():
        if tk.startswith("^") or len(df) < 2:
            continue
        last_close = float(df["close"].iloc[-1])
        opp = opp_by_ticker.get(tk)
        if opp:
            if last_close <= opp["entry"] * 1.005:
                alerts.append({"ticker": tk, "kind": "entry",
                               "message_ar": f"{tk} وصل إلى سعر الدخول {opp['entry']} جنيه",
                               "date": str(df.index[-1].date()), "triggered": 1})
            if last_close >= opp["target"]:
                alerts.append({"ticker": tk, "kind": "target",
                               "message_ar": f"{tk} حقق الهدف {opp['target']} جنيه",
                               "date": str(df.index[-1].date()), "triggered": 1})
            if last_close <= opp["stop_loss"]:
                alerts.append({"ticker": tk, "kind": "stop",
                               "message_ar": f"{tk} كسر وقف الخسارة {opp['stop_loss']} جنيه",
                               "date": str(df.index[-1].date()), "triggered": 1})
        for a in detect_anomalies(df):
            alerts.append({"ticker": tk, "kind": "anomaly",
                           "message_ar": f"حركة غير معتادة في {tk}: {a['type']} z={a['z']}",
                           "date": a["date"], "triggered": 1, "detail": a})
    return alerts


def refresh_data_and_signals() -> dict:
    init_db()
    prices, coverage, meta = download_all()
    cache_prices(prices)
    n_ok = sum(1 for c in coverage.values() if c["status"] == "ok")
    n_missing = sum(1 for c in coverage.values() if c["status"] == "missing")
    n_stale = sum(1 for c in coverage.values() if c["status"] == "stale")
    note = None
    if n_ok < 10:
        note = (f"Only {n_ok} tickers returned data from {DATA_SOURCE} — coverage is thin; "
                "check network / Yahoo availability. No prices were invented; missing tickers are listed in coverage.json.")
    _write_json("coverage.json", {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": DATA_SOURCE, "total_tickers": len(coverage),
        "ok": n_ok, "stale": n_stale, "missing": n_missing,
        "note": note, "tickers": coverage,
    })
    index_close, index_is_proxy = effective_index_close(prices)
    if index_is_proxy and index_close is not None:
        index_close.to_csv(os.path.join(DATA_DIR, "index_proxy.csv"), header=["close"])
    market = build_market(prices, coverage, meta, index_close, index_is_proxy)
    _write_json("market.json", market)
    # Opportunities are ONLY written from fitted models (hybrid signal).
    # A data refresh without a fitted model must NOT overwrite the last
    # model-based opportunities.json with rule-fallback signals — Mohamed
    # explicitly chose not to settle for those. The retrain step (which
    # runs right after refresh in a full pipeline run) regenerates them.
    opps = _load_json("opportunities.json", [])
    if isinstance(opps, dict):
        opps = opps.get("opportunities", [])
    refresh_note = ("opportunities.json unchanged — kept last model-based hybrid "
                    "signals; run retrain to regenerate with the fitted models.")
    alerts = build_alerts(prices, opps)
    _write_json("alerts.json", alerts)
    print(f"[pipeline] ok={n_ok} stale={n_stale} missing={n_missing} "
          f"opportunities(kept)={len(opps)} alerts={len(alerts)}", flush=True)
    return {"ok": n_ok, "stale": n_stale, "missing": n_missing,
            "opportunities": len(opps), "alerts": len(alerts),
            "note": note or refresh_note}


def _load_json(name: str, default):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def retrain_models() -> dict:
    """Retrain on cached prices (no download) and regenerate opportunities
    with the fitted models."""
    import pandas as pd

    pq = os.path.join(DATA_DIR, "prices.parquet")
    prices: dict[str, pd.DataFrame] = {}
    if os.path.exists(pq):
        df = pd.read_parquet(pq)
        for tk, sub in df.groupby("ticker"):
            sub = sub.copy()
            sub["date"] = pd.to_datetime(sub["date"])
            prices[tk] = sub.set_index("date").sort_index().drop(columns=["ticker"])
    else:
        for f in os.listdir(os.path.join(DATA_DIR, "stocks")):
            if f.endswith(".csv"):
                # stocks files are named COMI.CA.csv; CASE30.csv -> ^CASE30
                name = f[:-4]
                tk = "^CASE30" if name == "CASE30" else (name if name.endswith(".CA") else name + ".CA")
                sub = pd.read_csv(os.path.join(DATA_DIR, "stocks", f), parse_dates=["date"])
                prices[tk] = sub.set_index("date").sort_index()
    meta = {r["ticker"]: dict(r) for _, r in load_tickers().iterrows()}
    sectors = {t: m.get("sector", "") for t, m in meta.items()}
    index_close, _is_proxy = effective_index_close(prices)
    # Feature config comes from app.config (chosen by experiment_ab.py);
    # train_all and generate_opportunities use the same values.
    from app.config import TARGET_THRESHOLD, USE_CONTEXT_FEATURES
    result = train_all(prices, index_close, registry_path=REGISTRY_PATH,
                       sectors=sectors, use_context=USE_CONTEXT_FEATURES,
                       target_threshold=TARGET_THRESHOLD)
    comparison = result.get("comparison", {})
    _write_json("models.json", comparison)
    fitted = result.get("fitted", {})
    if fitted:
        opps, suppressed = generate_opportunities(
            prices, index_close, fitted_models=fitted,
            active_model="ensemble", tickers_meta=meta,
            use_context=USE_CONTEXT_FEATURES)
        _write_json("opportunities.json", opps)
        _write_json("suppressed.json", {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "count": len(suppressed),
            "note": "Tickers the hybrid agreement gate / consistency checks rejected — never shown as buys.",
            "suppressed": suppressed,
        })
        _write_json("alerts.json", build_alerts(prices, opps))
        print(f"[retrain] models={list(comparison.get('models', {}))} "
              f"best={comparison.get('best_model')} opportunities={len(opps)} "
              f"suppressed={len(suppressed)}", flush=True)
    return comparison


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh-only", action="store_true")
    ap.add_argument("--retrain-only", action="store_true")
    args = ap.parse_args()
    if args.retrain_only:
        retrain_models()
        return
    refresh_data_and_signals()
    if not args.refresh_only:
        retrain_models()
    print("[pipeline] done", flush=True)


if __name__ == "__main__":
    main()
