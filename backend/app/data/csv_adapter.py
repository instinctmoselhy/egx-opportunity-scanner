"""CSV adapter — same BaseAdapter interface, for manual uploads.

Expected CSV layout (one file per ticker, or one file with a `ticker`
column): date,open,high,low,close,volume  (date = YYYY-MM-DD).
Files live under ``backend/data/uploads/`` named ``<TICKER>.csv``
(e.g. ``COMI.CA.csv``). This is the stub / extension point for a paid
API adapter later: implement BaseAdapter the same way and register it.
"""
from __future__ import annotations

import os

import pandas as pd

from .base import BaseAdapter, FetchResult
from .yfinance_adapter import _normalise


class CSVAdapter(BaseAdapter):
    name = "csv"

    def __init__(self, upload_dir: str | None = None):
        here = os.path.dirname(os.path.abspath(__file__))
        self.upload_dir = upload_dir or os.path.join(here, "..", "..", "data", "uploads")
        self.upload_dir = os.path.abspath(self.upload_dir)

    def _path(self, ticker: str) -> str:
        safe = ticker.replace("^", "").replace("/", "_")
        return os.path.join(self.upload_dir, f"{safe}.csv")

    def fetch_history(self, ticker: str, period: str = "2y", interval: str = "1d") -> FetchResult:
        path = self._path(ticker)
        if not os.path.exists(path):
            return FetchResult(ticker, pd.DataFrame(), self.name, 0, "empty", f"no CSV upload at {path}")
        try:
            raw = pd.read_csv(path)
            raw.columns = [str(c).strip().lower() for c in raw.columns]
            if "ticker" in raw.columns:
                raw = raw[raw["ticker"].astype(str).str.upper() == ticker.upper()]
            if "date" not in raw.columns:
                return FetchResult(ticker, pd.DataFrame(), self.name, 0, "error", "CSV needs a date column")
            raw["date"] = pd.to_datetime(raw["date"])
            raw = raw.set_index("date").sort_index()
            df = _normalise(raw)
            if df.empty:
                return FetchResult(ticker, df, self.name, 0, "empty", "CSV has no usable rows")
            return FetchResult(ticker, df, self.name, len(df), "ok")
        except Exception as e:
            return FetchResult(ticker, pd.DataFrame(), self.name, 0, "error", str(e))

    def fetch_batch(self, tickers: list[str], period: str = "2y", interval: str = "1d") -> dict[str, FetchResult]:
        return {tk: self.fetch_history(tk, period, interval) for tk in tickers}
