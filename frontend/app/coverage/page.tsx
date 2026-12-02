'use client';
import { useEffect, useState } from 'react';
import { useLang } from '@/components/LanguageProvider';
import { loadCoverage } from '@/lib/api';
import type { CoverageRow, CoverageStatus } from '@/lib/types';

export default function CoveragePage() {
  const { t, lang } = useLang();
  const [rows, setRows] = useState<CoverageRow[]>([]);
  const [loaded, setLoaded] = useState(false);
  useEffect(() => { loadCoverage().then((r) => { setRows(r); setLoaded(true); }); }, []);
  const badge = (s: CoverageStatus) =>
    s === 'ok' ? 'bg-up/20 text-green-300' : s === 'stale' ? 'bg-amber/20 text-amber-300' : s === 'missing' ? 'bg-down/20 text-red-300' : 'bg-purple-500/20 text-purple-300';
  const label = (s: CoverageStatus) => s === 'ok' ? t('ok') : s === 'stale' ? t('stale') : s === 'missing' ? t('missing') : t('suspended');
  return (
    <div>
      <h1 className="text-xl font-bold">{t('coverage')}</h1>
      <p className="text-sm text-gray-400 mt-1 mb-4">{t('coverageSub')}</p>
      {!loaded && <p className="text-gray-400 text-sm">{t('loading')}</p>}
      {loaded && !rows.length && <p className="text-gray-400 text-sm rounded-lg border border-dashed border-border p-6 text-center">{t('loadFailed')}</p>}
      {rows.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full min-w-[650px] text-sm">
            <thead><tr className="bg-panel2 text-gray-300 text-xs">
              <th className="text-start px-3 py-2.5">{t('ticker')}</th><th className="text-start px-3 py-2.5">{t('name')}</th>
              <th className="px-3 py-2.5">{t('status')}</th><th className="px-3 py-2.5">{t('lastUpdate')}</th><th className="text-start px-3 py-2.5">{t('reason')}</th>
            </tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.ticker} className="border-t border-border hover:bg-panel2/60">
                  <td className="px-3 py-2.5 font-bold">{r.ticker}</td>
                  <td className="px-3 py-2.5">{r.nameAr}</td>
                  <td className="px-3 py-2.5 text-center"><span className={`px-2 py-0.5 rounded text-xs font-bold ${badge(r.status)}`}>{label(r.status)}</span></td>
                  <td className="px-3 py-2.5 text-center font-mono">{r.lastUpdate}</td>
                  <td className="px-3 py-2.5 text-xs text-gray-300">{lang === 'ar' ? r.noteAr : r.noteEn}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
