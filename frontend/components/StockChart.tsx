'use client';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  createChart,
  CrosshairMode,
  LineStyle,
  type IChartApi,
  type ISeriesApi,
  type LogicalRange,
  type MouseEventParams,
} from 'lightweight-charts';
import { useLang } from './LanguageProvider';

export interface Candle { time: string; open: number; high: number; low: number; close: number; volume?: number }

type Timeframe = 'D' | 'W' | 'M';
interface Toggles { ema: boolean; sma: boolean; bollinger: boolean; volume: boolean; rsi: boolean; macd: boolean }
const DEFAULT_TOGGLES: Toggles = { ema: true, sma: false, bollinger: true, volume: true, rsi: true, macd: true };

const BG = '#0b1220';
const GRID = '#16213a';
const BORDER = '#1e2d4a';
const TEXT = '#94a3b8';
const UP = '#16a34a';
const DOWN = '#dc2626';

function sma(values: number[], period: number): (number | null)[] {
  const out: (number | null)[] = new Array(values.length).fill(null);
  if (values.length < period) return out;
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    sum += values[i];
    if (i >= period) sum -= values[i - period];
    if (i >= period - 1) out[i] = sum / period;
  }
  return out;
}

function ema(values: number[], period: number): (number | null)[] {
  const k = 2 / (period + 1);
  const out: (number | null)[] = [];
  let prev: number | null = null;
  values.forEach((v, i) => {
    if (i < period - 1) { out.push(null); return; }
    if (prev === null) {
      const slice = values.slice(0, period);
      prev = slice.reduce((a, b) => a + b, 0) / period;
    } else prev = v * k + prev * (1 - k);
    out.push(prev);
  });
  return out;
}

function bollinger(values: number[], period = 20, mult = 2): {
  upper: (number | null)[]; middle: (number | null)[]; lower: (number | null)[];
} {
  const middle = sma(values, period);
  const upper: (number | null)[] = new Array(values.length).fill(null);
  const lower: (number | null)[] = new Array(values.length).fill(null);
  for (let i = period - 1; i < values.length; i++) {
    const m = middle[i];
    if (m === null) continue;
    const slice = values.slice(i - period + 1, i + 1);
    const variance = slice.reduce((a, v) => a + (v - m) * (v - m), 0) / period;
    const sd = Math.sqrt(variance);
    upper[i] = m + mult * sd;
    lower[i] = m - mult * sd;
  }
  return { upper, middle, lower };
}

function rsiSeries(values: number[], period = 14): (number | null)[] {
  const out: (number | null)[] = new Array(values.length).fill(null);
  if (values.length <= period) return out;
  let gain = 0;
  let loss = 0;
  for (let i = 1; i <= period; i++) {
    const d = values[i] - values[i - 1];
    if (d >= 0) gain += d; else loss -= d;
  }
  let avgGain = gain / period;
  let avgLoss = loss / period;
  out[period] = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
  for (let i = period + 1; i < values.length; i++) {
    const d = values[i] - values[i - 1];
    avgGain = (avgGain * (period - 1) + Math.max(d, 0)) / period;
    avgLoss = (avgLoss * (period - 1) + Math.max(-d, 0)) / period;
    out[i] = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss);
  }
  return out;
}

function macdSeries(values: number[]): {
  macd: (number | null)[]; signal: (number | null)[]; hist: (number | null)[];
} {
  const e12 = ema(values, 12);
  const e26 = ema(values, 26);
  const macd: (number | null)[] = values.map((_, i) =>
    e12[i] !== null && e26[i] !== null ? (e12[i] as number) - (e26[i] as number) : null,
  );
  const compact: { idx: number; v: number }[] = [];
  macd.forEach((v, i) => { if (v !== null) compact.push({ idx: i, v }); });
  const sigCompact = ema(compact.map((c) => c.v), 9);
  const signal: (number | null)[] = new Array(values.length).fill(null);
  compact.forEach((c, j) => { signal[c.idx] = sigCompact[j]; });
  const hist: (number | null)[] = macd.map((v, i) =>
    v !== null && signal[i] !== null ? v - (signal[i] as number) : null,
  );
  return { macd, signal, hist };
}

/** ISO-week Monday (YYYY-MM-DD) for a daily date string. */
function mondayOf(dateStr: string): string {
  const d = new Date(`${dateStr}T00:00:00Z`);
  const day = (d.getUTCDay() + 6) % 7; // Monday = 0
  d.setUTCDate(d.getUTCDate() - day);
  return d.toISOString().slice(0, 10);
}

/** Aggregate daily candles into weekly (ISO week) or monthly bars. */
function aggregate(src: Candle[], tf: Timeframe): Candle[] {
  if (tf === 'D') return src;
  const buckets = new Map<string, Candle>();
  for (const c of src) {
    const key = tf === 'W' ? mondayOf(c.time) : `${c.time.slice(0, 7)}-01`;
    const b = buckets.get(key);
    if (!b) {
      buckets.set(key, { ...c, time: key });
    } else {
      b.high = Math.max(b.high, c.high);
      b.low = Math.min(b.low, c.low);
      b.close = c.close;
      b.volume = (b.volume ?? 0) + (c.volume ?? 0);
    }
  }
  return [...buckets.values()];
}

function lineData(times: string[], vals: (number | null)[]): { time: string; value: number }[] {
  const out: { time: string; value: number }[] = [];
  times.forEach((t, i) => { const v = vals[i]; if (v !== null) out.push({ time: t, value: v }); });
  return out;
}

function lastVal(vals: (number | null)[]): number | null {
  for (let i = vals.length - 1; i >= 0; i--) if (vals[i] !== null) return vals[i];
  return null;
}

const BASE_OPTS = {
  layout: { background: { color: BG }, textColor: TEXT, fontSize: 11 },
  grid: { vertLines: { color: GRID }, horzLines: { color: GRID } },
  crosshair: { mode: CrosshairMode.Normal },
  rightPriceScale: { borderColor: BORDER },
  timeScale: { borderColor: BORDER },
} as const;

export default function StockChart({
  candles, height = 380, showIndicators = true, forecast,
}: {
  candles: Candle[];
  height?: number;
  showIndicators?: boolean;
  forecast?: { upper: number; lower: number } | null;
}) {
  const { t } = useLang();
  const [timeframe, setTimeframe] = useState<Timeframe>('D');
  const [toggles, setToggles] = useState<Toggles>(DEFAULT_TOGGLES);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const wrapperRef = useRef<HTMLDivElement>(null);
  const mainRef = useRef<HTMLDivElement>(null);
  const rsiRef = useRef<HTMLDivElement>(null);
  const macdRef = useRef<HTMLDivElement>(null);

  const agg = useMemo(() => aggregate(candles, timeframe), [candles, timeframe]);
  const times = useMemo(() => agg.map((c) => c.time), [agg]);
  const closes = useMemo(() => agg.map((c) => c.close), [agg]);
  const ind = useMemo(() => {
    const e20 = ema(closes, 20);
    const e50 = ema(closes, 50);
    const s20 = sma(closes, 20);
    const s50 = sma(closes, 50);
    const bb = bollinger(closes, 20, 2);
    const rsiArr = rsiSeries(closes, 14);
    const macd = macdSeries(closes);
    return { e20, e50, s20, s50, bb, rsiArr, macd };
  }, [closes]);

  const lastRsi = lastVal(ind.rsiArr);
  const lastMacd = lastVal(ind.macd.macd);
  const lastSignal = lastVal(ind.macd.signal);
  const lastHist = lastVal(ind.macd.hist);
  const lastBbU = lastVal(ind.bb.upper);
  const lastBbL = lastVal(ind.bb.lower);

  const hasBottomPane = showIndicators && (toggles.rsi || toggles.macd);

  useEffect(() => {
    const onFs = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onFs);
    return () => document.removeEventListener('fullscreenchange', onFs);
  }, []);

  useEffect(() => {
    if (!mainRef.current || agg.length === 0) return;
    const width = mainRef.current.clientWidth || 600;
    const charts: IChartApi[] = [];

    // ---- Main chart ----
    const main = createChart(mainRef.current, {
      ...BASE_OPTS,
      width,
      height,
      timeScale: { borderColor: BORDER, visible: !hasBottomPane },
    });
    charts.push(main);
    main.priceScale('').applyOptions({ scaleMargins: { top: 0.05, bottom: showIndicators && toggles.volume ? 0.25 : 0.1 } });
    const candleSeries = main.addCandlestickSeries({
      upColor: UP, downColor: DOWN, wickUpColor: UP, wickDownColor: DOWN, borderVisible: false,
    });
    candleSeries.setData(agg as never);

    if (showIndicators) {
      if (toggles.ema) {
        const e20 = main.addLineSeries({ color: '#f59e0b', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
        e20.setData(lineData(times, ind.e20) as never);
        const e50 = main.addLineSeries({ color: '#38bdf8', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
        e50.setData(lineData(times, ind.e50) as never);
      }
      if (toggles.sma) {
        const s20 = main.addLineSeries({ color: '#ec4899', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
        s20.setData(lineData(times, ind.s20) as never);
        const s50 = main.addLineSeries({ color: '#84cc16', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
        s50.setData(lineData(times, ind.s50) as never);
      }
      if (toggles.bollinger) {
        const mid = main.addLineSeries({ color: '#a78bfa', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
        mid.setData(lineData(times, ind.bb.middle) as never);
        const up = main.addLineSeries({ color: '#a78bfa', lineWidth: 1, lineStyle: LineStyle.Dashed, priceLineVisible: false, lastValueVisible: false });
        up.setData(lineData(times, ind.bb.upper) as never);
        const lo = main.addLineSeries({ color: '#a78bfa', lineWidth: 1, lineStyle: LineStyle.Dashed, priceLineVisible: false, lastValueVisible: false });
        lo.setData(lineData(times, ind.bb.lower) as never);
      }
      if (toggles.volume && agg.some((c) => c.volume !== undefined && c.volume !== null)) {
        const vol = main.addHistogramSeries({
          priceFormat: { type: 'volume' },
          priceScaleId: 'volume',
          priceLineVisible: false,
          lastValueVisible: false,
        });
        vol.setData(agg.map((c) => ({
          time: c.time,
          value: c.volume ?? 0,
          color: c.close >= c.open ? 'rgba(22,163,74,0.45)' : 'rgba(220,38,38,0.45)',
        })) as never);
        main.priceScale('volume').applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
      }
    }

    if (forecast) {
      const last = agg[agg.length - 1];
      const band = main.addAreaSeries({ topColor: 'rgba(245,158,11,0.25)', bottomColor: 'rgba(245,158,11,0.02)', lineColor: '#f59e0b', lineWidth: 1 });
      // Forecast band drawn as a flat area between last close and target range end (visual aid only)
      band.setData([
        { time: last.time, value: forecast.lower },
        { time: last.time, value: forecast.upper },
      ] as never);
      candleSeries.createPriceLine({ price: forecast.upper, color: UP, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: 'Target' });
      candleSeries.createPriceLine({ price: forecast.lower, color: DOWN, lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: 'Stop' });
    }

    // ---- RSI pane ----
    let rsiChart: IChartApi | null = null;
    let rsiSeriesApi: ISeriesApi<'Line'> | null = null;
    if (showIndicators && toggles.rsi && rsiRef.current) {
      rsiChart = createChart(rsiRef.current, {
        ...BASE_OPTS,
        width,
        height: 110,
        timeScale: { borderColor: BORDER, visible: !toggles.macd },
      });
      charts.push(rsiChart);
      rsiSeriesApi = rsiChart.addLineSeries({
        color: '#c084fc', lineWidth: 1, priceLineVisible: false,
        autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }),
      });
      rsiSeriesApi.setData(lineData(times, ind.rsiArr) as never);
      rsiSeriesApi.createPriceLine({ price: 70, color: '#64748b', lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: '70' });
      rsiSeriesApi.createPriceLine({ price: 30, color: '#64748b', lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title: '30' });
    }

    // ---- MACD pane ----
    let macdChart: IChartApi | null = null;
    let macdSeriesApi: ISeriesApi<'Line'> | null = null;
    if (showIndicators && toggles.macd && macdRef.current) {
      macdChart = createChart(macdRef.current, {
        ...BASE_OPTS,
        width,
        height: 130,
        timeScale: { borderColor: BORDER, visible: true },
      });
      charts.push(macdChart);
      const hist = macdChart.addHistogramSeries({ priceLineVisible: false, lastValueVisible: false });
      hist.setData(times.map((time, i) => {
        const v = ind.macd.hist[i];
        return v === null ? null : { time, value: v, color: v >= 0 ? 'rgba(22,163,74,0.55)' : 'rgba(220,38,38,0.55)' };
      }).filter((d): d is { time: string; value: number; color: string } => d !== null) as never);
      macdSeriesApi = macdChart.addLineSeries({ color: '#38bdf8', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
      macdSeriesApi.setData(lineData(times, ind.macd.macd) as never);
      const sig = macdChart.addLineSeries({ color: '#f59e0b', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
      sig.setData(lineData(times, ind.macd.signal) as never);
      macdSeriesApi.createPriceLine({ price: 0, color: '#64748b', lineWidth: 1, lineStyle: LineStyle.Dashed, axisLabelVisible: false, title: '' });
    }

    // ---- Sync: visible range + crosshair (guarded against feedback loops) ----
    const byTime = new Map(agg.map((c) => [c.time, c]));
    const rsiByTime = new Map(times.map((time, i) => [time, ind.rsiArr[i]]));
    const macdByTime = new Map(times.map((time, i) => [time, ind.macd.macd[i]]));
    let syncing = false;
    charts.forEach((c) => {
      c.timeScale().subscribeVisibleLogicalRangeChange((range: LogicalRange | null) => {
        if (!range || syncing) return;
        syncing = true;
        try {
          charts.forEach((o) => { if (o !== c) o.timeScale().setVisibleLogicalRange(range); });
        } finally { syncing = false; }
      });
    });
    charts.forEach((c) => {
      c.subscribeCrosshairMove((param: MouseEventParams) => {
        if (syncing) return;
        if (!param.time || !param.point) {
          syncing = true;
          try { charts.forEach((o) => { if (o !== c) o.clearCrosshairPosition(); }); } finally { syncing = false; }
          return;
        }
        const time = param.time as string;
        const candle = byTime.get(time);
        if (!candle) return;
        syncing = true;
        try {
          if (c !== main) main.setCrosshairPosition(candle.close, time, candleSeries);
          if (rsiChart && rsiSeriesApi && c !== rsiChart) {
            const v = rsiByTime.get(time);
            if (v !== null && v !== undefined) rsiChart.setCrosshairPosition(v, time, rsiSeriesApi);
          }
          if (macdChart && macdSeriesApi && c !== macdChart) {
            const v = macdByTime.get(time);
            if (v !== null && v !== undefined) macdChart.setCrosshairPosition(v, time, macdSeriesApi);
          }
        } finally { syncing = false; }
      });
    });

    main.timeScale().fitContent();
    const range = main.timeScale().getVisibleLogicalRange();
    if (range) {
      if (rsiChart) rsiChart.timeScale().setVisibleLogicalRange(range);
      if (macdChart) macdChart.timeScale().setVisibleLogicalRange(range);
    }

    const ro = new ResizeObserver(() => {
      if (!wrapperRef.current) return;
      const w = wrapperRef.current.clientWidth - 16;
      if (w > 0) charts.forEach((c) => c.applyOptions({ width: w }));
    });
    if (wrapperRef.current) ro.observe(wrapperRef.current);
    return () => {
      ro.disconnect();
      charts.forEach((c) => c.remove());
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agg, ind, toggles, showIndicators, height, forecast, hasBottomPane]);

  if (candles.length === 0) return <div className="rounded-lg border border-border bg-panel p-6 text-center text-gray-400 text-sm">No chart data</div>;

  const toggleBtn = (key: keyof Toggles, label: string, color: string) => (
    <button
      key={key}
      type="button"
      aria-pressed={toggles[key]}
      onClick={() => setToggles((prev) => ({ ...prev, [key]: !prev[key] }))}
      className={`px-2 py-1 rounded text-[11px] font-bold border ${toggles[key] ? 'bg-panel2 text-gray-100 border-border' : 'bg-transparent text-gray-500 border-border/60'}`}
    >
      <i className="inline-block w-2 h-2 rounded-full align-middle ml-1" style={{ background: toggles[key] ? color : '#475569' }} />
      {label}
    </button>
  );

  const tfBtn = (tf: Timeframe, label: string) => (
    <button
      key={tf}
      type="button"
      aria-pressed={timeframe === tf}
      onClick={() => setTimeframe(tf)}
      className={`px-2.5 py-1 rounded text-[11px] font-bold ${timeframe === tf ? 'bg-amber text-black' : 'bg-panel2 text-gray-300'}`}
    >
      {label}
    </button>
  );

  const toggleFullscreen = () => {
    if (document.fullscreenElement) {
      void document.exitFullscreen();
    } else {
      void wrapperRef.current?.requestFullscreen();
    }
  };

  if (!showIndicators) {
    return (
      <div ref={wrapperRef} className="rounded-lg border border-border bg-panel overflow-hidden">
        <div ref={mainRef} className="w-full" />
      </div>
    );
  }

  return (
    <div ref={wrapperRef} className={`rounded-lg border border-border bg-panel p-2 sm:p-3 ${isFullscreen ? 'overflow-y-auto bg-[#0b1220]' : ''}`}>
      <div className="flex flex-wrap items-center gap-1.5 mb-2">
        <div className="flex rounded border border-border overflow-hidden" role="group" aria-label={t('timeframe')}>
          {tfBtn('D', t('daily'))}
          {tfBtn('W', t('weekly'))}
          {tfBtn('M', t('monthly'))}
        </div>
        <span className="text-gray-600 mx-1">|</span>
        <span className="text-[11px] text-gray-400 font-bold">{t('indicators')}:</span>
        {toggleBtn('ema', 'EMA 20/50', '#f59e0b')}
        {toggleBtn('sma', 'SMA 20/50', '#ec4899')}
        {toggleBtn('bollinger', t('bollinger'), '#a78bfa')}
        {toggleBtn('volume', t('volume'), '#16a34a')}
        {toggleBtn('rsi', t('rsi'), '#c084fc')}
        {toggleBtn('macd', t('macd'), '#38bdf8')}
        <button
          type="button"
          onClick={toggleFullscreen}
          className="mr-auto px-2 py-1 rounded text-[11px] font-bold border border-border bg-panel2 text-gray-300"
        >
          {isFullscreen ? t('exitFullscreen') : t('fullscreen')}
        </button>
      </div>

      <div ref={mainRef} className="w-full rounded overflow-hidden" />
      {toggles.rsi && (
        <div className="mt-1">
          <div className="flex gap-3 text-[11px] text-gray-400 py-1">
            <span><b className="text-purple-300">RSI 14</b>{lastRsi !== null ? `: ${lastRsi.toFixed(1)}` : ''}</span>
            {lastBbU !== null && toggles.bollinger && <span>BB {lastBbL !== null ? `${lastBbL.toFixed(2)} – ${lastBbU.toFixed(2)}` : ''}</span>}
          </div>
          <div ref={rsiRef} className="w-full rounded overflow-hidden" />
        </div>
      )}
      {toggles.macd && (
        <div className="mt-1">
          <div className="flex gap-3 text-[11px] text-gray-400 py-1">
            <span><b className="text-sky-300">MACD 12,26,9</b>{lastMacd !== null ? `: ${lastMacd.toFixed(2)}` : ''}</span>
            {lastSignal !== null && <span>Signal: {lastSignal.toFixed(2)}</span>}
            {lastHist !== null && <span>Hist: {lastHist.toFixed(2)}</span>}
          </div>
          <div ref={macdRef} className="w-full rounded overflow-hidden" />
        </div>
      )}

      <div className="flex flex-wrap gap-4 mt-2 text-[11px] text-gray-400">
        <span><i className="inline-block w-3 h-0.5 bg-amber align-middle ml-1" /> EMA20</span>
        <span><i className="inline-block w-3 h-0.5 bg-sky-400 align-middle ml-1" /> EMA50</span>
        {toggles.bollinger && <span><i className="inline-block w-3 h-0.5 bg-purple-400 align-middle ml-1" /> Bollinger 20,2</span>}
        {forecast && (
          <>
            <span className="text-up">▲ Target (green line)</span>
            <span className="text-down">▼ Stop (red line)</span>
          </>
        )}
      </div>
    </div>
  );
}

export function rsi(values: number[], period = 14): number {
  if (values.length < period + 1) return 50;
  let gains = 0, losses = 0;
  for (let i = values.length - period; i < values.length; i++) {
    const d = values[i] - values[i - 1];
    if (d >= 0) gains += d; else losses -= d;
  }
  const rs = losses === 0 ? 100 : gains / losses;
  return +(100 - 100 / (1 + rs)).toFixed(1);
}
export type { ISeriesApi };
