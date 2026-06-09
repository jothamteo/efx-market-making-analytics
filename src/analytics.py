"""
Position and P&L analytics from the maker's perspective.

Sign conventions (must match src/simulate.py):
  - Client BUY  -> maker SHORT -> maker delta_qty = -size, cash_in  = +fill_price * size
  - Client SELL -> maker LONG  -> maker delta_qty = +size, cash_out = -fill_price * size

Provides two views of P&L:
  - Per-trade accounting (avg-cost): splits each fill into realized + unrealized.
  - MTM time series:     mtm(t) = cash(t) + inventory(t) * mid(t).
The two reconcile at any timestamp: realized + unrealized == mtm.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


def _maker_signed(trades: pd.DataFrame) -> pd.DataFrame:
    """Add helper columns: maker-signed qty and cash flow per fill."""
    out = trades.copy()
    # Client buy => maker delivers, position decreases, cash increases.
    side_sign = np.where(out["side"] == "buy", -1.0, 1.0)
    out["maker_qty"] = side_sign * out["size"]
    out["maker_cash"] = -side_sign * out["size"] * out["fill_price"]
    return out


def compute_inventory_and_cash(trades: pd.DataFrame) -> pd.DataFrame:
    """Cumulative signed inventory and cash, one row per fill.

    Returns
    -------
    pd.DataFrame
        Trade rows with extra columns:
          'maker_qty', 'maker_cash', 'inventory', 'cash'.
    """
    out = _maker_signed(trades).sort_values("timestamp").reset_index(drop=True)
    out["inventory"] = out["maker_qty"].cumsum()
    out["cash"] = out["maker_cash"].cumsum()
    return out


def per_trade_pnl(trades: pd.DataFrame) -> pd.DataFrame:
    """Decompose each fill into realized + unrealized P&L (avg-cost basis).

    State machine per fill:
      Δq = maker_qty (signed).
      - Same-sign as inventory  -> grow position, update VWAP, realized += 0.
      - Opposite-sign           -> close min(|Δq|, |inv|), realized += (fill - avg) *
                                   qty_closed_signed_by_inventory_direction.
        Any excess flips the position and opens at fill_price.

    Returns the trades DataFrame with added columns:
      'maker_qty', 'maker_cash', 'inventory_after', 'avg_price_after',
      'realized_step', 'realized_cum', 'unrealized_after'.
    """
    base = _maker_signed(trades).sort_values("timestamp").reset_index(drop=True)

    inv = 0.0          # signed position
    avg = 0.0          # cost basis of open position (per unit)
    realized = 0.0

    inv_after: list[float] = []
    avg_after: list[float] = []
    realized_step: list[float] = []
    realized_cum: list[float] = []
    unrealized_after: list[float] = []

    for _, row in base.iterrows():
        dq = float(row["maker_qty"])
        px = float(row["fill_price"])
        step_realized = 0.0

        if inv == 0.0 or np.sign(dq) == np.sign(inv):
            # Adding to position (or opening fresh) — VWAP update
            new_inv = inv + dq
            if new_inv == 0.0:
                avg = 0.0
            else:
                avg = (avg * inv + px * dq) / new_inv
            inv = new_inv
        else:
            # Closing (and possibly flipping)
            close_qty = min(abs(dq), abs(inv))  # always positive
            # P&L direction: if maker was LONG (inv > 0), selling at px > avg = profit
            # If maker was SHORT (inv < 0), buying at px < avg = profit
            step_realized = (px - avg) * close_qty * np.sign(inv)
            realized += step_realized

            remaining = abs(dq) - close_qty
            new_inv = inv + dq
            if abs(new_inv) < 1e-9:
                inv = 0.0
                avg = 0.0
            elif remaining > 0:
                # Position flipped: leftover opens at the fill price
                inv = new_inv
                avg = px
            else:
                # Reduced but didn't close — avg unchanged on the remaining lot
                inv = new_inv

        unreal = inv * (px - avg)  # mark to FILL mid for per-trade view
        inv_after.append(inv)
        avg_after.append(avg)
        realized_step.append(step_realized)
        realized_cum.append(realized)
        unrealized_after.append(unreal)

    base["inventory_after"] = inv_after
    base["avg_price_after"] = avg_after
    base["realized_step"] = realized_step
    base["realized_cum"] = realized_cum
    base["unrealized_after"] = unrealized_after
    return base


def pnl_time_series(
    trades: pd.DataFrame,
    mids: pd.DataFrame,
    *,
    sample_freq: Optional[str] = None,
) -> pd.DataFrame:
    """Continuous MTM P&L on the mid-price grid.

    mtm(t) = cash(t) + inventory(t) * mid(t)

    Parameters
    ----------
    sample_freq : str or None
        If provided (e.g. '1s'), the output is resampled at this interval
        for plotting; otherwise the full mid grid is returned.
    """
    fills = compute_inventory_and_cash(trades)
    # If multiple fills land on the same tick, keep the latest cumulative state.
    step_src = (
        fills.set_index("timestamp")[["inventory", "cash"]]
        .groupby(level=0)
        .last()
        .sort_index()
    )
    step = step_src.reindex(mids.index, method="ffill").fillna(0.0)
    out = mids.join(step)
    out["mtm"] = out["cash"] + out["inventory"] * out["mid"]
    if sample_freq is not None:
        out = out.resample(sample_freq).last().dropna()
    return out


def pnl_summary(trades: pd.DataFrame, mids: pd.DataFrame) -> dict:
    """One-shot summary used by the API and demo scripts."""
    pt = per_trade_pnl(trades)
    ts = pnl_time_series(trades, mids)
    final_mid = float(mids["mid"].iloc[-1])
    final_inv = float(pt["inventory_after"].iloc[-1]) if len(pt) else 0.0
    final_avg = float(pt["avg_price_after"].iloc[-1]) if len(pt) else 0.0
    realized = float(pt["realized_cum"].iloc[-1]) if len(pt) else 0.0
    unrealized = final_inv * (final_mid - final_avg)
    return {
        "n_trades": int(len(pt)),
        "final_inventory": final_inv,
        "final_avg_price": final_avg,
        "final_mid": final_mid,
        "realized_pnl": realized,
        "unrealized_pnl": unrealized,
        "total_pnl": realized + unrealized,
        "mtm_final": float(ts["mtm"].iloc[-1]),
    }
