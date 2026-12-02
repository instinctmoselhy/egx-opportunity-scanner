export interface TickerInfo {
  ticker: string;
  nameAr: string;
  nameEn: string;
  sector: string;
  sectorAr: string;
  price: number;
  changePct: number;
  volume: number;
  turnover: number;
  dataDate?: string;
}

export interface Candle {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface Opportunity {
  ticker: string;
  nameAr: string;
  nameEn: string;
  confidence: number;
  entry: number;
  target: number;
  stop: number;
  rr: number;
  reasonAr: string;
  reasonEn: string;
  sharpe: number;
  hitRate: number;
  maxDD: number;
  model: string;
  price: number;
  changePct: number;
}

export interface ModelRow {
  name: string;
  sharpe: number;
  hitRate: number;
  maxDD: number;
  avgReturn: number;
  trades: number;
  walkForward: number[];
}

export type CoverageStatus = 'ok' | 'stale' | 'missing' | 'suspended';

export interface CoverageRow {
  ticker: string;
  nameAr: string;
  status: CoverageStatus;
  lastUpdate: string;
  days: number;
  noteAr: string;
  noteEn: string;
}

export interface SectorRow {
  nameAr: string;
  nameEn: string;
  changePct: number;
  count: number;
}

export interface MoverRow {
  ticker: string;
  nameAr: string;
  nameEn: string;
  changePct: number;
  close: number;
  volume: number;
}

export interface OverviewData {
  egx30: number;
  egx30ChangePct: number;
  turnover: number;
  advancers: number;
  decliners: number;
  unchanged: number;
  date: string;
  generatedAt: string;
  isProxy: boolean;
  indexNote: string;
  tickersCovered: number;
  tickers: TickerInfo[];
  sectors: SectorRow[];
  gainers: MoverRow[];
  losers: MoverRow[];
  egx30Candles: Candle[];
}

export interface SuppressedRow {
  ticker: string;
  nameAr: string;
  reason: string;
}

export interface StockData {
  ticker: string;
  info: TickerInfo | null;
  candles: Candle[];
  opportunity: Opportunity | null;
}
