'use client';
import { useEffect, useState } from 'react';
import ModelTable from '@/components/ModelTable';
import { useLang } from '@/components/LanguageProvider';
import { loadModels } from '@/lib/api';
import type { ModelRow } from '@/lib/types';

export default function ModelsPage() {
  const { t } = useLang();
  const [models, setModels] = useState<ModelRow[]>([]);
  const [best, setBest] = useState('');
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    loadModels().then((r) => { setModels(r.rows); setBest(r.bestModel); setLoaded(true); });
  }, []);
  return (
    <div>
      <h1 className="text-xl font-bold">{t('models')}</h1>
      <p className="text-sm text-gray-400 mt-1 mb-4">{t('modelsSub')}</p>
      {best && <p className="text-xs text-gray-400 mb-3">{t('bestModel')}: <b className="text-amber-300">{best}</b></p>}
      {!loaded && <p className="text-gray-400 text-sm">{t('loading')}</p>}
      {loaded && !models.length && <p className="text-gray-400 text-sm rounded-lg border border-dashed border-border p-6 text-center">{t('loadFailed')}</p>}
      {models.length > 0 && <ModelTable models={models} />}
    </div>
  );
}
