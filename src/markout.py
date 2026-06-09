"""
Post-fill mark-out analysis — the core toxicity metric.

For each fill at time t and price mid_at_fill, we look at the mid at t + h
for several horizons h and ask: did the mid move against the maker's
resulting position?

Sign convention (maker's perspective):
  maker_position_after_fill = -size if client BUY else +size
  mid_drift(h) = mid(t + h) - mid(t)

  maker_markout(h) = maker_position_sign * mid_drift(h) * size

  Equivalently, in price units per unit notional:
    maker_markout_bps(h) = - client_side_sign * mid_drift_bps(h)
    where client_side_sign = +1 for buy, -1 for sell.

  Positive mark-out  => maker gained as the mid moved (favourable flow).
  Negative mark-out  => maker lost as the mid moved (adverse selection / toxic).
"""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd


# Default horizons used across the project (seconds)
DEFAULT_HORIZONS_SEC: tuple[float, ...] = (1.0, 5.0, 30.0, 60.0)


def _future_mid_lookup(
    mids: pd.DataFrame,
    fill_ts: pd.Series,
    horizon_sec: float,
) -> np.ndarray:
    """Return mid(t + horizon) for each fill timestamp, snapping to the next
    available mid tick (right-side asof)."""
    target_ts = fill_ts + pd.to_timedelta(horizon_sec, unit="s")
    # Right-side asof: take the LAST mid at or before the target
    idx = mids.index.searchsorted(target_ts, side="right") - 1
    idx = np.clip(idx, 0, len(mids) - 1)
    return mids["mid"].values[idx]


def compute_markout(
    trades: pd.DataFrame,
    mids: pd.DataFrame,
    *,
    horizons_sec: Iterable[float] = DEFAULT_HORIZONS_SEC,
) -> pd.DataFrame:
    """Per-fill mark-out at each horizon, signed from the maker's perspective.

    Adds columns:
      mid_t_plus_<h>s         : future mid at horizon h
      drift_<h>s              : mid(t+h) - mid_at_fill (price units)
      drift_bps_<h>s          : drift normalized by mid_at_fill, in bps
      markout_<h>s            : signed mark-out in QUOTE ccy ($) per fill
                                 = -client_side_sign * drift * size
      markout_bps_<h>s        : signed mark-out in bps of fill notional
                                 = -client_side_sign * drift_bps
    """
    out = trades.copy().reset_index(drop=True)
    # Maker-side sign: client BUY = -1 (maker short), client SELL = +1 (maker long)
    # markout$ = position_sign * drift * size = (-client_side_sign) * drift * size
    client_side_sign = np.where(out["side"] == "buy", +1.0, -1.0)
    maker_pos_sign = -client_side_sign

    for h in horizons_sec:
        col_mid = f"mid_t_plus_{h:g}s"
        col_drift = f"drift_{h:g}s"
        col_drift_bps = f"drift_bps_{h:g}s"
        col_mo = f"markout_{h:g}s"
        col_mo_bps = f"markout_bps_{h:g}s"

        future_mid = _future_mid_lookup(mids, out["timestamp"], h)
        out[col_mid] = future_mid
        out[col_drift] = future_mid - out["mid_at_fill"]
        out[col_drift_bps] = (out[col_drift] / out["mid_at_fill"]) * 1e4
        out[col_mo] = maker_pos_sign * out[col_drift] * out["size"]
        out[col_mo_bps] = maker_pos_sign * out[col_drift_bps]

    return out


def markout_by_client(
    markout_df: pd.DataFrame,
    *,
    horizons_sec: Iterable[float] = DEFAULT_HORIZONS_SEC,
) -> pd.DataFrame:
    """Aggregate mark-out by client and horizon.

    Reports the average mark-out (in bps of notional) and the total dollar
    mark-out summed across the client's fills, plus trade counts.
    """
    horizons_list = list(horizons_sec)
    rows: list[dict] = []
    for client_id, grp in markout_df.groupby("client_id"):
        row: dict = {"client_id": client_id, "n_trades": len(grp),
                     "total_size": float(grp["size"].sum())}
        for h in horizons_list:
            row[f"avg_markout_bps_{h:g}s"] = float(grp[f"markout_bps_{h:g}s"].mean())
            row[f"total_markout_{h:g}s"] = float(grp[f"markout_{h:g}s"].sum())
        rows.append(row)
    # Sort by the shortest horizon (most attribution-relevant for toxicity)
    sort_col = f"avg_markout_bps_{horizons_list[0]:g}s"
    return pd.DataFrame(rows).sort_values(sort_col)


def overall_markout(
    markout_df: pd.DataFrame,
    *,
    horizons_sec: Iterable[float] = DEFAULT_HORIZONS_SEC,
) -> pd.DataFrame:
    """Single-row summary across all clients (the maker's aggregate mark-out)."""
    row = {"n_trades": int(len(markout_df)),
           "total_size": float(markout_df["size"].sum())}
    for h in horizons_sec:
        row[f"avg_markout_bps_{h:g}s"] = float(markout_df[f"markout_bps_{h:g}s"].mean())
        row[f"total_markout_{h:g}s"] = float(markout_df[f"markout_{h:g}s"].sum())
    return pd.DataFrame([row])
