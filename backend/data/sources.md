# Data sources — EGX Opportunity Scanner

Decision (Mohamed, 2026-11-29): **FREE first. No paid data source.**

## Primary source: Yahoo Finance (yfinance) — free, automatic

- **What:** daily OHLCV history for all EGX tickers (`*.CA`) and the
  index `^CASE30`, fetched automatically by the scheduled daily refresh
  (16:00 Africa/Cairo, after EGX close) and cached in
  `data/prices.parquet` / `data/stocks/*.csv` and the database.
- **Cost:** free. No API key, no subscription, no manual data entry.
- **Code:** `app/data/yfinance_adapter.py` (the `BaseAdapter`
  implementation), selected via `DATA_SOURCE=yfinance` (default).
- **Known limits (recorded honestly, not worked around with paid data):**
  - Yahoo returns only today's bar for `^CASE30` — its history is
    unusable. Relative strength and the index chart therefore use a
    labelled equal-weighted proxy built from the real downloaded stock
    closes (base 100); see `run_pipeline.py::synthetic_index`.
  - 8 of 68 tickers return no data on Yahoo (delisted / suspended:
    EKHO.CA, MNHD.CA, ESRS.CA, SUCE.CA, QNBA.CA, PIOH.CA, GTHE.CA,
    OTMT.CA). They are listed in `data/coverage.json` as missing;
    no prices are ever invented for them.

## TradingView — charts only, NOT a data source

- **What:** the frontend embeds TradingView's charting library /
  lightweight-charts widget to *display* charts. That is its only role.
- **What it is NOT:** TradingView is not used as a bulk data API, not
  used to download price history, and not scraped. The backend never
  calls TradingView for data, and no TradingView credentials exist.
- If the frontend needs a symbol's chart, it renders the widget with
  the ticker; all numbers (prices, signals, backtests) still come from
  the yfinance cache above.

## Optional manual source: CSV upload (not the primary path)

- `app/data/csv_adapter.py` implements the same `BaseAdapter`
  interface for manually uploaded CSVs (`data/uploads/<TICKER>.csv`).
  It exists as the extension point for a future source and for manual
  corrections. It is **not** the primary source and requires no payment.

## Explicitly NOT added

- **EODHD, Twelve Data, or any other paid market-data API:** not
  integrated, not configured, no keys, no code paths. Adding one later
  would mean a new `BaseAdapter` implementation + one `register()` call
  in `app/data/registry.py` — and a decision by Mohamed to pay for it.
- **Broker sites:** never scraped, never logged into (per spec).

## Endpoint

`GET /api/sources` returns this same information as JSON.
