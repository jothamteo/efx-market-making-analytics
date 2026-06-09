"""
Client / flow segmentation by short-horizon mark-out.

A client whose average short-horizon mark-out is consistently NEGATIVE for the
maker (i.e. the mid drifts against the maker's resulting position) is toxic.
We bucket clients into three classes using thresholds on the average mark-out
in basis points at a chosen reference horizon (default 5s).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class SegmentationConfig:
    """Thresholds on the maker's average mark-out (bps) at `horizon_sec`.

    A client is:
      - BENIGN  if avg_markout_bps > +benign_threshold_bps
      - TOXIC   if avg_markout_bps < -toxic_threshold_bps
      - NEUTRAL otherwise
    """
    horizon_sec: float = 5.0
    benign_threshold_bps: float = 0.10
    toxic_threshold_bps: float = 0.10


def classify_clients(
    markout_by_client_df: pd.DataFrame,
    cfg: SegmentationConfig = SegmentationConfig(),
) -> pd.DataFrame:
    """Add a 'segment' column ('benign'|'neutral'|'toxic') given the per-client
    mark-out aggregation produced by `src.markout.markout_by_client`."""
    col = f"avg_markout_bps_{cfg.horizon_sec:g}s"
    if col not in markout_by_client_df.columns:
        raise KeyError(
            f"{col!r} not in markout_by_client output — was the horizon used?"
        )
    out = markout_by_client_df.copy()
    bps = out[col].to_numpy()
    seg = np.where(
        bps > cfg.benign_threshold_bps, "benign",
        np.where(bps < -cfg.toxic_threshold_bps, "toxic", "neutral"),
    )
    out["segment"] = seg
    return out.sort_values(col)
