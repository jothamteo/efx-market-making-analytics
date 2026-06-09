"""Hand-checked position & P&L tests.

The example scenario (mid pegged for simplicity, half-spread = 0.5 pip):

  T1: client SELL 1,000,000 @ 1.08495 (mid 1.08500)  -> maker LONG  1,000,000 @ 1.08495
  T2: client BUY    500,000 @ 1.08515 (mid 1.08510)  -> closes 500k of the long
        realized = (1.08515 - 1.08495) * 500_000 = +100.00
  T3: client BUY    800,000 @ 1.08560 (mid 1.08555)  -> closes remaining 500k + opens 300k short
        closing realized = (1.08560 - 1.08495) * 500_000 = +325.00
        new position    = -300,000 @ 1.08560
  Final mid = 1.08555.
  Unrealized on -300k short = -300_000 * (1.08555 - 1.08560) = +15.00

  Realized   = +425.00
  Unrealized = +15.00
  Total      = +440.00

Cross-check via cash + inventory * mid:
  cash = (+1.08495*1_000_000) reversed sign? -> see notes below.
  Maker bought 1M @ 1.08495 -> cash -1_084_950, inv +1_000_000
  Maker sold 500k @ 1.08515  -> cash +542,575, inv +500_000
  Maker sold 800k @ 1.08560  -> cash +868,480, inv -300_000
  cash_final = -1_084_950 + 542,575 + 868,480 = +326,105
  mtm = 326,105 + (-300_000) * 1.08555 = 326,105 - 325,665 = +440.00 ✓
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.analytics import (
    compute_inventory_and_cash,
    per_trade_pnl,
    pnl_time_series,
    pnl_summary,
)


def _scenario() -> tuple[pd.DataFrame, pd.DataFrame]:
    ts = pd.to_datetime(
        ["2026-01-01 09:00:00", "2026-01-01 09:00:01", "2026-01-01 09:00:02"]
    )
    trades = pd.DataFrame(
        [
            {"timestamp": ts[0], "pair": "EURUSD", "client_id": "X", "side": "sell",
             "size": 1_000_000.0, "fill_price": 1.08495, "mid_at_fill": 1.08500},
            {"timestamp": ts[1], "pair": "EURUSD", "client_id": "Y", "side": "buy",
             "size":   500_000.0, "fill_price": 1.08515, "mid_at_fill": 1.08510},
            {"timestamp": ts[2], "pair": "EURUSD", "client_id": "Z", "side": "buy",
             "size":   800_000.0, "fill_price": 1.08560, "mid_at_fill": 1.08555},
        ]
    )
    # Mid grid spanning the trades; final mid = 1.08555
    mid_ts = pd.date_range("2026-01-01 09:00:00", periods=4, freq="1s")
    mids = pd.DataFrame({"mid": [1.08500, 1.08510, 1.08555, 1.08555]}, index=mid_ts)
    return trades, mids


def test_inventory_sign_convention():
    trades, _ = _scenario()
    out = compute_inventory_and_cash(trades)
    # After T1 (client sells -> maker long)
    assert out.loc[0, "inventory"] == pytest.approx(+1_000_000)
    # After T2 (client buys 500k -> maker reduces long)
    assert out.loc[1, "inventory"] == pytest.approx(+500_000)
    # After T3 (client buys 800k -> maker flips to short 300k)
    assert out.loc[2, "inventory"] == pytest.approx(-300_000)


def test_cash_flow_sign_convention():
    trades, _ = _scenario()
    out = compute_inventory_and_cash(trades)
    # Maker buys 1M @ 1.08495 -> cash outflow
    assert out.loc[0, "cash"] == pytest.approx(-1_084_950.0)
    # +542,575 inflow after second fill
    assert out.loc[1, "cash"] == pytest.approx(-1_084_950.0 + 542_575.0)
    # +868,480 inflow after third fill
    assert out.loc[2, "cash"] == pytest.approx(-1_084_950.0 + 542_575.0 + 868_480.0)


def test_realized_per_trade():
    trades, _ = _scenario()
    pt = per_trade_pnl(trades)
    assert pt.loc[0, "realized_step"] == pytest.approx(0.0)
    assert pt.loc[1, "realized_step"] == pytest.approx(+100.0)
    # Trade 3 closes 500k of the long, then opens 300k short — only the close realizes
    assert pt.loc[2, "realized_step"] == pytest.approx(+325.0)
    assert pt.loc[2, "realized_cum"] == pytest.approx(+425.0)


def test_avg_price_tracks_position_flip():
    trades, _ = _scenario()
    pt = per_trade_pnl(trades)
    # After T1 the long is at the sell-side fill (1.08495)
    assert pt.loc[0, "avg_price_after"] == pytest.approx(1.08495)
    # After T2 we still hold the same long lot — avg unchanged
    assert pt.loc[1, "avg_price_after"] == pytest.approx(1.08495)
    # After T3 the position flipped to short; new avg is the T3 fill price
    assert pt.loc[2, "avg_price_after"] == pytest.approx(1.08560)


def test_total_pnl_matches_cash_plus_inventory_mtm():
    trades, mids = _scenario()
    summary = pnl_summary(trades, mids)
    assert summary["realized_pnl"]   == pytest.approx(+425.0)
    assert summary["unrealized_pnl"] == pytest.approx(+15.0)
    assert summary["total_pnl"]      == pytest.approx(+440.0)
    # The MTM path must agree at the terminal point
    assert summary["mtm_final"] == pytest.approx(summary["total_pnl"])


def test_pnl_time_series_terminal_value():
    trades, mids = _scenario()
    ts = pnl_time_series(trades, mids)
    # Terminal MTM should equal realized + unrealized = +440
    assert ts["mtm"].iloc[-1] == pytest.approx(+440.0)
    # Inventory time series should have the expected ffill behaviour
    assert ts["inventory"].iloc[-1] == pytest.approx(-300_000)


def test_round_trip_closes_to_zero_inventory():
    """A buy-then-sell that nets to zero must leave inventory at exactly 0."""
    ts = pd.to_datetime(["2026-01-01 09:00:00", "2026-01-01 09:00:01"])
    trades = pd.DataFrame([
        {"timestamp": ts[0], "pair": "EURUSD", "client_id": "X", "side": "sell",
         "size": 1_000_000.0, "fill_price": 1.08495, "mid_at_fill": 1.08500},
        {"timestamp": ts[1], "pair": "EURUSD", "client_id": "X", "side": "buy",
         "size": 1_000_000.0, "fill_price": 1.08515, "mid_at_fill": 1.08510},
    ])
    pt = per_trade_pnl(trades)
    assert pt.loc[1, "inventory_after"] == pytest.approx(0.0)
    assert pt.loc[1, "avg_price_after"] == pytest.approx(0.0)
    # Captured the full 2-pip spread on 1M = +200
    assert pt.loc[1, "realized_cum"] == pytest.approx(+200.0)
