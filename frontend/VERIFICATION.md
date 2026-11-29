# Verification — EGX Opportunity Scanner Frontend

Date: 2026-11-29 (updated: free TradingView integration added)
Environment: Node v24.22.1, npm 10.9.4

## TradingView integration (free, no API key) — 2026-11-29

- New component [components/TradingViewChart.tsx](sandbox://workspace/egx-opportunity-scanner/frontend/components/TradingViewChart.tsx):
  embeds the official TradingView Advanced Real-Time Chart widget
  (`https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js`),
  symbol `EGX:<TICKER>` (e.g. `EGX:COMI` from `COMI.CA`), dark theme,
  locale `ar`/`en` (follows the language toggle), interval `D`,
  timezone `Africa/Cairo`, studies RSI / MACD / Bollinger Bands
  (`RSI@tv-basicstudies`, `MACD@tv-basicstudies`, `BB@tv-basicstudies`).
  Widget script is injected client-side in `useEffect` and re-created when
  the symbol or language changes. No paid API, no API key, no scraping —
  chart + data are served by TradingView's own embed.
- `/stock/[ticker]` page: toggle between **«شارت TradingView»** (default)
  and **«شارت داخلي»** (existing lightweight-charts candlesticks with
  EMA20/50 + target/stop lines). Toggle is a pair of buttons with
  `aria-pressed`; the lightweight chart is still rendered when selected.
- Data note in the UI (stock page, next to the toggle, in both languages):
  ar «البيانات تُجلب تلقائياً من Yahoo Finance وتُحدَّث يومياً — لا حاجة
  لإدخال أي بيانات يدوياً.» / en «Market data is fetched automatically
  from Yahoo Finance and updated daily — no manual data entry needed.»
  New i18n keys `chartTradingView`, `chartLightweight`, `dataAutoNote`
  added to `lib/i18n.ts` (ar + en).
- `npm run build` after the change — ✅ **passed**, `✓ Compiled
  successfully`, 9 pages generated; `/stock/[ticker]` 3.65 kB / 148 kB
  First Load JS (was 2.8 kB / 147 kB).
- Runtime smoke test (`npm start`, port 3001): `/stock/COMI` → **200**,
  HTML contains «شارت TradingView», «شارت داخلي» and the auto-data note.
  Server stopped afterwards (port 3001 free).
- Not verified live: the TradingView widget itself renders in the browser
  (it loads TradingView's script client-side); the HTTP smoke test confirms
  the page shell, toggle and note, not the widget canvas pixels. The
  widget requires internet access to `s3.tradingview.com` at view time.
- `backend/` untouched.

## Build (original)

- `npm install` — ✅ passed (106 packages; only warning: Next 14.2.5
  deprecation / security advisory — "Please upgrade to a patched version",
  see https://nextjs.org/blog/security-update-2025-12-11. No action taken:
  spec pins Next.js 14.)
- `npm run build` — ✅ **passed on first attempt**, `✓ Compiled successfully`,
  types + linting passed, 9 static pages generated.

Routes from build output:

| Route | Size | First Load JS |
|---|---|---|
| `/` | 2.57 kB | 147 kB |
| `/opportunities` | 1.14 kB | 102 kB |
| `/models` | 1.32 kB | 95.1 kB |
| `/portfolio` | 1.69 kB | 95.4 kB |
| `/coverage` | 830 B | 94.6 kB |
| `/alerts` | 1.38 kB | 95.1 kB |
| `/stock/[ticker]` (dynamic) | 2.8 kB | 147 kB |
| `/_not-found` | 871 B | 88 kB |

## Runtime smoke test (`npm start`, port 3000)

All HTTP 200:

- `/` → 200 (24,568 B) — Arabic title "ماسح فرص البورصة المصرية" present in HTML
- `/opportunities` → 200 — "الفرص المرتبة" present
- `/models` → 200
- `/portfolio` → 200
- `/coverage` → 200
- `/alerts` → 200
- `/stock/COMI` → 200 — "COMI" present
- `/data/opportunities.json` → 200, `/data/overview.json` → 200,
  `/data/models.json` → 200, `/data/coverage.json` → 200,
  `/data/stock-COMI.json` → 200

Server stopped after the test (port 3000 free again).

## Fallback behaviour (verified by design + smoke test)

- `lib/api.ts` `loadWithFallback()`: backend (`NEXT_PUBLIC_API_URL`,
  default `http://localhost:8000/api`, 2.5 s timeout) → `public/data/*.json`
  → embedded sample data in `lib/sample-data.ts`. Never throws.
- Backend was **not running** during the smoke test, so the served pages
  render from the local fallback and show the banner
  "الخادم الخلفي غير متصل — تُعرض بيانات تجريبية محلية" (backend offline —
  sample data). Sample tickers: COMI, ETEL, TMGH, HRHO, FWRY, EAST, ORAS,
  EKHO, SWDY, ABUK, AMOC, JUFO with Arabic names.
- `public/data/` contains: `overview.json`, `opportunities.json`,
  `models.json`, `coverage.json`, `stock-COMI.json` (all served 200 above).

## What was NOT verified live

- Real backend integration (no FastAPI backend exists yet in this workspace —
  another agent builds `backend/`). The `POST /models/active` call in
  `ModelTable` degrades gracefully to localStorage when the backend is down.
- lightweight-charts candlesticks render client-side in the browser; the
  HTTP smoke test confirms the page shell + data load, not the canvas pixels.
  Chart code uses the lightweight-charts v4 API (`createChart`,
  `addCandlestickSeries`, `addLineSeries`, EMA20/50 overlays, target/stop
  price lines) and compiled under TypeScript strict mode.
- No broker sites scraped or logged into (by design — data only via the
  backend API or local fallback files).
