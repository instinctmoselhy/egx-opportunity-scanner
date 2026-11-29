"""Adapter registry — switch the data source with env DATA_SOURCE.

DATA_SOURCE=yfinance  (default, primary)
DATA_SOURCE=csv       (CSV uploads under backend/data/uploads/)
"""
from __future__ import annotations

import os

from .base import BaseAdapter
from .csv_adapter import CSVAdapter
from .yfinance_adapter import YFinanceAdapter

_ADAPTERS: dict[str, type[BaseAdapter]] = {
    "yfinance": YFinanceAdapter,
    "csv": CSVAdapter,
    # TradingView is charts-only (frontend widget). It is NOT a data
    # source: the TradingView data-feed adapter was removed 2026-11-29
    # per Mohamed's decision. Yahoo (+ its rename aliases) is the only
    # price-data source.
}


def register(name: str, cls: type[BaseAdapter]) -> None:
    """Extension point for a future paid-API adapter."""
    _ADAPTERS[name] = cls


def get_adapter(name: str | None = None) -> BaseAdapter:
    name = (name or os.environ.get("DATA_SOURCE") or "yfinance").lower()
    cls = _ADAPTERS.get(name)
    if cls is None:
        raise ValueError(f"Unknown DATA_SOURCE={name!r}; known: {sorted(_ADAPTERS)}")
    return cls()


def available_sources() -> list[str]:
    return sorted(_ADAPTERS)
