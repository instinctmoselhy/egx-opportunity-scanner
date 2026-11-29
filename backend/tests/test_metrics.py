"""Hand-checked tests for the walk-forward metric fix (task step 3).

The old code summed ~20,000 overlapping per-signal returns into one
curve, producing max_drawdown of -22..-39 and total_return of 28..37.
The fix dailyises: each day's portfolio return is the mean 5-day
return of that day's taken trades / 5, compounded into a real equity
curve — so max_drawdown is in [-1, 0] and total_return is a fraction.

Run: ../.venv/bin/python tests/test_metrics.py
"""
import sys
import os

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.models.train import _daily_returns, _equity_metrics, _strategy_metrics


def close(a, b, tol=1e-9):
    assert abs(a - b) < tol, f"{a} != {b}"


def main():
    # --- Hand case 1: daily returns [0.01, -0.02, 0.01] ---
    # equity: 1.01 -> 1.01*0.98=0.9898 -> 0.9898*1.01=0.999698
    # total = -0.000302 ; maxDD = 0.9898/1.01 - 1 = -0.02
    sharpe, dd, total = _equity_metrics(np.array([0.01, -0.02, 0.01]))
    close(dd, -0.02)
    close(total, 0.999698 - 1)
    assert -1 <= dd <= 0, dd
    print(f"case1 OK: sharpe={sharpe:.3f} maxDD={dd} total={total:.6f}")

    # --- Hand case 2: strategy with known trades ---
    # pred=[1,1,0,1], ret=[0.05,-0.02,0.03,0.10], 4 distinct days
    # daily = [0.05/5, -0.02/5, 0, 0.10/5] = [0.01, -0.004, 0, 0.02]
    # equity: 1.01 -> 1.00596 -> 1.00596 -> 1.0260792
    # total = 0.0260792 ; maxDD = 1.00596/1.01 - 1 = -0.004
    dates = ["2026-01-04", "2026-01-05", "2026-01-06", "2026-01-07"]
    daily = _daily_returns(np.array([1, 1, 0, 1]),
                           np.array([0.05, -0.02, 0.03, 0.10]), dates)
    assert list(np.round(daily, 6)) == [0.01, -0.004, 0.0, 0.02], daily
    sharpe, dd, total = _equity_metrics(daily)
    close(dd, -0.004)
    close(total, 0.0260792)
    assert -1 <= dd <= 0 and -1 <= total <= 10, (dd, total)
    print(f"case2 OK: daily={daily} maxDD={dd} total={total:.6f}")

    # --- Hand case 3: full _strategy_metrics on the same trades ---
    # y_true: up if ret>0.01 -> [1,0,1,1]; pred=[1,1,0,1] -> accuracy 2/4
    m = _strategy_metrics(np.array([1, 1, 0, 1]),
                          np.array([0.05, -0.02, 0.03, 0.10]),
                          np.array([1, 0, 1, 1]), dates=dates)
    assert m["n_trades"] == 3, m
    close(m["hit_rate"], 0.5)
    close(m["win_rate"], 2 / 3, tol=1e-4)  # rounded to 4dp in metrics
    close(m["max_drawdown"], -0.004)
    close(m["total_return"], 0.0261, tol=1e-4)
    assert -1 <= m["max_drawdown"] <= 0
    print(f"case3 OK: {m}")
    print("ALL METRIC TESTS PASSED")


if __name__ == "__main__":
    main()
