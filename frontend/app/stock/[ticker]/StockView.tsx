'use client';
import { useEffect, useState } from 'react';
import StockChart, { rsi } from '@/components/StockChart';
import TradingViewChart from '@/components/TradingViewChart';
import { useLang } from '@/components/LanguageProvider';
import { loadStock, fmt, fmtPct } from '@/lib/api';
import type { StockData } from '@/lib/types';

export default function StockView({ ticker }: { ticker: string }) {
  const { t, lang } = useLang();
  const [data, setData] = useState<StockData | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [chartMode, setChartMode] = useState<'tradingview' | 'lightweight'>('lightweight');

  useEffect(() => {
    let alive = true;
    setLoaded(false);
    loadStock(ticker).then((d) => { if (alive) { setData(d); setLoaded(true); } });
    return () => { alive = false; };
  }, [ticker]);

  const candles = data?.candles ?? [];
  const info = data?.info ?? null;
  const opp = data?.opportunity ?? null;
  const closes = candles.map((c) => c.close);
  const last = candles[candles.length - 1];
  const rsiVal = closes.length > 15 ? rsi(closes) : null;
  const recent = candles.slice(-10).reverse();

  return (
    <div>
      <div className="flex flex-wrap items-baseline gap-3 mb-1">
        <h1 className="text-2xl font-bold">{ticker}</h1>
        <span className="text-gray-300">{info ? (lang === 'ar' ? info.nameAr : info.nameEn) : ''}</span>
        {info?.dataDate && <span className="text-[11px] bg-panel2 text-gray-300 px-2 py-1 rounded font-bold">{t('dataAsOf')} {info.dataDate}</span>}
      </div>
      {!loaded && <p className="text-gray-400 text-sm mt-3">{t('loading')}</p>}
      {loaded && !candles.length && (
        <p className="text-gray-400 text-sm rounded-lg border border-dashed border-border p-6 text-center mt-3">{t('noStockData')}</p>
      )}
      {candles.length > 0 && (
        <>
          <div className="flex flex-wrap gap-4 text-sm mb-4">
            <span>{t('lastPrice')}: <b className="font-mono">{last ? fmt(last.close) : '—'}</b></span>
            <span>{t('change')}: <b className={`font-mono ${info && info.changePct >= 0 ? 'text-up' : 'text-down'}`}>{info ? fmtPct(info.changePct) : '—'}</b></span>
            <span>{t('rsi')}: <b className="font-mono">{rsiVal === null ? '—' : rsiVal}</b> {rsiVal !== null && rsiVal > 70 ? '(overbought)' : rsiVal !== null && rsiVal < 30 ? '(oversold)' : ''}</span>
            <span>{t('volume')}: <b className="font-mono">{info ? info.volume.toLocaleString() : '—'}</b></span>
          </div>
          <div className="flex flex-wrap items-center gap-2 mb-3">
            <div className="flex rounded-lg border border-border overflow-hidden text-sm" role="tablist" aria-label="chart source">
              <button type="button" onClick={() => setChartMode('lightweight')} aria-pressed={chartMode === 'lightweight'} className={`px-3 py-1.5 font-bold ${chartMode === 'lightweight' ? 'bg-amber text-black' : 'bg-panel text-gray-300'}`}>{t('chartLightweight')}</button>
              <button type="button" onClick={() => setChartMode('tradingview')} aria-pressed={chartMode === 'tradingview'} className={`px-3 py-1.5 font-bold ${chartMode === 'tradingview' ? 'bg-amber text-black' : 'bg-panel text-gray-300'}`}>{t('chartTradingView')}</button>
            </div>
            <span className="text-[11px] text-gray-400">{t('dataStaleNote')}</span>
          </div>
          {chartMode === 'tradingview' ? (
            <TradingViewChart ticker={ticker} lang={lang} height={420} />
          ) : (
            <StockChart candles={candles} height={420} forecast={opp ? { upper: opp.target, lower: opp.stop } : null} />
          )}
          {opp && (
            <div className="grid sm:grid-cols-4 gap-3 mt-4">
              <div className="rounded-lg border border-border bg-panel p-3 text-sm">{t('confidence')}: <b>{opp.confidence}%</b> ({opp.model})</div>
              <div className="rounded-lg border border-border bg-panel p-3 text-sm">{t('entry')}: <b className="font-mono">{fmt(opp.entry)}</b></div>
              <div className="rounded-lg border border-border bg-panel p-3 text-sm">{t('target')}: <b className="font-mono text-up">{fmt(opp.target)}</b></div>
              <div className="rounded-lg border border-border bg-panel p-3 text-sm">{t('stop')}: <b className="font-mono text-down">{fmt(opp.stop)}</b> · R/R {opp.rr.toFixed(2)}</div>
            </div>
          )}
          {opp && <p className="text-sm text-gray-300 mt-3 rounded-lg border border-border bg-panel p-3">{lang === 'ar' ? opp.reasonAr : opp.reasonEn} — {t('backtest')}: {t('sharpe')} {opp.sharpe.toFixed(2)} · {t('hitRate')} {(opp.hitRate * 100).toFixed(0)}% · {t('maxDD')} {fmtPct(opp.maxDD * 100)}</p>}
          <div className="mt-4 rounded-lg border border-border bg-panel p-4">
            <h2 className="font-bold mb-2">{t('forecast')} (3–5 {lang === 'ar' ? 'أيام' : 'days'})</h2>
            <p className="text-sm text-gray-300">{opp ? `${t('target')}: ${fmt(opp.target)} · ${t('stop')}: ${fmt(opp.stop)}` : t('noActiveSignal')}</p>
          </div>
          <div className="mt-4 rounded-lg border border-border bg-panel p-4">
            <h2 className="font-bold mb-2">{t('recentSessions')}</h2>
            <div className="overflow-x-auto"><table className="w-full min-w-[400px] text-sm">
              <thead><tr className="text-gray-400 text-xs"><th className="text-start py-1">{t('date')}</th><th className="py-1">{t('open')}</th><th className="py-1">{t('high')}</th><th className="py-1">{t('low')}</th><th className="py-1">{t('close')}</th><th className="py-1">{t('volume')}</th></tr></thead>
              <tbody>{recent.map((c) => (<tr key={c.time} className="border-t border-border"><td className="py-2 font-mono">{c.time}</td><td className="py-2 text-center font-mono">{fmt(c.open)}</td><td className="py-2 text-center font-mono">{fmt(c.high)}</td><td className="py-2 text-center font-mono">{fmt(c.low)}</td><td className="py-2 text-center font-mono">{fmt(c.close)}</td><td className="py-2 text-center font-mono">{c.volume.toLocaleString()}</td></tr>))}</tbody>
            </table></div>
          </div>
        </>
      )}
    </div>
  );
}
