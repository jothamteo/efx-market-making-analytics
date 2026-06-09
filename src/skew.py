"""
Inventory-based quote skewing.

A market maker holding inventory wants to encourage trades that flatten the
book and discourage trades that grow it. The standard tool is a linear shift
of the bid/ask around mid:

    skew = -aggressiveness * (inventory / inventory_cap)
    bid  = mid + skew - half_spread
    ask  = mid + skew + half_spread

Sign conventions:
  - LONG inventory  (inv > 0)  ->  skew < 0  ->  bid and ask both shift DOWN
      => maker's ASK gets more attractive vs. competitors        (more client buys)
      => client buys flatten the long  -> position decreases
  - SHORT inventory (inv < 0)  ->  skew > 0  ->  bid and ask both shift UP
      => maker's BID gets more attractive    (more client sells)
      => client sells flatten the short -> position increases toward zero

`aggressiveness` is the maximum skew (in price units) applied when the
absolute inventory equals `inventory_cap`. Beyond that the skew clamps to
+/- aggressiveness.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class SkewConfig:
    """Linear inventory-skew configuration.

    Attributes
    ----------
    aggressiveness : float
        Max price-unit shift applied at +/- inventory_cap.
        e.g. 0.5 * 1e-4 = half a pip of skew at the cap.
    inventory_cap : float
        Inventory level (base ccy units) at which skew is clamped.
    half_spread : float
        Half-spread around the (skewed) reference mid.
    """
    aggressiveness: float = 0.5e-4         # half a pip
    inventory_cap: float = 5_000_000.0     # 5M EUR
    half_spread: float = 0.5e-4            # 1 pip wide market


def quote_skew(inventory: float | np.ndarray, cfg: SkewConfig) -> float | np.ndarray:
    """Signed skew in price units. Long inventory -> negative skew."""
    norm = np.clip(inventory / cfg.inventory_cap, -1.0, 1.0)
    return -cfg.aggressiveness * norm


def quotes(mid: float | np.ndarray, inventory: float | np.ndarray, cfg: SkewConfig):
    """Return (bid, ask) given mid and current inventory."""
    s = quote_skew(inventory, cfg)
    ref = np.asarray(mid) + s
    return ref - cfg.half_spread, ref + cfg.half_spread


def skewed_fill_price(
    mid: float,
    inventory: float,
    side: str,
    cfg: SkewConfig,
) -> float:
    """Fill price for an incoming aggressor on a skewed quote.

    Client BUY  hits the ASK  (mid + skew + half_spread).
    Client SELL hits the BID  (mid + skew - half_spread).
    """
    s = quote_skew(inventory, cfg)
    if side == "buy":
        return float(mid + s + cfg.half_spread)
    elif side == "sell":
        return float(mid + s - cfg.half_spread)
    raise ValueError(f"unknown side: {side!r}")


def apply_skew_to_trades(trades: pd.DataFrame, cfg: SkewConfig) -> pd.DataFrame:
    """Re-price an existing trade tape under a given skew configuration.

    Walks fills in order, recomputes inventory as we go, and overwrites
    fill_price with the price the client would have crossed at given the
    inventory at the moment of arrival.

    Note: this assumes the *arrival sequence* of trades is independent of the
    skew (clients still come in the same order with the same desired sides).
    A more realistic model would also let skew affect arrival probabilities;
    we keep this simple for the dashboard's backtest harness.
    """
    out = trades.copy().sort_values("timestamp").reset_index(drop=True)
    new_fill: list[float] = []
    new_inv: list[float] = []
    inv = 0.0
    for _, row in out.iterrows():
        px = skewed_fill_price(float(row["mid_at_fill"]), inv, str(row["side"]), cfg)
        new_fill.append(px)
        # Update inventory based on this fill (maker-signed)
        delta = -float(row["size"]) if row["side"] == "buy" else float(row["size"])
        inv += delta
        new_inv.append(inv)
    out["fill_price"] = new_fill
    out["inventory_before_fill"] = [v - (-row["size"] if row["side"] == "buy" else row["size"])
                                    for v, (_, row) in zip(new_inv, out.iterrows())]
    out["inventory_after_fill"] = new_inv
    return out
