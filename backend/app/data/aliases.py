"""Yahoo symbol aliases — tickers that trade today under a new symbol.

Yahoo Finance dropped the OLD symbol entirely (0 rows even for
``period="max"``), but the company still trades on the EGX under the
new symbol, and Yahoo serves the new symbol with full 2-year history.
Verified live 2026-11-29 (see ``backend/data/sources.md``).

The pipeline re-fetches a missing ticker under its alias and keeps the
ORIGINAL ticker as the key (with ``via`` recorded in coverage.json),
so tickers.csv, the training code and the API do not change.

Deliberately NOT aliased:
- OTMT.CA -> OIH.CA: OTMT was renamed Orascom Investment Holding in
  2018 and OIH.CA is already one of the 60 working tickers. Aliasing
  would download the same company twice. OTMT.CA stays "missing" and
  should be removed from tickers.csv (it is a duplicate, not a gap).
- PIOH spin-offs PRDC.CA (Pioneers Properties) and GDWA.CA (Gadwa):
  separate listed companies since the Oct 2021 demerger, not PIOH
  coverage. PIOH itself continues as ASPI.CA (Aspire Capital Holding).
  Both spin-offs also return full Yahoo history if Mohamed wants them
  added as NEW tickers later.
"""
from __future__ import annotations

# Old ticker (tickers.csv) -> current Yahoo symbol.
YAHOO_ALIASES: dict[str, str] = {
    # Madinet Nasr for Housing & Development rebranded to Madinet Masr
    # in Mar 2023; Reuters code changed MNHD -> MASR.
    "MNHD.CA": "MASR.CA",
    # Pioneers Holding split Oct 2021 and the parent was renamed Aspire
    # Capital Holding; Reuters code changed PIOH -> ASPI.
    "PIOH.CA": "ASPI.CA",
}
