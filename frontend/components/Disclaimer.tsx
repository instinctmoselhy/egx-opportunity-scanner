'use client';
import { useLang } from './LanguageProvider';

export default function Disclaimer() {
  const { t } = useLang();
  return (
    <div className="mt-6 rounded-lg border border-amber/40 bg-amber/10 px-4 py-3 text-xs leading-relaxed text-amber-200">
      <span className="font-bold">⚠ {t('disclaimerShort')} — </span>
      {t('disclaimer')}
      <span className="block mt-1 text-amber-200/70">{t('feesNote')}</span>
    </div>
  );
}
