'use client';
import type { OverviewData } from '@/lib/types';
import { useLang } from './LanguageProvider';
import { fmt, fmtPct } from '@/lib/api';
import SectorHeatmap from './SectorHeatmap';
import StockChart from './StockChart';

export default function MarketOverview({ data }: { data: OverviewData }) {
  const { lang, t } = useLang();
  const gainers = data.gainers.length ? data.gainers.slice(0, 5) : [...data.tickers].sort((a, b) => b.changePct - a.changePct).slice(0, 5);
  const losers = data.losers.length ? data.losers.slice(0, 5) : [...data.tickers].sort((a, b) => a.changePct - b.changePct).slice(0, 5);
  const total = data.advancers + data.decliners + data.unchanged;
  const advPct = total > 0 ? Math.round((data.advancers / total) * 100) : 0;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="rounded-lg border border-border bg-panel p-4">
          <div className="text-xs text-gray-400">{t('egx30')}</div>
          <div className="text-2xl font-mono font-bold">{fmt(data.egx30, 1)}</div>
          <div className={`font-bold ${data.egx30ChangePct >= 0 ? 'text-up' : 'text-down'}`}>{fmtPct(data.egx30ChangePct)}</div>
          {data.isProxy && <div className="text-[10px] text-gray-500 mt-1">{t('indexProxyNote')}</div>}
        </div>
        <div className="rounded-lg border border-border bg-panel p-4">
          <div className="text-xs text-gray-400">{t('turnover')}</div>
          <div className="text-2xl font-mono font-bold">{(data.turnover / 1e9).toFixed(2)}B</div>
          <div className="text-xs text-gray-400">EGP</div>
        </div>
        <div className="rounded-lg border border-border bg-panel p-4">
          <div className="text-xs text-gray-400">{t('breadth')}</div>
          <div className="text-lg font-bold"><span className="text-up">{data.advancers} ▲</span> / <span className="text-down">{data.decliners} ▼</span> / {data.unchanged} ▬</div>
          <div className="mt-2 h-2 rounded bg-panel2 overflow-hidden flex" dir="ltr">
            <div className="bg-up h-full" style={{ width: `${advPct}%` }} />
            <div className="bg-down h-full" style={{ width: `${100 - advPct}%` }} />
          </div>
        </div>
        <div className="rounded-lg border border-border bg-panel p-4">
          <div className="text-xs text-gray-400">{t('date')}</div>
          <div className="text-lg font-mono font-bold">{data.date}</div>
          <div className="text-xs text-gray-400">{data.tickersCovered} {lang === 'ar' ? 'سهم' : 'tickers'}</div>
        </div>
      </div>
      {data.egx30Candles.length > 0 && (
        <div className="rounded-lg border border-border bg-panel p-4">
          <h2 className="font-bold mb-3">{t('egx30')} — {t('close')}{data.isProxy ? ` (${lang === 'ar' ? 'مؤشر بديل' : 'proxy'})` : ''}</h2>
          <StockChart candles={data.egx30Candles} height={280} showIndicators={false} />
        </div>
      )}
      <div className="grid lg:grid-cols-2 gap-4">
        <div className="rounded-lg border border-border bg-panel p-4">
          <h2 className="font-bold mb-3">{t('sectorHeatmap')}</h2>
          <SectorHeatmap sectors={data.sectors} />
        </div>
        <div className="grid sm:grid-cols-2 gap-4">
          <div className="rounded-lg border border-border bg-panel p-4">
            <h3 className="font-bold mb-2 text-up">{t('topGainers')}</h3>
            {gainers.map((s) => (
              <div key={s.ticker} className="flex justify-between py-1.5 border-b border-border/50 text-sm">
                <span><b>{s.ticker}</b> <span className="text-gray-400 text-xs">{lang === 'ar' ? s.nameAr : s.nameEn}</span></span>
                <span className="font-mono text-up font-bold">{fmtPct(s.changePct)}</span>
              </div>
            ))}
          </div>
          <div className="rounded-lg border border-border bg-panel p-4">
            <h3 className="font-bold mb-2 text-down">{t('topLosers')}</h3>
            {losers.map((s) => (
              <div key={s.ticker} className="flex justify-between py-1.5 border-b border-border/50 text-sm">
                <span><b>{s.ticker}</b> <span className="text-gray-400 text-xs">{lang === 'ar' ? s.nameAr : s.nameEn}</span></span>
                <span className="font-mono text-down font-bold">{fmtPct(s.changePct)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
