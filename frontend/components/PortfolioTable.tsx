'use client';
import { useEffect, useState } from 'react';
import { loadTickers } from '@/lib/api';
import type { TickerInfo } from '@/lib/types';
import { useLang } from './LanguageProvider';
import { fmt, fmtPct } from '@/lib/api';

export interface Holding { ticker: string; qty: number; avgCost: number }
const KEY = 'egx-portfolio';

export function loadHoldings(): Holding[] {
  try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch { return []; }
}

export default function PortfolioTable() {
  const { lang, t } = useLang();
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [ticker, setTicker] = useState('COMI');
  const [qty, setQty] = useState('100');
  const [avgCost, setAvgCost] = useState('85');
  const [tickers, setTickers] = useState<TickerInfo[]>([]);
  useEffect(() => { setHoldings(loadHoldings()); loadTickers().then(setTickers); }, []);
  function save(next: Holding[]) { setHoldings(next); try { localStorage.setItem(KEY, JSON.stringify(next)); } catch {} }
  function add() {
    const q = parseFloat(qty), c = parseFloat(avgCost);
    if (!ticker || isNaN(q) || isNaN(c) || q <= 0 || c <= 0) return;
    save([...holdings.filter((h) => h.ticker !== ticker.toUpperCase()), { ticker: ticker.toUpperCase(), qty: q, avgCost: c }]);
  }
  function suggestion(h: Holding, price: number, stop?: number): string {
    const pnlPct = (price - h.avgCost) / h.avgCost;
    if (stop && price <= stop * 1.02) return t('exit');
    if (pnlPct >= 0.15) return t('trim');
    if (pnlPct <= -0.08) return t('exit');
    return t('hold');
  }
  const priceOf = (tk: string) => tickers.find((x) => x.ticker === tk)?.price;
  const totalPnl = holdings.reduce((sum, h) => {
    const info = tickers.find((x) => x.ticker === h.ticker);
    return sum + (info ? (info.price - h.avgCost) * h.qty : 0);
  }, 0);
  return (
    <div>
      <div className="flex flex-wrap gap-2 mb-4 items-end">
        <label className="text-xs text-gray-400">{t('ticker')}<input value={ticker} onChange={(e) => setTicker(e.target.value.toUpperCase())} className="block mt-1 bg-panel border border-border rounded px-3 py-2 text-sm text-white w-28" /></label>
        <label className="text-xs text-gray-400">{t('qty')}<input type="number" value={qty} onChange={(e) => setQty(e.target.value)} className="block mt-1 bg-panel border border-border rounded px-3 py-2 text-sm text-white w-24" /></label>
        <label className="text-xs text-gray-400">{t('avgCost')}<input type="number" step="0.01" value={avgCost} onChange={(e) => setAvgCost(e.target.value)} className="block mt-1 bg-panel border border-border rounded px-3 py-2 text-sm text-white w-28" /></label>
        <button onClick={add} className="bg-amber text-black font-bold text-sm rounded px-4 py-2">{t('addHolding')}</button>
        <span className="ms-auto text-sm">P&amp;L: <b className={totalPnl >= 0 ? 'text-up' : 'text-down'}>{fmt(totalPnl)} EGP</b></span>
      </div>
      {holdings.length === 0 ? (
        <p className="text-gray-400 text-sm rounded-lg border border-dashed border-border p-6 text-center">{t('portfolioSub')}</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full min-w-[750px] text-sm">
            <thead><tr className="bg-panel2 text-gray-300 text-xs">
              <th className="text-start px-3 py-2.5">{t('ticker')}</th><th className="px-3 py-2.5">{t('qty')}</th>
              <th className="px-3 py-2.5">{t('avgCost')}</th><th className="px-3 py-2.5">{t('currentPrice')}</th>
              <th className="px-3 py-2.5">{t('pnl')}</th><th className="px-3 py-2.5">{t('distanceToStop')}</th>
              <th className="px-3 py-2.5">{t('suggestion')}</th><th />
            </tr></thead>
            <tbody>
              {holdings.map((h) => {
                const info = tickers.find((x) => x.ticker === h.ticker);
                const price = info?.price ?? h.avgCost;
                const pnl = (price - h.avgCost) * h.qty;
                const stop = undefined;
                const dist = stop ? ((price - stop) / price) * 100 : null;
                const sug = suggestion(h, price, stop);
                return (
                  <tr key={h.ticker} className="border-t border-border hover:bg-panel2/60">
                    <td className="px-3 py-2.5 font-bold">{h.ticker}<span className="block text-xs font-normal text-gray-400">{info ? (lang === 'ar' ? info.nameAr : info.nameEn) : ''}</span></td>
                    <td className="px-3 py-2.5 text-center font-mono">{h.qty}</td>
                    <td className="px-3 py-2.5 text-center font-mono">{fmt(h.avgCost)}</td>
                    <td className="px-3 py-2.5 text-center font-mono">{fmt(price)}</td>
                    <td className={`px-3 py-2.5 text-center font-mono font-bold ${pnl >= 0 ? 'text-up' : 'text-down'}`}>{fmt(pnl)} ({fmtPct(((price - h.avgCost) / h.avgCost) * 100)})</td>
                    <td className="px-3 py-2.5 text-center font-mono">{dist === null ? '—' : `${dist.toFixed(1)}% ${stop ? `(وقف ${fmt(stop)})` : ''}`}</td>
                    <td className="px-3 py-2.5 text-center"><span className={`px-2 py-0.5 rounded text-xs font-bold ${sug === t('hold') ? 'bg-up/20 text-green-300' : sug === t('trim') ? 'bg-amber/20 text-amber-300' : 'bg-down/20 text-red-300'}`}>{sug}</span></td>
                    <td className="px-3 py-2.5 text-center"><button onClick={() => save(holdings.filter((x) => x.ticker !== h.ticker))} className="text-xs text-red-400 hover:underline">{t('remove')}</button></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
