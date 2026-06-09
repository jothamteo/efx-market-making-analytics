"""
Simulator for FX mid-price walk and client trade flow.

Generates:
  - A high-frequency mid-price time series (GBM random walk with realistic vol).
  - A stream of client trades arriving as a Poisson process, where each client
    has a 'toxicity' score in [-1, 1] that biases trade direction toward (or
    against) the near-term future mid drift.

Sign conventions (consistent across the whole project):
  - Client BUY  -> client buys EUR from the maker -> maker is SHORT EUR.
  - Client SELL -> client sells EUR to the maker -> maker is LONG EUR.
  - Client BUY fills at  mid + half_spread (lifts the maker's ask).
  - Client SELL fills at mid - half_spread (hits the maker's bid).

This is simulated data only. The microstructure is deliberately simplified
(no last-look, no queue priority, no latency) — see METHODOLOGY.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


# --- Defaults for the canonical EURUSD example -------------------------------

PIP = 1e-4                            # one pip on a 4-decimal pair
DEFAULT_PAIR = "EURUSD"
DEFAULT_MID = 1.0850                  # starting mid
DEFAULT_HALF_SPREAD = 0.5 * PIP       # 1 pip wide market


@dataclass
class ClientProfile:
    """A simulated client.

    Attributes
    ----------
    client_id : str
        Stable identifier used in trade rows and downstream aggregations.
    toxicity : float
        In [-1, 1]. Positive => informed flow whose direction tends to align
        with the next-horizon mid drift (adverse selection for the maker).
        Zero => random side. Negative => mildly contrarian / benign.
    avg_size, size_std : float
        Notional size in base ccy units; sampled from a clipped normal.
    """
    client_id: str
    toxicity: float
    avg_size: float = 1_000_000.0
    size_std: float = 300_000.0


def simulate_mid_series(
    *,
    duration_seconds: int = 3600,
    tick_ms: int = 100,
    start_mid: float = DEFAULT_MID,
    vol_per_minute_bp: float = 5.0,
    seed: Optional[int] = None,
) -> pd.DataFrame:
    """Geometric Brownian motion on the mid price.

    Parameters
    ----------
    duration_seconds : int
        Length of the simulated session.
    tick_ms : int
        Mid-price grid resolution. 100ms is fine-grained enough for
        sub-second mark-out horizons without exploding memory.
    vol_per_minute_bp : float
        1-sigma move per minute in basis points. ~5 bp is realistic for
        EURUSD intraday outside of news events.
    seed : int or None
        Reproducibility.

    Returns
    -------
    pd.DataFrame
        Indexed by timestamp with a single 'mid' column.
    """
    rng = np.random.default_rng(seed)
    n_ticks = duration_seconds * 1000 // tick_ms
    # Convert per-minute vol to per-tick vol via sqrt-of-time scaling
    dt_minutes = tick_ms / 1000.0 / 60.0
    sigma_per_tick = (vol_per_minute_bp / 10_000.0) * np.sqrt(dt_minutes)

    log_returns = rng.normal(0.0, sigma_per_tick, n_ticks)
    log_returns[0] = 0.0
    mid = start_mid * np.exp(np.cumsum(log_returns))

    ts = pd.date_range("2026-01-01 09:00:00", periods=n_ticks, freq=f"{tick_ms}ms")
    return pd.DataFrame({"mid": mid}, index=ts)


def simulate_trades(
    mids: pd.DataFrame,
    clients: list[ClientProfile],
    *,
    trade_rate_per_sec: float = 1.0,
    half_spread: float = DEFAULT_HALF_SPREAD,
    pair: str = DEFAULT_PAIR,
    toxicity_horizon_sec: float = 5.0,
    seed: Optional[int] = None,
) -> pd.DataFrame:
    """Generate a Poisson stream of client trades over the mid window.

    Toxicity model: at each trade time t, look at the mid drift over the
    next `toxicity_horizon_sec`. For a client with toxicity tau >= 0, the
    probability the trade side is "aligned with the future drift" is
    0.5 + 0.5 * tau. tau = 1 => always aligned; tau = 0 => random side.
    Negative tau is treated as mild anti-alignment.
    """
    if not clients:
        raise ValueError("clients must be non-empty")

    rng = np.random.default_rng(seed)
    ts = mids.index
    n_ticks = len(ts)
    tick_ms = (ts[1] - ts[0]).total_seconds() * 1000.0
    total_secs = (ts[-1] - ts[0]).total_seconds()

    n_trades = rng.poisson(trade_rate_per_sec * total_secs)
    arrival_idx = np.sort(rng.integers(0, n_ticks, size=n_trades))
    horizon_ticks = max(1, int(toxicity_horizon_sec * 1000.0 / tick_ms))

    client_arr = np.array(clients, dtype=object)
    client_pick = rng.integers(0, len(clients), size=n_trades)
    mid_values = mids["mid"].values

    rows: list[dict] = []
    for i, idx in enumerate(arrival_idx):
        client: ClientProfile = client_arr[client_pick[i]]

        # Future drift the client may "anticipate"
        future_idx = min(int(idx) + horizon_ticks, n_ticks - 1)
        future_drift = mid_values[future_idx] - mid_values[idx]

        # Side selection given toxicity
        tau = float(client.toxicity)
        if future_drift == 0.0 or tau == 0.0:
            side = "buy" if rng.random() < 0.5 else "sell"
        else:
            # tau > 0 -> p_aligned in (0.5, 1.0]; tau < 0 -> p_aligned in [0.0, 0.5)
            p_aligned = 0.5 + 0.5 * tau
            informed_side = "buy" if future_drift > 0 else "sell"
            opposite = "sell" if informed_side == "buy" else "buy"
            side = informed_side if rng.random() < p_aligned else opposite

        # Size: clipped normal, never below 10k notional
        size = float(max(10_000.0, rng.normal(client.avg_size, client.size_std)))
        mid_at_fill = float(mid_values[idx])
        fill_price = (
            mid_at_fill + half_spread if side == "buy" else mid_at_fill - half_spread
        )

        rows.append({
            "timestamp": ts[idx],
            "pair": pair,
            "client_id": client.client_id,
            "side": side,
            "size": size,
            "fill_price": fill_price,
            "mid_at_fill": mid_at_fill,
        })

    return pd.DataFrame(rows)


def default_clients() -> list[ClientProfile]:
    """A demonstration set spanning the toxicity spectrum."""
    return [
        ClientProfile("HFT_A",  toxicity=0.70, avg_size=500_000,   size_std=150_000),
        ClientProfile("HFT_B",  toxicity=0.45, avg_size=750_000,   size_std=200_000),
        ClientProfile("RETAIL", toxicity=0.00, avg_size=200_000,   size_std=80_000),
        ClientProfile("CORP_A", toxicity=-0.20, avg_size=2_000_000, size_std=500_000),
        ClientProfile("CORP_B", toxicity=-0.10, avg_size=1_500_000, size_std=400_000),
    ]


def simulate(
    *,
    duration_seconds: int = 3600,
    tick_ms: int = 100,
    trade_rate_per_sec: float = 1.0,
    clients: Optional[list[ClientProfile]] = None,
    seed: Optional[int] = 42,
) -> dict:
    """End-to-end convenience wrapper.

    Returns
    -------
    dict
        {'mids': DataFrame indexed by ts, 'trades': DataFrame of fills}.
    """
    mids = simulate_mid_series(
        duration_seconds=duration_seconds,
        tick_ms=tick_ms,
        seed=seed,
    )
    trades = simulate_trades(
        mids,
        clients if clients is not None else default_clients(),
        trade_rate_per_sec=trade_rate_per_sec,
        seed=(seed + 1) if seed is not None else None,
    )
    return {"mids": mids, "trades": trades}
