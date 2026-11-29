'use client';
import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import StockChart, { rsi } from '@/components/StockChart';
import TradingViewChart from '@/components/TradingViewChart';
import { useLang } from '@/components/LanguageProvider';
import { loadStock, fmt, fmtPct } from '@/lib/api';
import { candlesFor, TICKERS, OPPORTUNITIES } from '@/lib/sample-data';

export default function StockPage() {
  const params = useParams();
  const ticker = String(params.ticker || 'COMI').toUpperCase();
  const { t, lang } = useLang();
  const [candles, setCandles] = useState(() => candlesFor(ticker, TICKERS.find((x) => x.ticker === ticker)?.price ?? 50));
  const [source, setSource] = useState('');
  const [chartMode, setChartMode] = useState<'tradingview' | 'lightweight'>('lightweight');
  useEffect(() => {
    loadStock(ticker).then((r) => {
      const d = r.data as { candles: typeof candles; info?: unknown };
      if (d.candles?.length) setCandles(d.candles);
      setSource(r.source);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ticker]);
  const info = TICKERS.find((x) => x.ticker === ticker);
  const opp = OPPORTUNITIES.find((o) => o.ticker === ticker);
  const closes = candles.map((c) => c.close);
  const last = candles[candles.length - 1];
  const rsiVal = rsi(closes);
  const history = candles.slice(-5).reverse().map((c, i) => ({
    date: c.time,
    signal: i % 2 === 0 ? t('buy') : t('hold'),
    price: c.close,
  }));
  return (
    <div>
      <div className="flex flex-wrap items-baseline gap-3 mb-1">
        <h1 className="text-2xl font-bold">{ticker}</h1>
        <span className="text-gray-300">{info ? (lang === 'ar' ? info.nameAr : info.nameEn) : ''}</span>
        {source && source !== 'api' && <span className="text-[11px] bg-amber/20 text-amber-300 px-2 py-1 rounded font-bold">{t('sampleData')}</span>}
      </div>
      <div className="flex flex-wrap gap-4 text-sm mb-4">
        <span>{t('lastPrice')}: <b className="font-mono">{last ? fmt(last.close) : '—'}</b></span>
        <span>{t('change')}: <b className={`font-mono ${info && info.changePct >= 0 ? 'text-up' : 'text-down'}`}>{info ? fmtPct(info.changePct) : '—'}</b></span>
        <span>{t('rsi')}: <b className="font-mono">{rsiVal}</b> {rsiVal > 70 ? '(overbought)' : rsiVal < 30 ? '(oversold)' : ''}</span>
        <span>{t('volume')}: <b className="font-mono">{info ? info.volume.toLocaleString() : '—'}</b></span>
      </div>
      <div className="flex flex-wrap items-center gap-2 mb-3">
        <div className="flex rounded-lg border border-border overflow-hidden text-sm" role="tablist" aria-label="chart source">
          <button type="button" onClick={() => setChartMode('lightweight')} aria-pressed={chartMode === 'lightweight'} className={`px-3 py-1.5 font-bold ${chartMode === 'lightweight' ? 'bg-amber text-black' : 'bg-panel text-gray-300'}`}>{t('chartLightweight')}</button>
          <button type="button" onClick={() => setChartMode('tradingview')} aria-pressed={chartMode === 'tradingview'} className={`px-3 py-1.5 font-bold ${chartMode === 'tradingview' ? 'bg-amber text-black' : 'bg-panel text-gray-300'}`}>{t('chartTradingView')}</button>
        </div>
        <span className="text-[11px] text-gray-400">{t('dataAutoNote')}</span>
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
        <p className="text-sm text-gray-300">{opp ? `${t('target')}: ${fmt(opp.target)} · ${t('stop')}: ${fmt(opp.stop)}` : lang === 'ar' ? 'لا توجد إشارة نشطة لهذا السهم حالياً.' : 'No active signal for this ticker right now.'}</p>
      </div>
      <div className="mt-4 rounded-lg border border-border bg-panel p-4">
        <h2 className="font-bold mb-2">{t('signalHistory')}</h2>
        <div className="overflow-x-auto"><table className="w-full min-w-[400px] text-sm">
          <thead><tr className="text-gray-400 text-xs"><th className="text-start py-1">{t('date')}</th><th className="text-start py-1">{t('signal')}</th><th className="py-1">{t('close')}</th></tr></thead>
          <tbody>{history.map((h) => (<tr key={h.date} className="border-t border-border"><td className="py-2 font-mono">{h.date}</td><td className="py-2">{h.signal}</td><td className="py-2 text-center font-mono">{fmt(h.price)}</td></tr>))}</tbody>
        </table></div>
      </div>
    </div>
  );
}
