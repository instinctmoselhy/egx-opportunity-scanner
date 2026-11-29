'use client';
import { useEffect, useRef } from 'react';
import { createChart, type IChartApi, type ISeriesApi } from 'lightweight-charts';

export interface Candle { time: string; open: number; high: number; low: number; close: number; volume?: number }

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

export default function StockChart({
  candles, height = 380, showIndicators = true, forecast,
}: {
  candles: Candle[];
  height?: number;
  showIndicators?: boolean;
  forecast?: { upper: number; lower: number } | null;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);

  useEffect(() => {
    if (!ref.current || candles.length === 0) return;
    const chart = createChart(ref.current, {
      layout: { background: { color: '#0b1220' }, textColor: '#94a3b8', fontSize: 11 },
      grid: { vertLines: { color: '#16213a' }, horzLines: { color: '#16213a' } },
      width: ref.current.clientWidth,
      height,
      timeScale: { borderColor: '#1e2d4a' },
      rightPriceScale: { borderColor: '#1e2d4a' },
    });
    chartRef.current = chart;
    const candleSeries = chart.addCandlestickSeries({
      upColor: '#16a34a', downColor: '#dc2626', wickUpColor: '#16a34a', wickDownColor: '#dc2626', borderVisible: false,
    });
    candleSeries.setData(candles as never);
    const closes = candles.map((c) => c.close);
    if (showIndicators) {
      const ema20 = chart.addLineSeries({ color: '#f59e0b', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
      const ema50 = chart.addLineSeries({ color: '#38bdf8', lineWidth: 1, priceLineVisible: false, lastValueVisible: false });
      const e20 = ema(closes, 20); const e50 = ema(closes, 50);
      ema20.setData(candles.map((c, i) => ({ time: c.time, value: e20[i] ?? c.close })).filter((_, i) => e20[i] !== null) as never);
      ema50.setData(candles.map((c, i) => ({ time: c.time, value: e50[i] ?? c.close })).filter((_, i) => e50[i] !== null) as never);
    }
    if (forecast) {
      const last = candles[candles.length - 1];
      const band = chart.addAreaSeries({ topColor: 'rgba(245,158,11,0.25)', bottomColor: 'rgba(245,158,11,0.02)', lineColor: '#f59e0b', lineWidth: 1 });
      // Forecast band drawn as a flat area between last close and target range end (visual aid only)
      band.setData([
        { time: last.time, value: forecast.lower },
        { time: last.time, value: forecast.upper },
      ] as never);
      candleSeries.createPriceLine({ price: forecast.upper, color: '#16a34a', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: 'Target' });
      candleSeries.createPriceLine({ price: forecast.lower, color: '#dc2626', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: 'Stop' });
    }
    chart.timeScale().fitContent();
    const ro = new ResizeObserver(() => { if (ref.current) chart.applyOptions({ width: ref.current.clientWidth }); });
    ro.observe(ref.current);
    return () => { ro.disconnect(); chart.remove(); chartRef.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [candles, height]);

  if (candles.length === 0) return <div className="rounded-lg border border-border bg-panel p-6 text-center text-gray-400 text-sm">No chart data</div>;
  return (
    <div>
      <div ref={ref} className="w-full rounded-lg overflow-hidden border border-border" />
      {showIndicators && (
        <div className="flex flex-wrap gap-4 mt-2 text-[11px] text-gray-400">
          <span><i className="inline-block w-3 h-0.5 bg-amber align-middle ml-1" /> EMA20</span>
          <span><i className="inline-block w-3 h-0.5 bg-sky-400 align-middle ml-1" /> EMA50</span>
          <span className="text-up">▲ Target (green line)</span>
          <span className="text-down">▼ Stop (red line)</span>
        </div>
      )}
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
