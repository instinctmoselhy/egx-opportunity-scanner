"""Backend configuration (env-driven)."""
from __future__ import annotations

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
DATA_SOURCE = os.environ.get("DATA_SOURCE", "yfinance")
DATABASE_URL = os.environ.get("DATABASE_URL", "")
ACTIVE_MODEL = os.environ.get("ACTIVE_MODEL", "ensemble")
TICKERS_CSV = os.path.join(DATA_DIR, "tickers.csv")
REGISTRY_PATH = os.path.join(DATA_DIR, "model_registry.json")

# --- Feature / target configuration (decided by the (a)/(b) experiment,
# see backend/experiment_ab.py and VERIFICATION.md). Training and live
# serving MUST use the same values — both read them from here.
# (a) sector-momentum + market-regime context features: DROPPED.
#     LightGBM walk-forward: Sharpe 3.246 vs 3.601 baseline, hit 0.533
#     vs 0.534 — no improvement, so the features stay zeroed out.
USE_CONTEXT_FEATURES = os.environ.get("USE_CONTEXT_FEATURES", "0") == "1"
# (b) "up" = 5-day forward return above this threshold: KEPT at +2%.
#     LightGBM walk-forward: hit 0.612 vs 0.534 baseline, hybrid hit
#     0.650 vs 0.571 (Sharpe lower at 2.660 vs 3.601 because the
#     stronger target trades less often, hence less daily
#     diversification — per-trade quality is higher).
TARGET_THRESHOLD = float(os.environ.get("TARGET_THRESHOLD", "0.02"))

DISCLAIMER = {
    "ar": "تحليل فقط وليس نصيحة استثمارية. لا يوجد تداول آلي ولا تنفيذ أوامر.",
    "en": "Analysis only, not investment advice. No auto-trading and no order placement.",
}
