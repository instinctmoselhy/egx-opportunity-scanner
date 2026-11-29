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
  - 5 of 67 tickers return no data on Yahoo and stay missing:
    EKHO, QNBA, SUCE, GTHE (no Yahoo history at all) and ESRS
    (delisted Mar 2025). TradingView is charts-only since 2026-11-29
    (Mohamed's decision), so its data feed is NOT used as a fallback.
    OTMT.CA was removed from the universe 2026-11-29: it is a
    duplicate of OIH.CA (renamed 2018), not a data gap. No prices are
    ever invented.

## Fallback sources for the Yahoo-missing tickers (free, verified live 2026-11-29)

All 8 original gaps were probed live; every Yahoo variant (`.CA`,
bare, `.EG`, `.CAI`, `.CAX`, `period="max"`) returned 0 rows for the
old symbols, and Yahoo's own search returns no EGX quote for any of
them. Only the Yahoo rename aliases below are wired as a fallback.

| ticker | status | coverage from | verified sample (real returned rows) |
|---|---|---|---|
| MNHD.CA | ✅ covered | Yahoo, renamed symbol **MASR.CA** (`app/data/aliases.py`) | 482 rows 2024-12-01 → 2026-11-26, close 6.35 on 2026-11-26 (Madinet Nasr → Madinet Masr, 2023) |
| PIOH.CA | ✅ covered | Yahoo, renamed symbol **ASPI.CA** (`app/data/aliases.py`) | 482 rows 2024-12-01 → 2026-11-26, close 0.307 on 2026-11-26 (Pioneers Holding → Aspire Capital, Oct 2021) |
| EKHO.CA | ❌ missing | no Yahoo history | Renamed Valmore Holding Dec 2025. A TradingView feed (EGX:VLMR, 484 rows, close 0.644 on 2026-11-26) was verified live 2026-11-29 but is NOT used: TradingView is charts-only per Mohamed's decision 2026-11-29, and the feed adapter was removed. |
| QNBA.CA | ❌ missing | no Yahoo history | A TradingView feed (EGX:QNBE, 485 rows, close 55.69 on 2026-11-26) was verified live 2026-11-29 but is NOT used, for the same charts-only reason. |
| SUCE.CA | ❌ missing | no Yahoo history | Delisted Dec 2020; a thin TradingView OTC series (EGX:SUCE, ~90 bars/yr) was verified live 2026-11-29 but is NOT used, for the same charts-only reason. |
| GTHE.CA | ❌ missing | no Yahoo history | Delisted Sep 2019; a thin TradingView OTC series (EGX:GTHE, ~90 bars/yr) was verified live 2026-11-29 but is NOT used, for the same charts-only reason. |
| OTMT.CA | ➖ removed | — (already covered as **OIH.CA**) | OTMT was renamed Orascom Investment Holding in 2018; OIH.CA already returns full Yahoo history. Removed from `tickers.csv` 2026-11-29 — a duplicate, not a data gap. |
| ESRS.CA | ❌ missing | no keyless source found | Delisted from EGX 13 Mar 2025 (voluntary, buyback EGP 138.15); only an OTC facility remains. No Yahoo rows, no TradingView symbol (EGX:ESRS → 404). EODHD lists ESRS.EGX (prev. close 141.15) but needs a free API-key signup — not created, not verified live, and not approved by Mohamed. |

How the fallback is wired: `run_pipeline.py::download_all` first
fetches everything from yfinance (unchanged path for the 60 working
tickers), then re-fetches still-missing tickers under their Yahoo alias.
That is the only fallback. Provenance is recorded per ticker in
`coverage.json` (`source` + `via`, e.g. `{"source": "yfinance",
"via": "MASR.CA"}`).

## TradingView — charts ONLY (decision reaffirmed 2026-11-29)

- **What:** the frontend embeds TradingView's charting library /
  lightweight-charts widget to *display* charts. That is its only
  role, and it stays that way.
- **History:** on 2026-11-29 a keyless TradingView data feed
  (`tradingview-datafeed`, for EKHO/QNBA/SUCE/GTHE) was briefly wired
  as a fallback and verified live. Mohamed decided the same day to
  keep TradingView charts-only, so the adapter
  (`app/data/tradingview_adapter.py`) and the dependency were removed
  and the 4 tickers went back to missing. See `GET /api/sources`.
- The backend never scrapes tradingview.com pages and holds no
  TradingView credentials.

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
  Note: EODHD does have a free plan (API key via free signup) and its
  EGX pages list QNBA.EGX and ESRS.EGX with live prices, so it is the
  known fallback for ESRS.CA — but no key was created, no live EODHD
  call was verified, and Mohamed did not approve the signup, so it is
  NOT wired in.
- **Broker sites:** never scraped, never logged into (per spec).

## Other free sources tried and rejected (2026-11-29)

- **Stooq** (`stooq.com/q/d/l/?s=<sym>.eg`): returns a JS-verification
  wall even for a working control (COMI) — unusable from a script.
- **investpy / investing.com:** the Egypt stock list loads (236
  names) but every historical-data call fails (connection reset /
  chunked-encoding errors, including for the COMI control) — the
  endpoint is blocked from this environment.
- **tvdatafeed (PyPI):** removed from PyPI; GitHub clone is blocked
  from this environment. The maintained fork `tradingview-datafeed`
  (PyPI, MIT) was briefly used for a fallback adapter on 2026-11-29,
  verified live — then removed the same day when Mohamed decided to
  keep TradingView charts-only.
- **EGX official site (egx.com.eg):** no free bulk-download or public
  API surfaced in search; a direct fetch failed (network error),
  so it is unverified — not a usable source from here.
- **Finnhub free tier:** has EGX data (MASR.CA seen in results) but
  needs an API-key signup; not needed — Yahoo covers everything
  except the 5 missing tickers, and only ESRS has a known free-key
  path (EODHD, not approved).
- **egxapi.com:** a third-party "EGX API" claiming a free key and full
  history; brand-new developer preview, not the exchange itself —
  not verified, not used.

## Endpoint

`GET /api/sources` returns this same information as JSON.
