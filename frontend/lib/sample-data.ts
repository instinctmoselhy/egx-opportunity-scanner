// Realistic EGX sample data — used ONLY as a fallback when the FastAPI
// backend (http://localhost:8000/api) is unreachable, and copied to
// public/data/*.json. Prices are illustrative, not live market data.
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
export interface CoverageRow {
  ticker: string;
  nameAr: string;
  status: 'ok' | 'missing' | 'stale' | 'suspended';
  lastUpdate: string;
  days: number;
  noteAr: string;
  noteEn: string;
}

export const TICKERS: TickerInfo[] = [
  { ticker: 'COMI', nameAr: 'البنك التجاري الدولي', nameEn: 'Commercial International Bank', sector: 'Banks', sectorAr: 'بنوك', price: 88.4, changePct: 2.1, volume: 4230000, turnover: 374000000 },
  { ticker: 'ETEL', nameAr: 'المصرية للاتصالات', nameEn: 'Telecom Egypt', sector: 'Telecom', sectorAr: 'اتصالات', price: 42.15, changePct: 1.4, volume: 1850000, turnover: 78000000 },
  { ticker: 'TMGH', nameAr: 'طلعت مصطفى القابضة', nameEn: 'Talaat Moustafa Group', sector: 'Real Estate', sectorAr: 'عقارات', price: 61.2, changePct: 3.8, volume: 5120000, turnover: 313000000 },
  { ticker: 'HRHO', nameAr: 'المجموعة المالية هيرميس', nameEn: 'EFG Hermes', sector: 'Financial Services', sectorAr: 'خدمات مالية', price: 24.9, changePct: -0.8, volume: 2100000, turnover: 52000000 },
  { ticker: 'FWRY', nameAr: 'فوري لتكنولوجيا البنوك', nameEn: 'Fawry', sector: 'Fintech', sectorAr: 'تكنولوجيا مالية', price: 9.85, changePct: 4.6, volume: 8900000, turnover: 88000000 },
  { ticker: 'EAST', nameAr: 'الشرقية للدخان', nameEn: 'Eastern Company', sector: 'Consumer', sectorAr: 'سلع استهلاكية', price: 28.3, changePct: -1.2, volume: 950000, turnover: 27000000 },
  { ticker: 'ORAS', nameAr: 'أوراسكوم للإنشاءات', nameEn: 'Orascom Construction', sector: 'Construction', sectorAr: 'إنشاءات', price: 312.0, changePct: 1.9, volume: 420000, turnover: 131000000 },
  { ticker: 'EKHO', nameAr: 'القابضة المصرية الكويتية', nameEn: 'Egyptian Kuwaiti Holding', sector: 'Holding', sectorAr: 'قابضة', price: 1.42, changePct: 0.7, volume: 12400000, turnover: 17600000 },
  { ticker: 'SWDY', nameAr: 'السويدي إليكتريك', nameEn: 'Elsewedy Electric', sector: 'Industrials', sectorAr: 'صناعة', price: 96.5, changePct: 2.7, volume: 1680000, turnover: 162000000 },
  { ticker: 'ABUK', nameAr: 'أبو قير للأسمدة', nameEn: 'Abu Qir Fertilizers', sector: 'Fertilizers', sectorAr: 'أسمدة', price: 74.8, changePct: -2.3, volume: 1100000, turnover: 82000000 },
  { ticker: 'AMOC', nameAr: 'أموك', nameEn: 'Alexandria Mineral Oils', sector: 'Energy', sectorAr: 'طاقة', price: 12.6, changePct: 1.1, volume: 3400000, turnover: 43000000 },
  { ticker: 'JUFO', nameAr: 'جهينة للصناعات الغذائية', nameEn: 'Juhayna', sector: 'Food', sectorAr: 'أغذية', price: 31.4, changePct: 0.4, volume: 720000, turnover: 23000000 },
];

export const OPPORTUNITIES: Opportunity[] = [
  { ticker: 'TMGH', nameAr: 'طلعت مصطفى القابضة', nameEn: 'Talaat Moustafa Group', confidence: 87, entry: 60.5, target: 67.0, stop: 57.2, rr: 1.96, reasonAr: 'اختراق مقاومة مع حجم أعلى من المتوسط 2.4× و RSI عند 58 وتقاطع EMA إيجابي وقوة نسبية أعلى من المؤشر.', reasonEn: 'Breakout above resistance on 2.4× average volume, RSI 58, bullish EMA cross, relative strength above the index.', sharpe: 1.84, hitRate: 0.62, maxDD: -0.08, model: 'Ensemble', price: 61.2, changePct: 3.8 },
  { ticker: 'FWRY', nameAr: 'فوري لتكنولوجيا البنوك', nameEn: 'Fawry', confidence: 82, entry: 9.6, target: 10.9, stop: 9.05, rr: 2.36, reasonAr: 'ارتداد من الحد السفلي لبولنجر مع قفزة حجم و MACD يعبر لأعلى.', reasonEn: 'Bounce off the lower Bollinger band with a volume spike and MACD crossing up.', sharpe: 1.61, hitRate: 0.58, maxDD: -0.11, model: 'XGBoost', price: 9.85, changePct: 4.6 },
  { ticker: 'COMI', nameAr: 'البنك التجاري الدولي', nameEn: 'Commercial International Bank', confidence: 78, entry: 87.0, target: 94.5, stop: 83.4, rr: 2.08, reasonAr: 'قوة نسبية مقابل EGX30 وثبات فوق EMA20 مع اتساع إيجابي في القطاع البنكي.', reasonEn: 'Relative strength vs EGX30, holding above EMA20, positive breadth in the banking sector.', sharpe: 1.42, hitRate: 0.55, maxDD: -0.07, model: 'LightGBM', price: 88.4, changePct: 2.1 },
  { ticker: 'SWDY', nameAr: 'السويدي إليكتريك', nameEn: 'Elsewedy Electric', confidence: 74, entry: 95.0, target: 103.0, stop: 90.5, rr: 1.78, reasonAr: 'زخم صاعد و ATR مستقر واختراق قمم 20 يوماً.', reasonEn: 'Upward momentum, stable ATR and a 20-day high breakout.', sharpe: 1.28, hitRate: 0.54, maxDD: -0.09, model: 'Ensemble', price: 96.5, changePct: 2.7 },
  { ticker: 'ETEL', nameAr: 'المصرية للاتصالات', nameEn: 'Telecom Egypt', confidence: 69, entry: 41.5, target: 45.2, stop: 39.6, rr: 1.95, reasonAr: 'تجميع هادئ فوق المتوسطات مع حجم متزايد تدريجياً.', reasonEn: 'Quiet accumulation above the moving averages with gradually rising volume.', sharpe: 1.05, hitRate: 0.51, maxDD: -0.12, model: 'Random Forest', price: 42.15, changePct: 1.4 },
];

export const MODELS: ModelRow[] = [
  { name: 'Ensemble', sharpe: 1.84, hitRate: 0.62, maxDD: -0.08, avgReturn: 0.041, trades: 214, walkForward: [1.2, 1.6, 1.9, 1.7, 2.0, 1.84] },
  { name: 'XGBoost', sharpe: 1.71, hitRate: 0.6, maxDD: -0.1, avgReturn: 0.038, trades: 198, walkForward: [1.1, 1.5, 1.8, 1.6, 1.9, 1.71] },
  { name: 'LightGBM', sharpe: 1.58, hitRate: 0.57, maxDD: -0.11, avgReturn: 0.034, trades: 203, walkForward: [1.0, 1.3, 1.6, 1.5, 1.7, 1.58] },
  { name: 'LSTM', sharpe: 1.22, hitRate: 0.54, maxDD: -0.14, avgReturn: 0.029, trades: 176, walkForward: [0.8, 1.1, 1.3, 1.0, 1.4, 1.22] },
  { name: 'Random Forest', sharpe: 1.05, hitRate: 0.52, maxDD: -0.13, avgReturn: 0.024, trades: 189, walkForward: [0.7, 0.9, 1.1, 1.0, 1.2, 1.05] },
];

export const COVERAGE: CoverageRow[] = [
  { ticker: 'COMI', nameAr: 'البنك التجاري الدولي', status: 'ok', lastUpdate: '2026-11-29', days: 0, noteAr: 'بيانات كاملة', noteEn: 'Complete data' },
  { ticker: 'TMGH', nameAr: 'طلعت مصطفى القابضة', status: 'ok', lastUpdate: '2026-11-29', days: 0, noteAr: 'بيانات كاملة', noteEn: 'Complete data' },
  { ticker: 'ETEL', nameAr: 'المصرية للاتصالات', status: 'ok', lastUpdate: '2026-11-29', days: 0, noteAr: 'بيانات كاملة', noteEn: 'Complete data' },
  { ticker: 'FWRY', nameAr: 'فوري', status: 'ok', lastUpdate: '2026-11-29', days: 0, noteAr: 'بيانات كاملة', noteEn: 'Complete data' },
  { ticker: 'ABUK', nameAr: 'أبو قير للأسمدة', status: 'stale', lastUpdate: '2026-11-25', days: 4, noteAr: 'آخر تحديث منذ 4 أيام', noteEn: 'Last update 4 days ago' },
  { ticker: 'EAST', nameAr: 'الشرقية للدخان', status: 'stale', lastUpdate: '2026-11-26', days: 3, noteAr: 'آخر تحديث منذ 3 أيام', noteEn: 'Last update 3 days ago' },
  { ticker: 'ORAS', nameAr: 'أوراسكوم للإنشاءات', status: 'missing', lastUpdate: '—', days: 0, noteAr: 'لا توجد بيانات يومية', noteEn: 'No daily data' },
  { ticker: 'EKHO', nameAr: 'القابضة المصرية الكويتية', status: 'suspended', lastUpdate: '2026-11-20', days: 9, noteAr: 'السهم موقوف عن التداول', noteEn: 'Trading suspended' },
];

export const SECTORS = [
  { nameAr: 'بنوك', nameEn: 'Banks', changePct: 1.8, count: 12 },
  { nameAr: 'عقارات', nameEn: 'Real Estate', changePct: 2.9, count: 18 },
  { nameAr: 'اتصالات', nameEn: 'Telecom', changePct: 1.2, count: 5 },
  { nameAr: 'خدمات مالية', nameEn: 'Financial Services', changePct: -0.6, count: 14 },
  { nameAr: 'صناعة', nameEn: 'Industrials', changePct: 2.1, count: 16 },
  { nameAr: 'أغذية', nameEn: 'Food', changePct: 0.3, count: 11 },
  { nameAr: 'أسمدة', nameEn: 'Fertilizers', changePct: -1.9, count: 4 },
  { nameAr: 'طاقة', nameEn: 'Energy', changePct: 0.9, count: 7 },
];

export const OVERVIEW = {
  egx30: 31245.6,
  egx30ChangePct: 1.24,
  turnover: 2840000000,
  advancers: 96,
  decliners: 58,
  unchanged: 34,
  date: '2026-11-29',
};

// Generate ~120 days of deterministic pseudo-random candles for a ticker.
export function candlesFor(ticker: string, seedPrice = 80) {
  let seed = 0;
  for (const c of ticker) seed = (seed * 31 + c.charCodeAt(0)) % 100000;
  let price = seedPrice;
  const out: { time: string; open: number; high: number; low: number; close: number; volume: number }[] = [];
  const start = new Date('2026-07-01T00:00:00Z');
  for (let i = 0; i < 120; i++) {
    const d = new Date(start);
    d.setDate(d.getDate() + i);
    if (d.getDay() === 5 || d.getDay() === 6) continue; // Fri/Sat weekend in Egypt
    const drift = Math.sin(seed + i / 9) * 0.006 + 0.0015;
    const shock = Math.sin(seed * 3 + i * 1.7) * 0.012;
    const open = price;
    const close = +(open * (1 + drift + shock)).toFixed(2);
    const high = +(Math.max(open, close) * (1 + Math.abs(Math.sin(i * 2.3)) * 0.008)).toFixed(2);
    const low = +(Math.min(open, close) * (1 - Math.abs(Math.cos(i * 1.9)) * 0.008)).toFixed(2);
    price = close;
    out.push({ time: d.toISOString().slice(0, 10), open, high, low, close, volume: Math.round(500000 + Math.abs(Math.sin(i * 3.1)) * 3000000) });
  }
  return out;
}

export function egx30Series() {
  return candlesFor('EGX30', 28500).map((c) => ({ time: c.time, value: c.close }));
}
