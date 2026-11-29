'use client';
import PortfolioTable from '@/components/PortfolioTable';
import { useLang } from '@/components/LanguageProvider';

export default function PortfolioPage() {
  const { t } = useLang();
  return (
    <div>
      <h1 className="text-xl font-bold">{t('portfolio')}</h1>
      <p className="text-sm text-gray-400 mt-1 mb-4">{t('portfolioSub')}</p>
      <PortfolioTable />
    </div>
  );
}
