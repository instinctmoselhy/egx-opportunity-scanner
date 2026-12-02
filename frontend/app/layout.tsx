import type { Metadata } from 'next';
import './globals.css';
import { LanguageProvider } from '@/components/LanguageProvider';
import Header from '@/components/Header';
import Disclaimer from '@/components/Disclaimer';

export const metadata: Metadata = {
  title: 'EGX Opportunity Scanner — ماسح فرص البورصة المصرية',
  description: 'Short-term trading opportunities on the Egyptian Exchange (EGX) — 3–5 day horizon. Analysis only, not investment advice.',
  applicationName: 'EGX Scanner',
  appleWebApp: { capable: true, title: 'EGX Scanner', statusBarStyle: 'black-translucent' },
  formatDetection: { telephone: false },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ar" dir="rtl">
      <body className="bg-terminal text-gray-100 min-h-screen">
        <LanguageProvider>
          <Header />
          <main className="max-w-7xl mx-auto px-3 sm:px-4 py-4">{children}<Disclaimer /></main>
          <footer className="max-w-7xl mx-auto px-4 pb-6 text-[11px] text-gray-500">
            EGX Opportunity Scanner · Yahoo Finance (.CA) · {new Date().getFullYear()}
          </footer>
        </LanguageProvider>
      </body>
    </html>
  );
}
