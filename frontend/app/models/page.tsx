'use client';
import { useEffect, useState } from 'react';
import ModelTable from '@/components/ModelTable';
import { useLang } from '@/components/LanguageProvider';
import { loadModels } from '@/lib/api';
import { MODELS, type ModelRow } from '@/lib/sample-data';

export default function ModelsPage() {
  const { t } = useLang();
  const [models, setModels] = useState<ModelRow[]>(MODELS);
  useEffect(() => { loadModels().then((r) => setModels(r.data as ModelRow[])); }, []);
  return (
    <div>
      <h1 className="text-xl font-bold">{t('models')}</h1>
      <p className="text-sm text-gray-400 mt-1 mb-4">{t('modelsSub')}</p>
      <ModelTable models={models} />
    </div>
  );
}
