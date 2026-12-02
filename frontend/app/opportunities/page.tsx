'use client';
import { useEffect, useState } from 'react';
import OpportunityTable from '@/components/OpportunityTable';
import { useLang } from '@/components/LanguageProvider';
import { loadOpportunities } from '@/lib/api';
import type { Opportunity, SuppressedRow } from '@/lib/types';

export default function OpportunitiesPage() {
  const { lang, t } = useLang();
  const [opps, setOpps] = useState<Opportunity[]>([]);
  const [suppressed, setSuppressed] = useState<SuppressedRow[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [showSuppressed, setShowSuppressed] = useState(false);
  useEffect(() => {
    loadOpportunities().then((r) => { setOpps(r.rows); setSuppressed(r.suppressed); setLoaded(true); });
  }, []);
  return (
    <div>
      <h1 className="text-xl font-bold">{t('opportunities')}</h1>
      <p className="text-sm text-gray-400 mt-1 mb-4">{t('opportunitiesSub')}</p>
      {!loaded && <p className="text-gray-400 text-sm">{t('loading')}</p>}
      {loaded && !opps.length && <p className="text-gray-400 text-sm rounded-lg border border-dashed border-border p-6 text-center">{t('opportunitiesEmpty')}</p>}
      {opps.length > 0 && <OpportunityTable opportunities={opps} />}
      {suppressed.length > 0 && (
        <div className="mt-5">
          <button onClick={() => setShowSuppressed((v) => !v)} className="text-sm font-bold text-amber-300 hover:underline">
            {t('suppressedTitle')} ({suppressed.length}) {showSuppressed ? '▲' : '▼'}
          </button>
          <p className="text-[11px] text-gray-500 mt-1">{t('suppressedSub')}</p>
          {showSuppressed && (
            <div className="mt-2 overflow-x-auto rounded-lg border border-border">
              <table className="w-full min-w-[600px] text-sm">
                <thead><tr className="bg-panel2 text-gray-300 text-xs">
                  <th className="text-start px-3 py-2.5">{t('ticker')}</th>
                  <th className="text-start px-3 py-2.5">{t('name')}</th>
                  <th className="text-start px-3 py-2.5">{t('reason')}</th>
                </tr></thead>
                <tbody>
                  {suppressed.map((s) => (
                    <tr key={s.ticker} className="border-t border-border">
                      <td className="px-3 py-2 font-bold">{s.ticker}</td>
                      <td className="px-3 py-2">{lang === 'ar' ? s.nameAr : s.ticker}</td>
                      <td className="px-3 py-2 text-xs text-gray-300" dir="ltr">{s.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
      <p className="text-[11px] text-gray-500 mt-3">{t('noSignalNoStats')} · {t('feesNote')}</p>
    </div>
  );
}
