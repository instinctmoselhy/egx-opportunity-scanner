'use client';
import { useEffect, useState } from 'react';
import OpportunityTable from '@/components/OpportunityTable';
import { useLang } from '@/components/LanguageProvider';
import { loadOpportunities } from '@/lib/api';
import { OPPORTUNITIES, type Opportunity } from '@/lib/sample-data';

export default function OpportunitiesPage() {
  const { t } = useLang();
  const [opps, setOpps] = useState<Opportunity[]>(OPPORTUNITIES);
  const [source, setSource] = useState('');
  useEffect(() => { loadOpportunities().then((r) => { setOpps(r.data as Opportunity[]); setSource(r.source); }); }, []);
  return (
    <div>
      <h1 className="text-xl font-bold">{t('opportunities')}</h1>
      <p className="text-sm text-gray-400 mt-1 mb-4">{t('opportunitiesSub')}{source && source !== 'api' ? ` — ${t('sampleData')}` : ''}</p>
      <OpportunityTable opportunities={opps} />
      <p className="text-[11px] text-gray-500 mt-3">{t('noSignalNoStats')} · {t('feesNote')}</p>
    </div>
  );
}
