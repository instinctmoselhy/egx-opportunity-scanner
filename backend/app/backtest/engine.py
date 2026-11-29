"""Backtest engine — Egyptian fees, slippage, target/stop/timeout exits.

Costs (per side): 0.33% total (0.25% broker commission + exchange &
clearing fees) + 0.10% slippage. Entry at next session's open, exit at
whichever comes first: target, stop, or a 5-trading-day timeout.
A signal is NEVER emitted without these stats attached.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

FEE_PER_SIDE = 0.0033   # 0.25% commission + exchange/clearing ≈ 0.33%
SLIPPAGE_PER_SIDE = 0.001  # 0.10%
HOLD_DAYS = 5


@dataclass
class BacktestResult:
    n_trades: int
    hit_rate: float
    sharpe: float
    max_drawdown: float
    total_return: float
    avg_return: float
    win_rate: float

    def as_dict(self) -> dict:
        return {
            "n_trades": self.n_trades,
            "hit_rate": round(self.hit_rate, 4),
            "sharpe": round(self.sharpe, 3),
            "max_drawdown": round(self.max_drawdown, 4),
            "total_return": round(self.total_return, 4),
            "avg_return": round(self.avg_return, 4),
            "win_rate": round(self.win_rate, 4),
            "fees_per_side_pct": 0.33,
            "slippage_per_side_pct": 0.10,
        }


def _trade_return(entry: float, exit_px: float) -> float:
    """Net return after fees + slippage on both sides."""
    gross = exit_px / entry - 1
    return gross - 2 * FEE_PER_SIDE - 2 * SLIPPAGE_PER_SIDE


def simulate_trades(df: pd.DataFrame, signals: pd.Series,
                    target_pct: float = 0.04, stop_pct: float = 0.025,
                    hold_days: int = HOLD_DAYS) -> list[float]:
    """signals: boolean Series indexed like df (signal on close of day t).
    Entry = next session open; exits checked on high/low of each held day."""
    rets: list[float] = []
    idx = df.index
    opens, highs, lows, closes = df["open"], df["high"], df["low"], df["close"]
    for i in range(len(df) - 1):
        if not bool(signals.iloc[i]):
            continue
        entry = float(opens.iloc[i + 1])
        if not np.isfinite(entry) or entry <= 0:
            continue
        target = entry * (1 + target_pct)
        stop = entry * (1 - stop_pct)
        exit_px = None
        for j in range(i + 1, min(i + 1 + hold_days, len(df))):
            if float(highs.iloc[j]) >= target:
                exit_px = target
                break
            if float(lows.iloc[j]) <= stop:
                exit_px = stop
                break
        if exit_px is None:
            exit_px = float(closes.iloc[min(i + hold_days, len(df) - 1)])
        rets.append(_trade_return(entry, exit_px))
    return rets


def backtest_signals(df: pd.DataFrame, signals: pd.Series,
                     target_pct: float = 0.04, stop_pct: float = 0.025) -> BacktestResult:
    rets = np.array(simulate_trades(df, signals, target_pct, stop_pct), dtype=float)
    if len(rets) == 0:
        return BacktestResult(0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    equity = np.cumprod(1 + rets)
    peak = np.maximum.accumulate(equity)
    dd = float(np.min((equity - peak) / np.where(peak == 0, 1, peak)))
    sharpe = float(np.mean(rets) / np.std(rets) * np.sqrt(252 / HOLD_DAYS)) if np.std(rets) else 0.0
    return BacktestResult(
        n_trades=len(rets),
        hit_rate=float(np.mean(rets > 0)),
        sharpe=sharpe,
        max_drawdown=dd,
        total_return=float(equity[-1] - 1),
        avg_return=float(np.mean(rets)),
        win_rate=float(np.mean(rets > 0)),
    )


def backtest_rule(df: pd.DataFrame) -> BacktestResult:
    """Baseline rule backtest used for the global stats attached to signals:
    RSI < 35 and MACD histogram turning up, or EMA9 crossing above EMA20."""
    from ..features.indicators import add_features

    feat = add_features(df)
    sig = (
        ((feat["rsi14"] < 35) & (feat["macd_hist"] > feat["macd_hist"].shift(1)))
        | ((feat["ema9"] > feat["ema20"]) & (feat["ema9"].shift(1) <= feat["ema20"].shift(1)))
    ).fillna(False)
    return backtest_signals(df, sig)
