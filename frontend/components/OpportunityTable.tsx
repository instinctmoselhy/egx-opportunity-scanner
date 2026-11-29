'use client';
import Link from 'next/link';
import type { Opportunity } from '@/lib/sample-data';
import { useLang } from './LanguageProvider';
import { fmt, fmtPct } from '@/lib/api';

export default function OpportunityTable({ opportunities }: { opportunities: Opportunity[] }) {
  const { lang, t } = useLang();
  if (!opportunities.length) return <p className="text-gray-400 text-sm">{t('noAlerts')}</p>;
  return (
    <div className="overflow-x-auto rounded-lg border border-border">
      <table className="w-full min-w-[900px] text-sm">
        <thead>
          <tr className="bg-panel2 text-gray-300 text-xs">
            <th className="text-start px-3 py-2.5">{t('ticker')}</th>
            <th className="text-start px-3 py-2.5">{t('name')}</th>
            <th className="px-3 py-2.5">{t('confidence')}</th>
            <th className="px-3 py-2.5">{t('entry')}</th>
            <th className="px-3 py-2.5">{t('target')}</th>
            <th className="px-3 py-2.5">{t('stop')}</th>
            <th className="px-3 py-2.5">{t('rr')}</th>
            <th className="px-3 py-2.5">{t('sharpe')} / {t('hitRate')} / {t('maxDD')}</th>
            <th className="text-start px-3 py-2.5">{t('reason')}</th>
          </tr>
        </thead>
        <tbody>
          {opportunities.map((o) => (
            <tr key={o.ticker} className="border-t border-border hover:bg-panel2/60">
              <td className="px-3 py-2.5 font-bold"><Link href={`/stock/${o.ticker}`} className="text-sky-400 hover:underline">{o.ticker}</Link></td>
              <td className="px-3 py-2.5">{lang === 'ar' ? o.nameAr : o.nameEn}</td>
              <td className="px-3 py-2.5 text-center">
                <span className={`inline-block px-2 py-0.5 rounded font-bold ${o.confidence >= 80 ? 'bg-up/20 text-green-300' : o.confidence >= 70 ? 'bg-amber/20 text-amber-300' : 'bg-panel2 text-gray-300'}`}>{o.confidence}%</span>
              </td>
              <td className="px-3 py-2.5 text-center font-mono">{fmt(o.entry)}</td>
              <td className="px-3 py-2.5 text-center font-mono text-up">{fmt(o.target)}</td>
              <td className="px-3 py-2.5 text-center font-mono text-down">{fmt(o.stop)}</td>
              <td className="px-3 py-2.5 text-center font-mono font-bold">{o.rr.toFixed(2)}</td>
              <td className="px-3 py-2.5 text-center font-mono text-xs whitespace-nowrap">{o.sharpe.toFixed(2)} / {(o.hitRate * 100).toFixed(0)}% / {fmtPct(o.maxDD * 100)}</td>
              <td className="px-3 py-2.5 text-xs text-gray-300 max-w-[320px]">{lang === 'ar' ? o.reasonAr : o.reasonEn}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
