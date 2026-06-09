"""FastAPI backend exposing the analytics modules to the dashboard.

A simulated session is generated once at startup and cached. Endpoints
return JSON suitable for direct rendering with plotly.js. All values are
re-derivable from the cached `mids` + `trades` DataFrames — no hidden
state is persisted.

Endpoints:
  GET /health
  GET /summary    -- session + P&L stats
  GET /position   -- inventory time series (M EUR)
  GET /pnl        -- MTM P&L time series (USD)
  GET /markout    -- per-client mark-out (bps and USD)
  GET /clients    -- per-client segmentation with mark-out columns
  GET /skew       -- bid/ask vs inventory at the given config
  GET /backtest   -- standard skew sweep results
"""

from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import numpy as np
import pandas as pd

from src.simulate import simulate, DEFAULT_HALF_SPREAD, PIP
from src.analytics import pnl_summary, pnl_time_series, compute_inventory_and_cash
from src.markout import compute_markout, markout_by_client, overall_markout, DEFAULT_HORIZONS_SEC
from src.skew import SkewConfig, quotes
from src.segmentation import classify_clients, SegmentationConfig
from src.backtest import run_backtest, standard_sweep


# --- Session state ------------------------------------------------------------

class Session:
    """Holds the simulated tape and derived analytics, computed once."""

    def __init__(self) -> None:
        out = simulate(duration_seconds=3600, tick_ms=100, trade_rate_per_sec=1.0, seed=42)
        self.mids: pd.DataFrame = out["mids"]
        self.trades: pd.DataFrame = out["trades"]
        self.markout: pd.DataFrame = compute_markout(self.trades, self.mids)
        self.by_client: pd.DataFrame = markout_by_client(self.markout).reset_index(drop=True)


SESSION = Session()
app = FastAPI(title="eFX Market-Making Analytics", version="0.1.0")

# CORS — the frontend may be served from a different origin during dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _coarsen(df: pd.DataFrame, n_points: int = 600) -> pd.DataFrame:
    """Downsample a time-indexed DataFrame to roughly n_points rows for the UI."""
    if len(df) <= n_points:
        return df
    step = max(1, len(df) // n_points)
    return df.iloc[::step]


def _series_to_records(s: pd.Series, key: str) -> list[dict]:
    return [{"t": ts.isoformat(), key: float(v)} for ts, v in s.items()]


# --- Endpoints ---------------------------------------------------------------


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/summary")
def summary() -> dict:
    s = pnl_summary(SESSION.trades, SESSION.mids)
    return {
        **{k: (float(v) if isinstance(v, (np.floating, np.integer)) else v) for k, v in s.items()},
        "pair": str(SESSION.trades["pair"].iloc[0]) if len(SESSION.trades) else "EURUSD",
        "n_clients": int(SESSION.trades["client_id"].nunique()),
        "session_start": SESSION.mids.index[0].isoformat(),
        "session_end":   SESSION.mids.index[-1].isoformat(),
    }


@app.get("/position")
def position(points: int = Query(600, ge=50, le=5000)) -> dict:
    ts = pnl_time_series(SESSION.trades, SESSION.mids, sample_freq="1s")
    ts = _coarsen(ts, n_points=points)
    return {
        "timestamps": [t.isoformat() for t in ts.index],
        "inventory_M": (ts["inventory"] / 1e6).round(4).tolist(),
        "mid": ts["mid"].round(6).tolist(),
    }


@app.get("/pnl")
def pnl(points: int = Query(600, ge=50, le=5000)) -> dict:
    ts = pnl_time_series(SESSION.trades, SESSION.mids, sample_freq="1s")
    ts = _coarsen(ts, n_points=points)
    return {
        "timestamps": [t.isoformat() for t in ts.index],
        "mtm": ts["mtm"].round(2).tolist(),
    }


@app.get("/markout")
def markout() -> dict:
    return {
        "horizons_sec": list(DEFAULT_HORIZONS_SEC),
        "by_client": SESSION.by_client.round(4).to_dict(orient="records"),
        "overall": overall_markout(SESSION.markout).round(4).to_dict(orient="records")[0],
    }


@app.get("/clients")
def clients(
    horizon_sec: float = Query(5.0, gt=0.0, le=600.0),
    benign_threshold_bps: float = Query(0.10, ge=0.0),
    toxic_threshold_bps: float  = Query(0.10, ge=0.0),
) -> dict:
    # Re-derive per-client with the chosen reference horizon if needed
    if horizon_sec not in DEFAULT_HORIZONS_SEC:
        by_client = markout_by_client(SESSION.markout, horizons_sec=DEFAULT_HORIZONS_SEC + (horizon_sec,))
    else:
        by_client = SESSION.by_client
    cfg = SegmentationConfig(
        horizon_sec=horizon_sec,
        benign_threshold_bps=benign_threshold_bps,
        toxic_threshold_bps=toxic_threshold_bps,
    )
    seg = classify_clients(by_client, cfg).reset_index(drop=True)
    return {
        "horizon_sec": horizon_sec,
        "benign_threshold_bps": benign_threshold_bps,
        "toxic_threshold_bps": toxic_threshold_bps,
        "clients": seg.round(4).to_dict(orient="records"),
    }


@app.get("/skew")
def skew(
    aggressiveness_pips: float = Query(0.5, ge=0.0, le=10.0),
    inventory_cap: float = Query(5_000_000.0, gt=0.0),
    half_spread_pips: float = Query(0.5, gt=0.0),
    mid: float = Query(1.0850, gt=0.0),
    n_points: int = Query(120, ge=20, le=1000),
) -> dict:
    cfg = SkewConfig(
        aggressiveness=aggressiveness_pips * PIP,
        inventory_cap=inventory_cap,
        half_spread=half_spread_pips * PIP,
    )
    inv_axis = np.linspace(-1.5 * inventory_cap, 1.5 * inventory_cap, n_points)
    bid, ask = quotes(mid, inv_axis, cfg)
    return {
        "mid": mid,
        "inventory_M": (inv_axis / 1e6).round(4).tolist(),
        "bid_pips_vs_mid": ((bid - mid) / PIP).round(4).tolist(),
        "ask_pips_vs_mid": ((ask - mid) / PIP).round(4).tolist(),
        "aggressiveness_pips": aggressiveness_pips,
        "inventory_cap": inventory_cap,
    }


@app.get("/backtest")
def backtest() -> dict:
    cfgs = standard_sweep(half_spread=DEFAULT_HALF_SPREAD, inventory_cap=5_000_000.0)
    df = run_backtest(SESSION.trades, SESSION.mids, cfgs)
    return {"runs": df.round(4).to_dict(orient="records")}


# --- Static frontend (Phase 7) ------------------------------------------------
# Serve the vanilla-JS dashboard if the directory exists. This lets us
# point the browser at the same origin as the API and avoid CORS in dev.
import os
_FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "frontend")
if os.path.isdir(_FRONTEND_DIR):
    app.mount("/ui", StaticFiles(directory=_FRONTEND_DIR, html=True), name="ui")
