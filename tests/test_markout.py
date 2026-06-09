"""Hand-checked mark-out sign and value tests.

Scenario:
  Mid grid (1s ticks):
    09:00:00 -> 1.08500
    09:00:01 -> 1.08510
    09:00:02 -> 1.08520
    09:00:03 -> 1.08530   (used for 1s horizon from t = 2)
    09:00:05 -> 1.08540
    09:00:32 -> 1.08550

  Trade A at 09:00:02: client BUY 1,000,000 @ 1.08525, mid_at_fill 1.08520
    Maker is SHORT 1M.
    Mid at t+1s = 1.08530 -> drift = +0.00010
    Markout$ = -client_side(+1) * +0.00010 * 1_000_000 = -100 USD  (adverse)

  Trade B at 09:00:02: client SELL 1,000,000 @ 1.08515, mid_at_fill 1.08520
    Maker is LONG 1M.
    Mid at t+1s = 1.08530 -> drift = +0.00010
    Markout$ = -client_side(-1) * +0.00010 * 1_000_000 = +100 USD  (favourable)
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.markout import (
    DEFAULT_HORIZONS_SEC,
    compute_markout,
    markout_by_client,
    overall_markout,
)


def _mid_grid() -> pd.DataFrame:
    ts = pd.to_datetime([
        "2026-01-01 09:00:00", "2026-01-01 09:00:01", "2026-01-01 09:00:02",
        "2026-01-01 09:00:03", "2026-01-01 09:00:05", "2026-01-01 09:00:32",
        "2026-01-01 09:01:02",
    ])
    prices = [1.08500, 1.08510, 1.08520, 1.08530, 1.08540, 1.08550, 1.08560]
    return pd.DataFrame({"mid": prices}, index=ts)


def _trades() -> pd.DataFrame:
    t = pd.to_datetime("2026-01-01 09:00:02")
    return pd.DataFrame([
        {"timestamp": t, "pair": "EURUSD", "client_id": "TOXIC", "side": "buy",
         "size": 1_000_000.0, "fill_price": 1.08525, "mid_at_fill": 1.08520},
        {"timestamp": t, "pair": "EURUSD", "client_id": "BENIGN", "side": "sell",
         "size": 1_000_000.0, "fill_price": 1.08515, "mid_at_fill": 1.08520},
    ])


def test_markout_sign_toxic_buy_negative():
    out = compute_markout(_trades(), _mid_grid(), horizons_sec=(1.0,))
    row = out[out["client_id"] == "TOXIC"].iloc[0]
    assert row["drift_1s"] == pytest.approx(+0.00010)
    # Client BUY + mid going up => maker (short) is hurt
    assert row["markout_1s"] == pytest.approx(-100.0)


def test_markout_sign_benign_sell_positive():
    out = compute_markout(_trades(), _mid_grid(), horizons_sec=(1.0,))
    row = out[out["client_id"] == "BENIGN"].iloc[0]
    # Client SELL + mid going up => maker (long) gains
    assert row["markout_1s"] == pytest.approx(+100.0)


def test_markout_multiple_horizons():
    """1s = +1 pip; 5s = +2 pips; 30s = +3 pips; 60s = +4 pips."""
    out = compute_markout(_trades(), _mid_grid(), horizons_sec=(1.0, 5.0, 30.0, 60.0))
    toxic = out[out["client_id"] == "TOXIC"].iloc[0]
    assert toxic["drift_1s"]   == pytest.approx(+0.00010)
    assert toxic["drift_5s"]   == pytest.approx(+0.00020)
    assert toxic["drift_30s"]  == pytest.approx(+0.00030)
    assert toxic["drift_60s"]  == pytest.approx(+0.00040)
    # Markout in USD scales linearly with drift on a 1M trade
    assert toxic["markout_5s"]  == pytest.approx(-200.0)
    assert toxic["markout_30s"] == pytest.approx(-300.0)
    assert toxic["markout_60s"] == pytest.approx(-400.0)


def test_markout_bps_units():
    out = compute_markout(_trades(), _mid_grid(), horizons_sec=(1.0,))
    toxic = out[out["client_id"] == "TOXIC"].iloc[0]
    # +1 pip on 1.08520 = 0.92 bps (approx)
    expected_bps = (0.00010 / 1.08520) * 1e4
    assert toxic["drift_bps_1s"] == pytest.approx(expected_bps)
    # Maker mark-out has opposite sign on a client BUY
    assert toxic["markout_bps_1s"] == pytest.approx(-expected_bps)


def test_by_client_aggregation():
    raw = compute_markout(_trades(), _mid_grid(), horizons_sec=(1.0,))
    agg = markout_by_client(raw, horizons_sec=(1.0,))
    # Should have two rows, one per client; sorted by 5s would fail with only
    # 1s available — but the function sorts by avg_markout_bps_5s; this test
    # uses 1s only so we simply check both clients are present.
    assert set(agg["client_id"]) == {"TOXIC", "BENIGN"}


def test_overall_markout_sums_to_zero_on_offsetting_flow():
    """Equal-and-opposite flow at the same instant -> overall mark-out is zero."""
    raw = compute_markout(_trades(), _mid_grid(), horizons_sec=(1.0,))
    overall = overall_markout(raw, horizons_sec=(1.0,))
    assert overall["total_markout_1s"].iloc[0] == pytest.approx(0.0)


def test_horizon_beyond_grid_clamps_to_last_mid():
    """A horizon past the end of the mid series uses the final mid value."""
    out = compute_markout(_trades(), _mid_grid(), horizons_sec=(3600.0,))
    toxic = out[out["client_id"] == "TOXIC"].iloc[0]
    # Final mid in the grid is 1.08560, mid_at_fill was 1.08520
    assert toxic["drift_3600s"] == pytest.approx(+0.00040)
