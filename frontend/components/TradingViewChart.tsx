'use client';
import { useEffect, useRef } from 'react';

/**
 * Free TradingView Advanced Real-Time Chart widget.
 * No paid API, no API key, no scraping: the official embed widget
 * (https://www.tradingview.com/widget/advanced-chart/) loads TradingView's
 * own chart + data in the browser. EGX symbols use the EGX: prefix,
 * e.g. EGX:COMI for COMI.CA.
 */
export default function TradingViewChart({
  ticker,
  lang = 'ar',
  height = 420,
}: {
  ticker: string;
  lang?: 'ar' | 'en';
  height?: number;
}) {
  const containerRef = useRef<HTMLDivElement>(null);

  // Strip the .CA suffix: COMI.CA -> COMI, then EGX:COMI
  const base = ticker.replace(/\.CA$/i, '').toUpperCase();
  const symbol = `EGX:${base}`;

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    container.innerHTML = '';
    const widgetDiv = document.createElement('div');
    widgetDiv.className = 'tradingview-widget-container__widget';
    widgetDiv.style.height = '100%';
    widgetDiv.style.width = '100%';
    container.appendChild(widgetDiv);

    const script = document.createElement('script');
    script.src =
      'https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js';
    script.type = 'text/javascript';
    script.async = true;
    script.textContent = JSON.stringify({
      autosize: true,
      symbol,
      interval: 'D',
      timezone: 'Africa/Cairo',
      theme: 'dark',
      style: '1',
      locale: lang,
      toolbar_bg: '#0b1220',
      enable_publishing: false,
      hide_top_toolbar: false,
      allow_symbol_change: true,
      studies: [
        'RSI@tv-basicstudies',
        'MACD@tv-basicstudies',
        'BB@tv-basicstudies',
      ],
      support_host: 'https://www.tradingview.com',
    });
    container.appendChild(script);
    return () => {
      container.innerHTML = '';
    };
  }, [symbol, lang]);

  return (
    <div className="rounded-lg overflow-hidden border border-border">
      <div
        ref={containerRef}
        className="tradingview-widget-container w-full"
        style={{ height }}
      />
      <p className="px-3 py-2 text-[11px] text-gray-400 bg-panel">
        {lang === 'ar'
          ? 'شارت TradingView المباشر — البيانات والرسم من TradingView مجاناً بدون مفتاح API.'
          : 'Live TradingView chart — chart and data provided free by TradingView, no API key.'}
      </p>
    </div>
  );
}
