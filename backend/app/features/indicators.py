"""Feature engineering — pure pandas/numpy, no TA-Lib.

RSI(14), MACD(12,26,9), EMA 9/20/50/200, SMA 20/50, ATR(14),
Bollinger 20/2, volume spike, breadth inputs, relative strength vs
^CASE30, returns 1/3/5/10d, volatility. All functions are deterministic
and NaN-safe (rows with insufficient history are dropped by callers).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FEATURE_COLUMNS = [
    "rsi14", "macd", "macd_signal", "macd_hist",
    "ema9", "ema20", "ema50", "ema200", "sma20", "sma50",
    "ema9_20", "ema20_50", "price_vs_sma20", "price_vs_sma50",
    "atr14", "atr_pct", "bb_upper", "bb_lower", "bb_pct",
    "vol_spike", "vol_sma20",
    "ret1", "ret3", "ret5", "ret10", "ret20", "volatility20",
    "rs_vs_index", "rs_20d",
    # Context features (experiment 2a): sector momentum + market regime.
    # Always present as columns (zeros when disabled) so model and
    # live-serving shapes can never disagree.
    "sector_mom20", "sector_rel", "regime_above_sma50", "index_ret20",
]

CONTEXT_COLUMNS = ["sector_mom20", "sector_rel", "regime_above_sma50", "index_ret20"]


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()


def add_features(df: pd.DataFrame, index_close: pd.Series | None = None) -> pd.DataFrame:
    """Add all indicator columns to an OHLCV frame (DatetimeIndex)."""
    if df.empty:
        return df.copy()
    out = df.copy().sort_index()
    close, high, low = out["close"], out["high"], out["low"]
    vol = out["volume"] if "volume" in out.columns else pd.Series(0.0, index=out.index)

    out["rsi14"] = _rsi(close, 14)
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    out["macd"] = ema12 - ema26
    out["macd_signal"] = out["macd"].ewm(span=9, adjust=False).mean()
    out["macd_hist"] = out["macd"] - out["macd_signal"]

    for n in (9, 20, 50, 200):
        out[f"ema{n}"] = close.ewm(span=n, adjust=False).mean()
    out["sma20"] = close.rolling(20).mean()
    out["sma50"] = close.rolling(50).mean()
    out["ema9_20"] = out["ema9"] / out["ema20"] - 1
    out["ema20_50"] = out["ema20"] / out["ema50"] - 1
    out["price_vs_sma20"] = close / out["sma20"] - 1
    out["price_vs_sma50"] = close / out["sma50"] - 1

    out["atr14"] = _atr(out, 14)
    out["atr_pct"] = out["atr14"] / close

    mid = out["sma20"]
    sd = close.rolling(20).std()
    out["bb_upper"] = mid + 2 * sd
    out["bb_lower"] = mid - 2 * sd
    out["bb_pct"] = (close - out["bb_lower"]) / (out["bb_upper"] - out["bb_lower"]).replace(0, np.nan)

    out["vol_sma20"] = vol.rolling(20).mean()
    out["vol_spike"] = vol / out["vol_sma20"].replace(0, np.nan)

    for n in (1, 3, 5, 10, 20):
        out[f"ret{n}"] = close.pct_change(n)
    out["volatility20"] = out["ret1"].rolling(20).std() * np.sqrt(252)

    if index_close is not None and len(index_close):
        idx = index_close.reindex(out.index).ffill()
        rel = close / idx.replace(0, np.nan)
        out["rs_20d"] = rel.pct_change(20)
        # rs_vs_index: stock 20d return minus index 20d return
        out["rs_vs_index"] = close.pct_change(20) - idx.pct_change(20)
        # If the index has no usable history (e.g. Yahoo returns only
        # today's bar for ^CASE30), neutralise rather than NaN-out
        # every row — a missing index must never delete the whole dataset.
        if out["rs_vs_index"].isna().all():
            out["rs_vs_index"] = 0.0
            out["rs_20d"] = 0.0
    else:
        out["rs_vs_index"] = 0.0
        out["rs_20d"] = 0.0
    return out


def context_features(prices: dict[str, pd.DataFrame],
                     index_close: pd.Series | None,
                     sectors: dict[str, str] | None = None) -> dict[str, pd.DataFrame]:
    """Sector-momentum + market-regime features, per ticker (experiment 2a).

    - sector_mom20: mean 20-day return of the ticker's sector that day
    - sector_rel:   stock 20d return minus its sector's 20d return
    - regime_above_sma50: 1 if the index (proxy if ^CASE30 has no
      history) is above its 50-day SMA, else 0
    - index_ret20: index 20-day return
    Returns {ticker: DataFrame[CONTEXT_COLUMNS]} indexed by date.
    Missing values are 0.0 (neutral).
    """
    sectors = sectors or {}
    closes = {tk: df["close"] for tk, df in prices.items()
              if not tk.startswith("^") and df is not None and len(df) >= 20}
    if not closes:
        return {}
    mat = pd.concat(closes, axis=1)
    ret20 = mat.pct_change(20)
    sec_series: dict[str, pd.Series] = {}
    for sec in sorted(set(sectors.values())):
        members = [t for t in ret20.columns if sectors.get(t) == sec]
        if members:
            sec_series[sec] = ret20[members].mean(axis=1)
    if index_close is not None and len(index_close) >= 50:
        idx = index_close.reindex(mat.index).ffill()
        idx_ret20 = idx.pct_change(20)
        regime = (idx > idx.rolling(50).mean()).astype(float)
    else:
        idx_ret20 = pd.Series(0.0, index=mat.index)
        regime = pd.Series(0.0, index=mat.index)
    out: dict[str, pd.DataFrame] = {}
    for tk in mat.columns:
        mom = sec_series.get(sectors.get(tk, ""), pd.Series(0.0, index=mat.index))
        frame = pd.DataFrame({
            "sector_mom20": mom,
            "sector_rel": ret20[tk] - mom,
            "regime_above_sma50": regime,
            "index_ret20": idx_ret20,
        })
        out[tk] = frame.fillna(0.0)
    return out


def detect_anomalies(df: pd.DataFrame, z_thresh: float = 2.5) -> list[dict]:
    """Flag unusual volume / price moves: |z| > 2.5 on daily return or volume.

    z-scores use a trailing 60-day window so a flag is always relative to
    the stock's own recent behaviour. Returns flags for the last row only
    plus any in the last 5 sessions (for the per-stock page).
    """
    if df.empty or len(df) < 30:
        return []
    out = df.copy()
    out["ret1"] = out["close"].pct_change()
    flags: list[dict] = []
    for col, label in (("ret1", "price"), ("volume", "volume")):
        s = out[col]
        mu = s.rolling(60).mean()
        sd = s.rolling(60).std()
        z = (s - mu) / sd.replace(0, np.nan)
        for date, val in z.tail(5).items():
            if pd.notna(val) and abs(val) > z_thresh:
                flags.append({
                    "date": str(pd.to_datetime(date).date()),
                    "type": label,
                    "z": round(float(val), 2),
                    "value": round(float(out.loc[date, col]), 4) if col == "ret1" else float(out.loc[date, col]),
                    "direction": "up" if val > 0 else "down",
                })
    return flags


def breadth(prices: dict[str, pd.DataFrame]) -> dict:
    """Market breadth from a dict ticker -> OHLCV frame (last session)."""
    adv = dec = unch = 0
    above_sma50 = total = 0
    for df in prices.values():
        if df is None or len(df) < 2 or "close" not in df.columns:
            continue
        total += 1
        r = df["close"].iloc[-1] / df["close"].iloc[-2] - 1
        if r > 0.0005:
            adv += 1
        elif r < -0.0005:
            dec += 1
        else:
            unch += 1
        if len(df) >= 50 and df["close"].iloc[-1] > df["close"].rolling(50).mean().iloc[-1]:
            above_sma50 += 1
    return {
        "advancers": adv, "decliners": dec, "unchanged": unch,
        "total": total,
        "advance_decline_ratio": round(adv / dec, 2) if dec else (adv if adv else 0),
        "pct_above_sma50": round(100 * above_sma50 / total, 1) if total else 0.0,
    }
