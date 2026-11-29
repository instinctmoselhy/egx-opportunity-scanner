'use client';
import { SECTORS } from '@/lib/sample-data';
import { useLang } from './LanguageProvider';
import { fmtPct } from '@/lib/api';

export default function SectorHeatmap({ sectors = SECTORS }: { sectors?: typeof SECTORS }) {
  const { lang } = useLang();
  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
      {sectors.map((s) => {
        const v = s.changePct;
        const bg = v >= 2 ? 'bg-green-700' : v >= 0.5 ? 'bg-green-800/80' : v >= 0 ? 'bg-green-900/60' : v <= -1.5 ? 'bg-red-700' : v <= -0.5 ? 'bg-red-800/80' : 'bg-red-900/60';
        return (
          <div key={s.nameEn} className={`rounded-lg p-3 ${bg}`}>
            <div className="text-sm font-bold text-white">{lang === 'ar' ? s.nameAr : s.nameEn}</div>
            <div className="text-lg font-mono font-bold text-white">{fmtPct(v)}</div>
            <div className="text-[11px] text-white/70">{s.count} {lang === 'ar' ? 'سهم' : 'stocks'}</div>
          </div>
        );
      })}
    </div>
  );
}
