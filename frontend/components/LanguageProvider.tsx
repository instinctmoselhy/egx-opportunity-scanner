'use client';
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { dict, type DictKey, type Lang } from '@/lib/i18n';

const Ctx = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: (k: DictKey) => string }>({
  lang: 'ar',
  setLang: () => {},
  t: (k) => dict.ar[k],
});

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>('ar');
  useEffect(() => {
    try {
      const saved = localStorage.getItem('egx-lang');
      if (saved === 'en' || saved === 'ar') setLangState(saved);
    } catch {}
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    try { localStorage.setItem('egx-lang', lang); } catch {}
  }, [lang]);
  const setLang = (l: Lang) => setLangState(l);
  const t = (k: DictKey) => dict[lang][k] ?? dict.ar[k];
  return <Ctx.Provider value={{ lang, setLang, t }}>{children}</Ctx.Provider>;
}
export function useLang() { return useContext(Ctx); }
