"""Skew direction and magnitude tests."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.skew import SkewConfig, quote_skew, quotes, skewed_fill_price, apply_skew_to_trades
from src.segmentation import SegmentationConfig, classify_clients


CFG = SkewConfig(aggressiveness=0.5e-4, inventory_cap=5_000_000.0, half_spread=0.5e-4)


def test_skew_direction_long_inventory_pushes_quotes_down():
    """Long => maker wants clients to BUY => ask should be MORE attractive (lower)."""
    s = quote_skew(+5_000_000.0, CFG)
    assert s == pytest.approx(-0.5e-4)  # full negative skew at cap


def test_skew_direction_short_inventory_pushes_quotes_up():
    s = quote_skew(-5_000_000.0, CFG)
    assert s == pytest.approx(+0.5e-4)


def test_skew_zero_inventory_zero_skew():
    assert quote_skew(0.0, CFG) == pytest.approx(0.0)


def test_skew_clamps_beyond_cap():
    s_at_cap = quote_skew(CFG.inventory_cap, CFG)
    s_above  = quote_skew(CFG.inventory_cap * 10, CFG)
    assert s_above == pytest.approx(s_at_cap)


def test_quote_bid_ask_relationship():
    mid = 1.0850
    # With ZERO inventory, bid/ask are symmetric around mid
    bid, ask = quotes(mid, 0.0, CFG)
    assert bid == pytest.approx(mid - CFG.half_spread)
    assert ask == pytest.approx(mid + CFG.half_spread)
    # With LONG inventory, both bid and ask shift DOWN by aggressiveness
    bid_l, ask_l = quotes(mid, CFG.inventory_cap, CFG)
    assert bid_l == pytest.approx(mid - CFG.aggressiveness - CFG.half_spread)
    assert ask_l == pytest.approx(mid - CFG.aggressiveness + CFG.half_spread)


def test_fill_price_obeys_quote_when_long():
    """Long + aggressive skew: ask sits BELOW mid -> client buy fills below mid."""
    cfg_strong = SkewConfig(aggressiveness=2.0e-4, inventory_cap=5_000_000.0, half_spread=0.5e-4)
    fill = skewed_fill_price(mid=1.0850, inventory=cfg_strong.inventory_cap, side="buy", cfg=cfg_strong)
    assert fill < 1.0850  # below mid because we want to attract buys


def test_fill_price_obeys_quote_when_short():
    """Short + aggressive skew: bid sits ABOVE mid -> client sell fills above mid."""
    cfg_strong = SkewConfig(aggressiveness=2.0e-4, inventory_cap=5_000_000.0, half_spread=0.5e-4)
    fill = skewed_fill_price(mid=1.0850, inventory=-cfg_strong.inventory_cap, side="sell", cfg=cfg_strong)
    assert fill > 1.0850


def test_apply_skew_to_trades_updates_fill_prices_monotonically():
    """When the maker is steadily accumulating long inventory, successive
    buy fills should price LOWER and lower (skew dragging the ask down)."""
    ts = pd.date_range("2026-01-01 09:00:00", periods=4, freq="1s")
    # Stream of client SELLs that pile inventory onto the maker
    trades = pd.DataFrame([
        {"timestamp": ts[i], "pair": "EURUSD", "client_id": "X", "side": "sell",
         "size": 1_500_000.0, "fill_price": 1.0850 - CFG.half_spread,
         "mid_at_fill": 1.0850}
        for i in range(4)
    ])
    out = apply_skew_to_trades(trades, CFG)
    # As maker accumulates LONG, the SKEW shifts down -> bids shift down too
    # So each successive sell client gets a WORSE bid (lower fill)
    fills = out["fill_price"].to_numpy()
    assert all(fills[i] >= fills[i + 1] - 1e-12 for i in range(len(fills) - 1))
    # And the last fill is meaningfully below the first
    assert fills[-1] < fills[0]


def test_segmentation_buckets():
    """Hand-built per-client mark-out table -> expected segment labels."""
    df = pd.DataFrame([
        {"client_id": "BAD",   "n_trades": 100, "avg_markout_bps_5s": -0.50},
        {"client_id": "MEH",   "n_trades": 100, "avg_markout_bps_5s": 0.0},
        {"client_id": "GOOD",  "n_trades": 100, "avg_markout_bps_5s": +0.40},
        {"client_id": "EDGE",  "n_trades": 100, "avg_markout_bps_5s": +0.05},  # below benign threshold
    ])
    cfg = SegmentationConfig(horizon_sec=5.0, benign_threshold_bps=0.10, toxic_threshold_bps=0.10)
    out = classify_clients(df, cfg)
    expected = {"BAD": "toxic", "MEH": "neutral", "GOOD": "benign", "EDGE": "neutral"}
    for _, row in out.iterrows():
        assert row["segment"] == expected[row["client_id"]]


def test_segmentation_missing_horizon_raises():
    df = pd.DataFrame([
        {"client_id": "X", "n_trades": 1, "avg_markout_bps_1s": 0.0}
    ])
    with pytest.raises(KeyError):
        classify_clients(df, SegmentationConfig(horizon_sec=5.0))
