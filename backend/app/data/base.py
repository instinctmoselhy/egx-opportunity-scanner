"""Pluggable data layer — BaseAdapter interface.

Any new source (paid API, CSV upload, database dump) implements this
interface and registers itself in ``registry.py``. Nothing else in the
codebase may call yfinance / a vendor directly.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import pandas as pd


@dataclass
class FetchResult:
    ticker: str
    df: pd.DataFrame  # columns: open, high, low, close, volume ; DatetimeIndex
    source: str
    rows: int = 0
    status: str = "ok"  # ok | empty | stale | error
    error: str | None = None
    # Provenance when the data came under a different symbol than the
    # requested ticker, e.g. Yahoo rename alias "MASR.CA".
    via: str | None = None


class BaseAdapter(ABC):
    """Interface every price-data source must implement."""

    name: str = "base"

    @abstractmethod
    def fetch_history(self, ticker: str, period: str = "2y", interval: str = "1d") -> FetchResult:
        """Return daily OHLCV for *ticker* (adjusted for splits if the source supports it)."""

    @abstractmethod
    def fetch_batch(self, tickers: list[str], period: str = "2y", interval: str = "1d") -> dict[str, FetchResult]:
        """Fetch many tickers; must never raise for a single bad ticker."""

    def health(self) -> dict:
        return {"adapter": self.name, "status": "ok"}
