import StockView from './StockView';
import { TICKERS_INDEX } from '@/lib/tickers.generated';

export function generateStaticParams() {
  return TICKERS_INDEX.map((row) => ({ ticker: row.ticker }));
}

export default function StockPage({ params }: { params: { ticker: string } }) {
  return <StockView ticker={String(params.ticker).toUpperCase()} />;
}
