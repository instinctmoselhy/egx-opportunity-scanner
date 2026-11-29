"""Primary adapter: Yahoo Finance (yfinance).

EGX tickers use the ``.CA`` suffix (e.g. COMI.CA); the index is ^CASE30.
- auto_adjust=True so splits / dividends are handled by Yahoo.
- Retries with backoff; a single ticker failure never aborts a batch.
- Suspended / delisted / missing tickers return an empty FetchResult with
  status="empty" — callers record that in coverage.json, never invent prices.
- Missing trading days (weekends, holidays, suspensions) are simply absent
  rows; downstream code uses business-day logic on the actual index.
"""
from __future__ import annotations

import time

import pandas as pd

from .base import BaseAdapter, FetchResult

try:
    import yfinance as yf
except Exception:  # pragma: no cover
    yf = None  # type: ignore


def _normalise(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    df = df.copy()
    # yfinance >=0.2.31 can return MultiIndex columns for multi-ticker calls
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] if isinstance(c, tuple) else c for c in df.columns]
    df.columns = [str(c).strip().lower() for c in df.columns]
    keep = {c: c for c in ("open", "high", "low", "close", "volume", "adj close") if c in df.columns}
    df = df[list(keep)]
    if "adj close" in df.columns and "close" not in df.columns:
        df = df.rename(columns={"adj close": "close"})
    df = df.drop(columns=[c for c in ("adj close",) if c in df.columns], errors="ignore")
    df.index = pd.to_datetime(df.index)
    # Normalise timezone: yf.download (batch) returns tz-naive dates
    # while Ticker.history (single-ticker fetch, used for aliases and
    # <30-row retries) returns tz-aware Africa/Cairo dates. Downstream
    # code (synthetic_index, the parquet/CSV cache) treats dates as
    # naive, so strip tz here — otherwise pd.concat in synthetic_index
    # raises "Cannot join tz-naive with tz-aware DatetimeIndex".
    if getattr(df.index, "tz", None) is not None:
        df.index = df.index.tz_localize(None)
    df = df[~df.index.duplicated(keep="last")].sort_index()
    for c in ("open", "high", "low", "close", "volume"):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.dropna(subset=["close"])


class YFinanceAdapter(BaseAdapter):
    name = "yfinance"

    def __init__(self, retries: int = 3, backoff: float = 2.0):
        self.retries = retries
        self.backoff = backoff

    def fetch_history(self, ticker: str, period: str = "2y", interval: str = "1d") -> FetchResult:
        if yf is None:
            return FetchResult(ticker, pd.DataFrame(), self.name, 0, "error", "yfinance not installed")
        last_err: Exception | None = None
        for attempt in range(self.retries):
            try:
                t = yf.Ticker(ticker)
                df = t.history(period=period, interval=interval, auto_adjust=True, actions=False)
                df = _normalise(df)
                if df.empty:
                    return FetchResult(ticker, df, self.name, 0, "empty", "no rows returned (suspended/delisted/no data)")
                return FetchResult(ticker, df, self.name, len(df), "ok")
            except Exception as e:  # network / rate-limit / Yahoo outage
                last_err = e
                time.sleep(self.backoff * (attempt + 1))
        return FetchResult(ticker, pd.DataFrame(), self.name, 0, "error", str(last_err))

    def fetch_batch(self, tickers: list[str], period: str = "2y", interval: str = "1d") -> dict[str, FetchResult]:
        """Batch via yf.download when possible (one HTTP call), falling back
        to per-ticker fetch for any ticker the batch missed."""
        out: dict[str, FetchResult] = {}
        if yf is not None and len(tickers) > 1:
            try:
                raw = yf.download(
                    tickers, period=period, interval=interval, auto_adjust=True,
                    group_by="ticker", progress=False, threads=True,
                )
                if raw is not None and not raw.empty:
                    for tk in tickers:
                        try:
                            sub = raw[tk] if tk in raw.columns.get_level_values(0) else pd.DataFrame()
                        except Exception:
                            sub = pd.DataFrame()
                        df = _normalise(sub)
                        if df.empty:
                            out[tk] = FetchResult(tk, df, self.name, 0, "empty", "no rows in batch download")
                        else:
                            out[tk] = FetchResult(tk, df, self.name, len(df), "ok")
            except Exception:
                out = {}
        for tk in tickers:
            if tk not in out:
                out[tk] = self.fetch_history(tk, period=period, interval=interval)
        # Batch downloads sometimes truncate a ticker (e.g. ^CASE30
        # returns a single bar). Retry any ticker with <30 rows
        # individually and keep whichever result is longer.
        for tk in tickers:
            cur = out.get(tk)
            if cur is not None and 0 < cur.rows < 30:
                retry = self.fetch_history(tk, period=period, interval=interval)
                if retry.rows > cur.rows:
                    out[tk] = retry
        return out

    def health(self) -> dict:
        return {"adapter": self.name, "status": "ok" if yf is not None else "missing-library",
                "yfinance": getattr(yf, "__version__", None)}
