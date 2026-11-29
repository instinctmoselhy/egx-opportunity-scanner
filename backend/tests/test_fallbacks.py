"""Offline tests for the Yahoo rename aliases (the only fallback left).

TradingView is charts-only since 2026-11-29 (Mohamed's decision): the
TradingView data-feed adapter was removed, so there is no TV test here.
No network is used by these tests.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.data.aliases import YAHOO_ALIASES  # noqa: E402
from app.data.registry import available_sources, get_adapter  # noqa: E402


def test_aliases_cover_renames_only():
    assert YAHOO_ALIASES == {"MNHD.CA": "MASR.CA", "PIOH.CA": "ASPI.CA"}
    # OTMT must NOT be aliased: it is OIH.CA already (aliasing would
    # download the same company twice). OTMT.CA was removed from
    # tickers.csv 2026-11-29 as a duplicate, not a gap.
    assert "OTMT.CA" not in YAHOO_ALIASES
    assert "ESRS.CA" not in YAHOO_ALIASES


def test_tradingview_not_a_data_source():
    # Charts-only decision: no TradingView adapter is registered.
    assert "tradingview" not in available_sources()
    assert sorted(available_sources()) == ["csv", "yfinance"]
    try:
        get_adapter("tradingview")
    except ValueError as e:
        assert "Unknown DATA_SOURCE" in str(e)
    else:  # pragma: no cover
        raise AssertionError("tradingview adapter should not exist")


def test_yfinance_is_default_adapter():
    assert get_adapter().name == "yfinance"


if __name__ == "__main__":  # runnable without pytest: python tests/test_fallbacks.py
    test_aliases_cover_renames_only()
    test_tradingview_not_a_data_source()
    test_yfinance_is_default_adapter()
    print("ALL FALLBACK TESTS PASSED")
