import type { MetadataRoute } from 'next';

const base = process.env.NEXT_PUBLIC_BASE_PATH || '';

export const dynamic = 'force-static';

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'EGX Opportunity Scanner — ماسح فرص البورصة المصرية',
    short_name: 'EGX Scanner',
    description: 'Short-term opportunities on the Egyptian Exchange — analysis only, not investment advice.',
    start_url: `${base}/`,
    scope: `${base}/`,
    display: 'standalone',
    background_color: '#0b0f14',
    theme_color: '#0b0f14',
    lang: 'ar',
    dir: 'rtl',
    icons: [
      { src: `${base}/icon.png`, sizes: '512x512', type: 'image/png', purpose: 'any' },
      { src: `${base}/apple-icon.png`, sizes: '180x180', type: 'image/png' },
    ],
  };
}
