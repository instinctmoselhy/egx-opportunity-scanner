# EGX Opportunity Scanner — Frontend

Arabic-first (RTL, default Arabic) dark trading terminal for the Egyptian Exchange (EGX).
Next.js 14 (App Router) + Tailwind CSS + TypeScript + TradingView lightweight-charts.

## Run

```bash
npm install
npm run dev    # http://localhost:3000
npm run build  # production build
npm start      # serve the production build on :3000
```

Node 24 verified (`node -v` → v24.22.1).

## Backend

The UI fetches from the FastAPI backend:

```
NEXT_PUBLIC_API_URL=http://localhost:8000/api   # default
```

Expected endpoints: `GET /overview`, `GET /opportunities`, `GET /models`,
`POST /models/active`, `GET /coverage`, `GET /stock/{TICKER}`.

**Fallback (no backend needed to view the UI):** if the backend is
unreachable (2.5 s timeout), the app falls back to `public/data/*.json`,
then to embedded sample data in `lib/sample-data.ts` (realistic EGX
tickers: COMI, ETEL, TMGH, HRHO, FWRY, EAST, ORAS, EKHO, SWDY, ABUK,
AMOC, JUFO). A banner marks sample data clearly.

## Pages

| Route | Contents |
|---|---|
| `/` | Market overview: EGX30 chart, breadth gauge, sector heatmap, top gainers/losers, turnover |
| `/opportunities` | Ranked opportunities: ticker, Arabic name, confidence, entry, target, stop, R/R, Arabic reason, backtest Sharpe / hit-rate / max drawdown — never a signal without backtest stats |
| `/stock/[ticker]` | Candlestick chart (lightweight-charts) + EMA20/50, RSI, forecast band (target/stop lines), signal history |
| `/models` | Model comparison ranked by Sharpe / hit-rate / max drawdown, walk-forward chart, choose active model (POST to backend, persisted in localStorage) |
| `/portfolio` | Manual holdings (ticker, qty, avg cost) in localStorage; P&L, distance to stop, Hold/Trim/Exit |
| `/coverage` | Coverage report: ok / stale / missing / suspended tickers |
| `/alerts` | Alerts on entry/target/stop, computed client-side from latest prices, localStorage |

## Components

`components/TickerTape.tsx`, `MarketOverview.tsx`, `OpportunityTable.tsx`,
`StockChart.tsx` (lightweight-charts), `SectorHeatmap.tsx`, `ModelTable.tsx`,
`PortfolioTable.tsx`, `LanguageToggle.tsx`, `Disclaimer.tsx`,
`LanguageProvider.tsx`, `Header.tsx`.

i18n: `lib/i18n.ts` — full Arabic/English dictionary, EN/عربي toggle switches
`dir` rtl ↔ ltr and all labels. Default: Arabic.

## Disclaimer

> تحليل فقط وليس توصية استثمارية، لا تداول آلي ولا تنفيذ أوامر.
> Analysis only, not investment advice, no auto-trading, no order placement.

Backtests include Egyptian fees: 0.25% commission + exchange & clearing
≈ 0.33% per side + slippage. No broker sites are scraped or logged into;
data comes from the backend (yfinance `.CA` tickers) or the local fallback.
