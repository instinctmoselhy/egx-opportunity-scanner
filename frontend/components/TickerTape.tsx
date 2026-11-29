'use client';
import Link from 'next/link';
import { TICKERS } from '@/lib/sample-data';
import { fmtPct } from '@/lib/api';
import { useLang } from './LanguageProvider';

export default function TickerTape() {
  const { lang } = useLang();
  const items = [...TICKERS, ...TICKERS];
  return (
    <div className="overflow-hidden border-b border-border bg-panel whitespace-nowrap" dir="ltr">
      <div className="inline-flex animate-[tape_40s_linear_infinite] py-1.5">
        {items.map((s, i) => (
          <Link key={`${s.ticker}-${i}`} href={`/stock/${s.ticker}`} className="mx-4 inline-flex items-center gap-2 text-xs">
            <span className="font-bold text-white">{s.ticker}</span>
            <span className="text-gray-400 hidden sm:inline">{lang === 'ar' ? s.nameAr : s.nameEn}</span>
            <span className="font-mono">{s.price.toFixed(2)}</span>
            <span className={`font-mono font-bold ${s.changePct >= 0 ? 'text-up' : 'text-down'}`}>{fmtPct(s.changePct)}</span>
          </Link>
        ))}
      </div>
      <style jsx>{`@keyframes tape { from { transform: translateX(0); } to { transform: translateX(-50%); } }`}</style>
    </div>
  );
}
