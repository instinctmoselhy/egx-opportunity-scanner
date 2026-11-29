'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import LanguageToggle from './LanguageToggle';
import TickerTape from './TickerTape';
import { useLang } from './LanguageProvider';

export default function Header() {
  const { t } = useLang();
  const pathname = usePathname();
  const links = [
    { href: '/', label: t('navOverview') },
    { href: '/opportunities', label: t('navOpportunities') },
    { href: '/models', label: t('navModels') },
    { href: '/portfolio', label: t('navPortfolio') },
    { href: '/coverage', label: t('navCoverage') },
    { href: '/alerts', label: t('navAlerts') },
  ];
  return (
    <header className="sticky top-0 z-40 bg-terminal/95 backdrop-blur border-b border-border">
      <div className="max-w-7xl mx-auto px-3 sm:px-4 py-3 flex flex-wrap items-center gap-3">
        <Link href="/" className="flex items-center gap-2">
          <span className="w-8 h-8 rounded bg-amber text-black font-black flex items-center justify-center text-sm">EGX</span>
          <span className="leading-tight">
            <span className="block font-bold text-sm sm:text-base">{t('appName')}</span>
            <span className="block text-[11px] text-gray-400">{t('tagline')}</span>
          </span>
        </Link>
        <nav className="flex flex-wrap gap-1 ms-auto order-3 w-full sm:w-auto sm:order-none">
          {links.map((l) => (
            <Link key={l.href} href={l.href} className={`px-3 py-1.5 rounded-md text-xs sm:text-sm font-bold ${pathname === l.href ? 'bg-panel2 text-amber' : 'text-gray-300 hover:bg-panel2'}`}>{l.label}</Link>
          ))}
        </nav>
        <div className="ms-auto sm:ms-0"><LanguageToggle /></div>
      </div>
      <TickerTape />
    </header>
  );
}
