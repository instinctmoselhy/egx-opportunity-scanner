'use client';
import type { ModelRow } from '@/lib/types';
import { useLang } from './LanguageProvider';
import { fmtPct } from '@/lib/api';
import { useState } from 'react';

export default function ModelTable({ models }: { models: ModelRow[] }) {
  const { t } = useLang();
  const [active, setActive] = useState<string>(() => {
    try { return localStorage.getItem('egx-active-model') || 'Ensemble'; } catch { return 'Ensemble'; }
  });
  const [saved, setSaved] = useState('');
  const sorted = [...models].sort((a, b) => b.sharpe - a.sharpe);
  function choose(name: string) {
    setActive(name);
    try { localStorage.setItem('egx-active-model', name); } catch {}
    setSaved(`${t('activeModel')}: ${name} ✓`);
  }
  const folds = sorted[0]?.walkForward ?? [];
  return (
    <div>
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full min-w-[700px] text-sm">
          <thead><tr className="bg-panel2 text-gray-300 text-xs">
            <th className="text-start px-3 py-2.5">#</th><th className="text-start px-3 py-2.5">{t('model')}</th>
            <th className="px-3 py-2.5">{t('sharpe')}</th><th className="px-3 py-2.5">{t('hitRate')}</th>
            <th className="px-3 py-2.5">{t('maxDD')}</th><th className="px-3 py-2.5">{t('avgReturn')}</th><th className="px-3 py-2.5">{t('trades')}</th><th className="px-3 py-2.5" />
          </tr></thead>
          <tbody>
            {sorted.map((m, i) => (
              <tr key={m.name} className={`border-t border-border ${active === m.name ? 'bg-amber/10' : 'hover:bg-panel2/60'}`}>
                <td className="px-3 py-2.5 font-mono">{i + 1}</td>
                <td className="px-3 py-2.5 font-bold">{m.name}{active === m.name && <span className="ms-2 text-[11px] bg-amber text-black px-2 py-0.5 rounded">{t('activeModel')}</span>}</td>
                <td className="px-3 py-2.5 text-center font-mono font-bold text-green-300">{m.sharpe.toFixed(2)}</td>
                <td className="px-3 py-2.5 text-center font-mono">{(m.hitRate * 100).toFixed(0)}%</td>
                <td className="px-3 py-2.5 text-center font-mono text-red-300">{fmtPct(m.maxDD * 100)}</td>
                <td className="px-3 py-2.5 text-center font-mono">{fmtPct(m.avgReturn * 100)}</td>
                <td className="px-3 py-2.5 text-center font-mono">{m.trades}</td>
                <td className="px-3 py-2.5 text-center">
                  {active !== m.name && <button onClick={() => choose(m.name)} className="text-xs bg-panel2 hover:bg-amber hover:text-black border border-border rounded px-3 py-1 font-bold">{t('setActive')}</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {saved && <p className="mt-2 text-xs text-green-300">{saved}</p>}
      {folds.length > 0 && (
        <div className="mt-4 rounded-lg border border-border bg-panel p-4">
          <h3 className="font-bold mb-2 text-sm">{t('walkForward')} — Sharpe by fold</h3>
          <div className="flex items-end gap-2 h-24" dir="ltr">
            {folds.map((v, i) => (
              <div key={i} className="flex-1 flex flex-col items-center gap-1">
                <span className="text-[11px] font-mono">{v.toFixed(2)}</span>
                <div className={`w-full rounded-t ${v >= 0 ? 'bg-up' : 'bg-down'}`} style={{ height: `${Math.max(8, Math.abs(v) * 14)}px` }} />
                <span className="text-[11px] text-gray-400">F{i + 1}</span>
              </div>
            ))}
          </div>
          <p className="text-[11px] text-gray-400 mt-2">{sorted[0].name} — {t('feesNote')}</p>
        </div>
      )}
      <p className="mt-3 text-[11px] text-gray-500">{t('modelsNote')}</p>
    </div>
  );
}
