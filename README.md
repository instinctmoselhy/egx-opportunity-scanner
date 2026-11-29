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

## Honest metrics (2026-11-29, data through 2026-11-26)

Walk-forward, 24,824 rows, 58 tickers, target = 5-day return > +2%:

| Model | Hit rate | Sharpe | Max DD | AUC |
|---|---:|---:|---:|---:|
| LightGBM (best) | 0.612 | 2.66 | −0.204 | 0.519 |
| XGBoost | 0.624 | 2.30 | −0.214 | 0.517 |
| LSTM (MLP fallback) | 0.612 | 2.21 | −0.221 | 0.515 |
| Ensemble | 0.625 | 1.96 | −0.206 | — |
| Random Forest | 0.650 | 0.65 | −0.186 | 0.514 |

Hybrid (ML+TA): hit **0.650**, Sharpe 2.28, max DD −0.170. TA-only: hit 0.594,
Sharpe 4.01. AUC ≈ 0.51–0.52 throughout — the edge is real but weak.
Precision ≈ 0.36, recall ≈ 0.19–0.33. Full detail in
`backend/VERIFICATION.md`.

**Opportunities on 2026-11-26: 0.** The market was broadly weak
(breadth 24 advancers vs 29 decliners) and every ticker was suppressed
by the hybrid gate / quality filter (confidence ≥ 0.60, backtest Sharpe > 0,
hit rate > 0.50). That is expected behaviour, not a bug — see
`backend/data/suppressed.json`.

Coverage: 60 of 68 tickers OK, 8 missing on Yahoo (EKHO, MNHD, ESRS, SUCE,
QNBA, PIOH, GTHE, OTMT) — recorded in `backend/data/coverage.json`.
`^CASE30` history on Yahoo is a single bar, so the index chart / relative
strength use a labelled equal-weighted proxy built from real closes.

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
