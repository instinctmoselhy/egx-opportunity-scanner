'use client';
import { useEffect, useState } from 'react';
import { useLang } from '@/components/LanguageProvider';
import { OPPORTUNITIES, TICKERS } from '@/lib/sample-data';
import { fmt } from '@/lib/api';

export interface Alert { id: string; ticker: string; level: number; kind: 'entry' | 'target' | 'stop'; armed: boolean }
const KEY = 'egx-alerts';

export default function AlertsPage() {
  const { t } = useLang();
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [ticker, setTicker] = useState('TMGH');
  const [level, setLevel] = useState('60.5');
  const [kind, setKind] = useState<'entry' | 'target' | 'stop'>('entry');
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(KEY) || '[]') as Alert[];
      if (saved.length) { setAlerts(saved); return; }
    } catch {}
    // Seed from top opportunities so the page is useful on first visit
    setAlerts(OPPORTUNITIES.slice(0, 3).map((o, i) => ({ id: `seed-${i}`, ticker: o.ticker, level: o.entry, kind: 'entry' as const, armed: true })));
  }, []);
  useEffect(() => { if (alerts.length) { try { localStorage.setItem(KEY, JSON.stringify(alerts)); } catch {} } }, [alerts]);
  const priceOf = (tk: string) => TICKERS.find((x) => x.ticker === tk)?.price;
  const triggered = (a: Alert) => {
    const p = priceOf(a.ticker);
    if (p === undefined) return false;
    if (a.kind === 'entry' || a.kind === 'target') return p >= a.level;
    return p <= a.level;
  };
  function add() {
    const lv = parseFloat(level);
    if (!ticker || isNaN(lv)) return;
    setAlerts([...alerts, { id: `${Date.now()}`, ticker: ticker.toUpperCase(), level: lv, kind, armed: true }]);
  }
  return (
    <div>
      <h1 className="text-xl font-bold">{t('alerts')}</h1>
      <p className="text-sm text-gray-400 mt-1 mb-4">{t('alertsSub')}</p>
      <div className="flex flex-wrap gap-2 mb-4 items-end">
        <label className="text-xs text-gray-400">{t('ticker')}<input value={ticker} onChange={(e) => setTicker(e.target.value.toUpperCase())} className="block mt-1 bg-panel border border-border rounded px-3 py-2 text-sm text-white w-28" /></label>
        <label className="text-xs text-gray-400">{t('level')}<input type="number" step="0.01" value={level} onChange={(e) => setLevel(e.target.value)} className="block mt-1 bg-panel border border-border rounded px-3 py-2 text-sm text-white w-28" /></label>
        <label className="text-xs text-gray-400">{t('type')}<select value={kind} onChange={(e) => setKind(e.target.value as Alert['kind'])} className="block mt-1 bg-panel border border-border rounded px-3 py-2 text-sm text-white"><option value="entry">{t('entry')}</option><option value="target">{t('target')}</option><option value="stop">{t('stop')}</option></select></label>
        <button onClick={add} className="bg-amber text-black font-bold text-sm rounded px-4 py-2">{t('addAlert')}</button>
      </div>
      {alerts.length === 0 ? <p className="text-gray-400 text-sm">{t('noAlerts')}</p> : (
        <div className="space-y-2">
          {alerts.map((a) => {
            const hit = triggered(a);
            return (
              <div key={a.id} className={`rounded-lg border p-3 flex flex-wrap items-center gap-3 text-sm ${hit ? 'border-up bg-up/10' : 'border-border bg-panel'}`}>
                <b>{a.ticker}</b>
                <span className="text-gray-400">{a.kind === 'entry' ? t('entry') : a.kind === 'target' ? t('target') : t('stop')}</span>
                <span className="font-mono">{fmt(a.level)}</span>
                <span className="text-gray-400">{t('currentPrice')}: {priceOf(a.ticker) !== undefined ? fmt(priceOf(a.ticker)!) : '—'}</span>
                <span className={`ms-auto px-2 py-0.5 rounded text-xs font-bold ${hit ? 'bg-up text-white' : 'bg-panel2 text-gray-300'}`}>{hit ? `🔔 ${t('alertTriggered')}` : t('alertArmed')}</span>
                <button onClick={() => setAlerts(alerts.filter((x) => x.id !== a.id))} className="text-xs text-red-400 hover:underline">{t('remove')}</button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
