"""
Skew backtest harness.

Re-prices the same simulated trade tape under several SkewConfig settings
and reports the resulting P&L vs inventory-variance trade-off.

Caveat (documented in METHODOLOGY.md): trade arrivals are held constant
across skew settings; only fill prices change. A more realistic backtest
would let skew influence which clients arrive and in which direction.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable

import numpy as np
import pandas as pd

from .analytics import pnl_summary, pnl_time_series
from .skew import SkewConfig, apply_skew_to_trades


@dataclass
class BacktestResult:
    """Per-config metrics."""
    label: str
    aggressiveness_pips: float
    inventory_cap: float
    realized_pnl: float
    unrealized_pnl: float
    total_pnl: float
    final_inventory: float
    inventory_std: float        # std dev of inventory over the session
    max_abs_inventory: float    # peak |inventory|


def run_backtest(
    trades: pd.DataFrame,
    mids: pd.DataFrame,
    cfgs: Iterable[tuple[str, SkewConfig]],
) -> pd.DataFrame:
    """Run the trade tape through each named SkewConfig and return a metrics table.

    Parameters
    ----------
    cfgs : iterable of (label, SkewConfig)
        e.g. [("none", SkewConfig(aggressiveness=0)), ("mild", ...), ...]

    Returns
    -------
    pd.DataFrame
        One row per config with P&L, inventory variance, peak inventory, etc.
    """
    rows: list[BacktestResult] = []
    for label, cfg in cfgs:
        rep = apply_skew_to_trades(trades, cfg)
        summary = pnl_summary(rep, mids)
        ts = pnl_time_series(rep, mids, sample_freq="1s")
        rows.append(BacktestResult(
            label=label,
            aggressiveness_pips=cfg.aggressiveness * 1e4,
            inventory_cap=cfg.inventory_cap,
            realized_pnl=summary["realized_pnl"],
            unrealized_pnl=summary["unrealized_pnl"],
            total_pnl=summary["total_pnl"],
            final_inventory=summary["final_inventory"],
            inventory_std=float(ts["inventory"].std()),
            max_abs_inventory=float(ts["inventory"].abs().max()),
        ))
    return pd.DataFrame([asdict(r) for r in rows])


def standard_sweep(half_spread: float, inventory_cap: float = 5_000_000.0) -> list[tuple[str, SkewConfig]]:
    """A convenient grid: no skew, mild, moderate, aggressive, max."""
    grid = [
        ("none",       0.0),
        ("mild",       0.25e-4),
        ("moderate",   0.5e-4),
        ("aggressive", 1.0e-4),
        ("max",        2.0e-4),
    ]
    return [
        (label, SkewConfig(aggressiveness=a, inventory_cap=inventory_cap, half_spread=half_spread))
        for label, a in grid
    ]
