'use client';
import { useLang } from './LanguageProvider';

export default function LanguageToggle() {
  const { lang, setLang } = useLang();
  return (
    <div className="flex rounded-md overflow-hidden border border-border text-xs font-bold" dir="ltr">
      <button onClick={() => setLang('ar')} className={`px-3 py-1.5 ${lang === 'ar' ? 'bg-amber text-black' : 'bg-panel text-gray-300'}`}>عربي</button>
      <button onClick={() => setLang('en')} className={`px-3 py-1.5 ${lang === 'en' ? 'bg-amber text-black' : 'bg-panel text-gray-300'}`}>EN</button>
    </div>
  );
}
