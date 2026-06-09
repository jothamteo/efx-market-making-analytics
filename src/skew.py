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


def apply_skew_to_trades(
    trades: pd.DataFrame,
    cfg: SkewConfig,
    *,
    fill_sensitivity: float = 0.5,
    seed: int | None = 0,
) -> pd.DataFrame:
    """Re-play a trade tape under a SkewConfig.

    Two mechanisms:
      1. Re-prices each fill at the current SKEWED bid/ask.
      2. Probabilistically drops "adverse" arrivals: when the skew is
         unfavourable for a side (e.g. maker is long -> client SELL is
         priced worse), that client has a reduced probability of executing.

    The drop model is:
        adverse_side_for_maker = "sell" if skew < 0 else "buy" (or "neither")
        p_execute(adverse_side) = max(0, 1 - fill_sensitivity * |skew| / cfg.aggressiveness)
        p_execute(other_side)   = 1.0

    When `cfg.aggressiveness == 0` the formula collapses to p_execute = 1
    everywhere and every arrival fills — identical to the Phase 1-3 tape.
    """
    out = trades.copy().sort_values("timestamp").reset_index(drop=True)
    rng = np.random.default_rng(seed)

    new_fill: list[float] = []
    inv_before: list[float] = []
    inv_after: list[float] = []
    kept: list[bool] = []
    inv = 0.0

    agg = float(cfg.aggressiveness)
    for _, row in out.iterrows():
        s = float(quote_skew(inv, cfg))
        side = str(row["side"])
        size = float(row["size"])

        # Decide whether the client crosses at the skewed quote
        if agg <= 0.0:
            p_exec = 1.0
        else:
            # `unfavourable` if the client side is the same as the side the
            # maker is widening on (long -> ask is cheap (encourage buys);
            # sell side is widened (discourage sells)). Long skew is NEGATIVE.
            is_unfavourable = (side == "sell" and s < 0) or (side == "buy" and s > 0)
            if is_unfavourable:
                # p_drop scales with ABSOLUTE skew relative to half-spread:
                # one half-spread of skew at sensitivity=1.0 drops the trade.
                p_exec = max(0.0, 1.0 - fill_sensitivity * abs(s) / cfg.half_spread)
            else:
                p_exec = 1.0

        if rng.random() <= p_exec:
            px = skewed_fill_price(float(row["mid_at_fill"]), inv, side, cfg)
            new_fill.append(px)
            inv_before.append(inv)
            inv += (-size if side == "buy" else +size)
            inv_after.append(inv)
            kept.append(True)
        else:
            # Trade did NOT execute under this skew setting
            new_fill.append(np.nan)
            inv_before.append(inv)
            inv_after.append(inv)
            kept.append(False)

    out["fill_price"] = new_fill
    out["inventory_before_fill"] = inv_before
    out["inventory_after_fill"] = inv_after
    out["executed"] = kept
    # Drop rejected rows so downstream analytics only see real fills
    return out[out["executed"]].drop(columns=["executed"]).reset_index(drop=True)
