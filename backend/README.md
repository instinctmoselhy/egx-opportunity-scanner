# EGX Opportunity Scanner — Backend

FastAPI + pandas + sklearn/XGBoost/LightGBM backend for the Egyptian
Exchange (EGX). Short-term (3–5 day) trading opportunities, Arabic-first.

> **Disclaimer: تحليل فقط وليس نصيحة استثمارية. لا يوجد تداول آلي ولا تنفيذ أوامر.**
> Analysis only, not investment advice. No auto-trading, no order placement.

## Run

```bash
cd backend
# use the project venv (already has the deps)
../.venv/bin/python -m pip install -r requirements.txt   # xgboost/lightgbm/pyarrow
../.venv/bin/python run_pipeline.py   # download (yfinance), train, backtest, write data/*.json
../.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Docker: `docker compose up --build` at the project root (postgres + backend + frontend placeholder).

## Data

**FREE first (Mohamed's decision): yfinance is the free automatic primary
source. No paid data API (EODHD / Twelve Data / etc.) is integrated.
TradingView is charts-only in the frontend — it is not a data source
(no bulk data API, no scraping). Full statement: `data/sources.md`
and `GET /api/sources`.**

- Primary source: Yahoo Finance (`yfinance`), tickers `*.CA`, index `^CASE30`,
  `auto_adjust=True` (splits handled), retries, batch download.
  Free, automatic, scheduled daily refresh — no manual data entry.
- Universe: `data/tickers.csv` (68 tickers + ^CASE30, Arabic/English names, sector).
- Pluggable: `app/data/base.py` (BaseAdapter) → `yfinance_adapter.py`,
  `csv_adapter.py` (upload CSVs to `data/uploads/<TICKER>.csv`),
  `app/data/registry.py` — switch with `DATA_SOURCE=yfinance|csv`.
  A paid API is a new BaseAdapter + one `register()` call.
- Missing / stale tickers are reported in `data/coverage.json`; prices are
  never invented. Suspended stocks return empty and are flagged missing.
- DB: Postgres via `DATABASE_URL`, else SQLite `data/egx.db`
  (tables: prices, signals, model_runs, alerts).

## Models

Target: 5-day forward return; direction = return > +1%.
Features: RSI(14), MACD, EMA 9/20/50/200, SMA 20/50, ATR(14), Bollinger
20/2, volume spike, breadth, relative strength vs ^CASE30, returns 1/3/5/10/20d,
volatility — pure pandas/numpy in `app/features/indicators.py`.

Models (`app/models/`): XGBoost, LightGBM, Random Forest, LSTM
(torch if installed, else TensorFlow, else a documented sklearn-MLP
fallback labelled `lstm (MLP fallback)`), plus an ensemble (mean of probs).
Walk-forward validation: 5 expanding-window folds; metrics Sharpe, hit
rate, max drawdown, precision/recall, AUC. A model is "stable" only if
hit rate > 0.50 and Sharpe > 0 in all but at most one fold. Versions +
metrics are logged to `data/model_registry.json`; retraining runs weekly
(Sunday 06:00 Africa/Cairo, `app/scheduler.py`); daily refresh at 16:00
after EGX close.

## Hybrid signal (one signal, ML + TA)

There is exactly one signal — the ML leg and the TA leg never speak
separately (`app/signals/hybrid.py` is the single source of truth,
used by training, live signals and the backtest):

- **TA confluence score 0–100** from the same indicators the models
  use as features: RSI (20), MACD (15), EMA trend (15), price vs
  SMA50 (10), Bollinger %b (15), volume spike (10), relative strength
  vs the index (15). ≥55 = bullish, ≤45 = bearish, else neutral.
- **Hybrid probability** = 0.6 × ML prob + 0.4 × (TA score / 100);
  **hybrid expected return** = 0.6 × ML forecast + 0.4 × TA-implied
  return (TA score mapped to ±5%).
- **Agreement gate**: if ML direction and TA direction disagree, the
  ticker is suppressed (recorded in `data/suppressed.json`, never
  shown as a buy). A buy is emitted only if the gate passes,
  hybrid prob ≥ 0.55 and hybrid expected return > 0.
- **Entry / target / stop come from that same decision**: entry =
  last close; stop = entry − 1.5×ATR (floored at −5%); target =
  entry + max(2×ATR, hybrid expected move), capped at +25%; if the
  capped target cannot deliver risk:reward ≥ 1.5 the signal is
  suppressed. Forecast, target and stop can therefore never
  contradict each other (this fixed the AMER.CA case where the ML
  forecast was negative while the TA rule still said "buy, +16%").
- **Walk-forward compares hybrid vs ML-only vs TA-only** on the same
  out-of-sample rows (`models.json → strategy_comparison`, and per
  model under `models.<name>.strategies`). The per-opportunity
  backtest stats are computed from the hybrid signals themselves.
- A data refresh never overwrites `opportunities.json` with
  rule-fallback signals; only a retrain with fitted models writes it.

## Backtest

`app/backtest/engine.py`: 0.33% fees per side (0.25% commission +
exchange/clearing) + 0.10% slippage per side, entry at next open, exit at
target / stop / 5-day timeout. **No signal is emitted without its
backtest stats** (`backtest_sharpe`, `backtest_hit_rate`,
`backtest_max_dd`, `backtest_n_trades`).

## API

| Endpoint | Description |
|---|---|
| GET /api/health | status, data source, active model |
| GET /api/market/overview | index, breadth, sector heatmap, gainers/losers, turnover |
| GET /api/opportunities?model=ensemble&limit=20 | ranked opportunities |
| GET /api/stocks/{ticker} | candles + indicators + forecast band + anomalies |
| GET /api/models/comparison | walk-forward comparison, ranking |
| POST /api/models/active `{"model": "xgboost"}` | choose active model |
| GET /api/coverage | missing / stale tickers |
| GET /api/alerts | entry / target / stop / anomaly alerts |
| POST /api/data/refresh | re-run download + signals |
| GET /api/portfolio/valuate?holdings=COMI.CA:10@50 | manual holdings P&L, distance to stop, hold/trim/exit |

## Layout

```
backend/
  app/main.py app/config.py app/db.py app/scheduler.py
  app/data/{base,yfinance_adapter,csv_adapter,registry}.py
  app/features/indicators.py
  app/models/{train,xgb_model,lgbm_model,rf_model,lstm_model,ensemble}.py
  app/backtest/engine.py
  app/signals/generator.py
  run_pipeline.py  requirements.txt  Dockerfile  README.md
  data/{tickers.csv,prices.parquet,market.json,opportunities.json,
        models.json,coverage.json,alerts.json,model_registry.json,egx.db}
```
