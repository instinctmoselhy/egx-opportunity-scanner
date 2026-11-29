import { COVERAGE, MODELS, OPPORTUNITIES, OVERVIEW, SECTORS, TICKERS, candlesFor, egx30Series } from './sample-data';

export const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api';

export type ApiStatus = 'online' | 'offline';

async function fetchApi<T>(path: string, timeoutMs = 2500): Promise<T> {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_URL}${path}`, { signal: ctrl.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return (await res.json()) as T;
  } finally {
    clearTimeout(t);
  }
}

async function fetchLocal<T>(path: string): Promise<T> {
  const res = await fetch(`/data/${path}`);
  if (!res.ok) throw new Error(`local ${path} missing`);
  return (await res.json()) as T;
}

/** Try backend -> public/data/*.json -> embedded sample data. Never throws. */
export async function loadWithFallback<T>(apiPath: string, localFile: string, sample: T): Promise<{ data: T; source: 'api' | 'local' | 'sample' }> {
  try {
    const data = await fetchApi<T>(apiPath);
    return { data, source: 'api' };
  } catch {
    try {
      const data = await fetchLocal<T>(localFile);
      return { data, source: 'local' };
    } catch {
      return { data: sample, source: 'sample' };
    }
  }
}

export async function loadOverview() {
  return loadWithFallback('/overview', 'overview.json', {
    ...OVERVIEW,
    tickers: TICKERS,
    sectors: SECTORS,
    egx30Series: egx30Series(),
  });
}

export async function loadOpportunities() {
  return loadWithFallback('/opportunities', 'opportunities.json', OPPORTUNITIES);
}

export async function loadModels() {
  return loadWithFallback('/models', 'models.json', MODELS);
}

export async function loadCoverage() {
  return loadWithFallback('/coverage', 'coverage.json', COVERAGE);
}

export async function loadStock(ticker: string) {
  const info = TICKERS.find((x) => x.ticker === ticker.toUpperCase());
  const sample = {
    ticker: ticker.toUpperCase(),
    info: info ?? { ticker: ticker.toUpperCase(), nameAr: ticker.toUpperCase(), nameEn: ticker.toUpperCase(), sector: '—', sectorAr: '—', price: 50, changePct: 0, volume: 0, turnover: 0 },
    candles: candlesFor(ticker.toUpperCase(), info?.price ?? 50),
    opportunity: OPPORTUNITIES.find((o) => o.ticker === ticker.toUpperCase()) ?? null,
  };
  return loadWithFallback(`/stock/${ticker.toUpperCase()}`, `stock-${ticker.toUpperCase()}.json`, sample);
}

export async function setActiveModel(model: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_URL}/models/active`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model }),
    });
    return res.ok;
  } catch {
    return false;
  }
}

export function fmt(n: number, digits = 2): string {
  return n.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
export function fmtPct(n: number): string {
  return `${n > 0 ? '+' : ''}${n.toFixed(2)}%`;
}
