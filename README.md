# EGX Opportunity Scanner — ماسح فرص البورصة المصرية

Arabic-first (RTL) dark trading terminal for the Egyptian Exchange (EGX).
Short-term opportunities (3–5 day hold), with a hybrid ML + technical-analysis
signal, walk-forward model comparison, and backtests with Egyptian fees.

> **Disclaimer — تحليل فقط وليس توصية استثمارية. لا يوجد تداول آلي ولا تنفيذ أوامر.**
> Analysis only, not investment advice. No auto-trading, no order placement.

## What it is

- **Backend:** Python FastAPI (`backend/`), PostgreSQL via `DATABASE_URL`
  (SQLite fallback `backend/data/egx.db`), APScheduler daily refresh 16:00
  and weekly retrain Sunday 06:00 Africa/Cairo.
- **Frontend:** Next.js 14 + Tailwind (`frontend/`), Arabic-first RTL with
  English toggle, TradingView lightweight-charts + embedded TradingView
  Advanced Chart widget, mobile friendly.
- **Data (free, automatic — no manual entry):** Yahoo Finance / yfinance
  (`.CA` tickers, `^CASE30`), cached in the database. Pluggable adapter
  (`backend/app/data/`): `yfinance` primary, CSV upload adapter.
  TradingView is charts-only, never a bulk data source. See
  `backend/data/sources.md` and `GET /api/sources`.
- **Features:** RSI, MACD, EMA/SMA, ATR, Bollinger, volume spikes, breadth,
  relative strength vs the index.
- **Models:** XGBoost, LightGBM, Random Forest, LSTM (sklearn-MLP fallback,
  labelled as such — no torch), plus ensemble. Walk-forward validation,
  ranked by Sharpe / hit rate / max drawdown; you choose the active model.
- **Hybrid signal:** one signal combining ML forecast (60%) + technical
  confluence (40%), with an agreement gate — if ML and TA disagree, the
  signal is suppressed (see `backend/data/suppressed.json`). Entry / target /
  stop all derive from that same decision, so they can never contradict
  the forecast.
- **Backtest:** 0.33% fees per side (0.25% commission + exchange/clearing)
  + 0.10% slippage. No signal is shown without its backtest stats.

## Honest metrics (2026-11-29 ~21:00 UTC, data through 2026-11-26)

Walk-forward, 25,680 rows, 60 tickers, target = 5-day return > +2%.
Latest retrain (registry v20261129-2052) after the TradingView feed was
removed again and OTMT was dropped from the universe; LightGBM tuning
(num_leaves 31→63, min_child 50) kept:

| Model | Hit rate | Sharpe | Max DD | AUC |
|---|---:|---:|---:|---:|
| LightGBM (best) | 0.595 | 3.05 | −0.196 | 0.513 |
| LSTM (MLP fallback) | 0.621 | 2.25 | −0.193 | 0.513 |
| Ensemble | 0.623 | 1.84 | −0.191 | — |
| Random Forest | 0.651 | 1.19 | −0.171 | 0.513 |
| XGBoost | 0.623 | 0.88 | −0.203 | 0.513 |

Hybrid (ML+TA, LightGBM): hit **0.645**, Sharpe **2.78**, max DD −0.140.
TA-only: hit 0.594, Sharpe 3.95. AUC ≈ 0.51 throughout — the edge
is real but weak. Precision ≈ 0.35, recall ≈ 0.07–0.22. Earlier runs:
evening §12 run had LightGBM Sharpe 2.64 / hybrid 0.645 / 3.40 and the
morning run (11:05 UTC) 2.66 / hybrid 0.650 / 2.28 — kept in
`backend/VERIFICATION.md` §6 and §12; the latest numbers are in §13.
Caution: absolute Sharpe carries roughly ±0.5 of data/seed noise (it
moved 2.66 → 2.06 on a plain re-download, and XGBoost fell 2.30 →
0.88 when 2 tickers joined the universe), and the last fold Sharpe is
still negative. Full detail in `backend/VERIFICATION.md`.

**Opportunities on 2026-11-26: 0.** The market was broadly weak
(breadth 25 advancers vs 29 decliners) and every ticker was suppressed
by the hybrid gate / quality filter (confidence ≥ 0.60, backtest Sharpe > 0,
hit rate > 0.50). That is expected behaviour, not a bug — see
`backend/data/suppressed.json` (60 suppressed).

Coverage: **62 of 67 tickers OK**, 5 missing on Yahoo (EKHO, QNBA,
SUCE, GTHE, ESRS) — recorded in `backend/data/coverage.json`.
Yahoo renames MNHD→MASR and PIOH→ASPI are covered. OTMT was removed
from the universe (renamed to OIH in 2018, already covered). ESRS is
permanently missing (delisted Mar 2025; only path is a free EODHD key,
not approved). ORAS.CA returns a flat zero-volume Yahoo series, so it
is covered for prices but excluded from training. TradingView is
charts-only — its data feed was added and removed again the same day
(2026-11-29) per Mohamed's decision, and supplies no price data.
`^CASE30` history on Yahoo is a single bar, so the index chart / relative
strength use a labelled equal-weighted proxy built from real closes.

## Static web app (no server, no database)

The frontend is a fully static Next.js export: it needs no backend, no
database and no card-bearing host. Every page reads plain JSON from
`frontend/public/data/`, generated from the committed data in `backend/data/`.

```bash
python3 scripts/build_static_data.py      # backend/data -> frontend/public/data
cd frontend && npm ci && npm run build    # writes frontend/out/
```

`scripts/build_static_data.py` writes `overview.json`, `tickers.json`,
`models.json`, `coverage.json`, `opportunities.json`, `suppressed.json`, one
`stock-<TICKER>.json` per covered ticker (real daily candles) and
`lib/tickers.generated.ts` (the ticker list used to prerender the stock pages).
Re-run it after every pipeline run, otherwise the app keeps showing the date of
the last run (it prints that date on the home page).

Deploying `frontend/out/` as plain files works on any static host:

- **Vercel / Netlify / Cloudflare Pages:** build command `npm run build`,
  output directory `frontend/out`, no environment variables.
- **GitHub Pages:** set `NEXT_PUBLIC_BASE_PATH=/<repo-name>` at build time, then
  publish the contents of `frontend/out` (Pages -> Source: GitHub Actions, or a
  `gh-pages` branch). A workflow that does this needs a token with the
  `workflow` scope, so it is not included here.

The FastAPI backend is still there for local research and for the daily
pipeline; the static site does not call it.

## Run it

```bash
# backend
cd backend
python3 -m venv ../.venv && ../.venv/bin/pip install -r requirements.txt
../.venv/bin/python run_pipeline.py        # download + retrain (~15 min)
../.venv/bin/python tests/test_metrics.py
../.venv/bin/uvicorn app.main:app --port 8000

# frontend
cd frontend
npm install
npm run dev    # http://localhost:3000
npm run build
```

Or `docker compose up` from the project root (Postgres + backend + frontend).

## API

`GET /api/health`, `/api/market/overview`, `/api/opportunities`,
`/api/stocks/{ticker}`, `/api/models/comparison`,
`POST /api/models/active`, `/api/coverage`, `/api/alerts`,
`POST /api/data/refresh`, `/api/portfolio/valuate`, `GET /api/sources`.
