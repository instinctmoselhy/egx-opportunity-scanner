'use client';
import { useEffect, useState } from 'react';
import MarketOverview from '@/components/MarketOverview';
import { useLang } from '@/components/LanguageProvider';
import { loadOverview } from '@/lib/api';
import type { OverviewData } from '@/lib/types';

export default function HomePage() {
  const { t } = useLang();
  const [data, setData] = useState<OverviewData | null>(null);
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    loadOverview().then((r) => { setData(r.data); setLoaded(true); });
  }, []);
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <h1 className="text-xl font-bold">{t('marketOverview')}</h1>
        {data && <span className="text-[11px] bg-panel2 text-gray-300 px-2 py-1 rounded font-bold">{t('dataAsOf')} {data.date}</span>}
      </div>
      {!loaded && <p className="text-gray-400 text-sm">{t('loading')}</p>}
      {loaded && !data && <p className="text-gray-400 text-sm rounded-lg border border-dashed border-border p-6 text-center">{t('loadFailed')}</p>}
      {data && <MarketOverview data={data} />}
      {data && <p className="mt-4 text-[11px] text-gray-500">{t('dataStaleNote')}</p>}
    </div>
  );
}
