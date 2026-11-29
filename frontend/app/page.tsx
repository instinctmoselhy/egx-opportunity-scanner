'use client';
import { useEffect, useState } from 'react';
import MarketOverview from '@/components/MarketOverview';
import { useLang } from '@/components/LanguageProvider';
import { loadOverview } from '@/lib/api';

export default function HomePage() {
  const { t } = useLang();
  const [source, setSource] = useState('');
  useEffect(() => { loadOverview().then((r) => setSource(r.source)); }, []);
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <h1 className="text-xl font-bold">{t('marketOverview')}</h1>
        {source && source !== 'api' && <span className="text-[11px] bg-amber/20 text-amber-300 px-2 py-1 rounded font-bold">{t('backendOffline')} · {t('sampleData')}</span>}
        {source === 'api' && <span className="text-[11px] bg-up/20 text-green-300 px-2 py-1 rounded font-bold">{t('backendOnline')}</span>}
      </div>
      <MarketOverview />
    </div>
  );
}
