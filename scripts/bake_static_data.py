"""Bake API responses into static JSON for the GitHub Pages build.

Run once before `npm run build` (the GitHub Actions workflow does this
automatically). Writes to frontend-react/public/data/*.json so Vite copies
the files verbatim into the production bundle.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.simulate import simulate, DEFAULT_HALF_SPREAD
from src.analytics import pnl_summary, pnl_time_series
from src.markout import compute_markout, markout_by_client, overall_markout, DEFAULT_HORIZONS_SEC
from src.segmentation import classify_clients, SegmentationConfig
from src.backtest import run_backtest, standard_sweep


OUT = ROOT / "frontend-react" / "public" / "data"


def coarsen(df, n_points: int = 600):
    if len(df) <= n_points:
        return df
    step = max(1, len(df) // n_points)
    return df.iloc[::step]


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, default=str))


def main() -> None:
    sim = simulate(duration_seconds=3600, tick_ms=100, trade_rate_per_sec=1.0, seed=42)
    mids, trades = sim["mids"], sim["trades"]
    markout_df = compute_markout(trades, mids)
    by_client = markout_by_client(markout_df).reset_index(drop=True)

    # /summary
    summary = pnl_summary(trades, mids)
    summary["pair"] = "EURUSD"
    summary["n_clients"] = int(trades["client_id"].nunique())
    summary["session_start"] = mids.index[0].isoformat()
    summary["session_end"] = mids.index[-1].isoformat()
    write_json(OUT / "summary.json", summary)

    # /position and /pnl share the same time grid
    ts = pnl_time_series(trades, mids, sample_freq="1s")
    ts = coarsen(ts, n_points=600)
    write_json(OUT / "position.json", {
        "timestamps": [t.isoformat() for t in ts.index],
        "inventory_M": (ts["inventory"] / 1e6).round(4).tolist(),
        "mid": ts["mid"].round(6).tolist(),
    })
    write_json(OUT / "pnl.json", {
        "timestamps": [t.isoformat() for t in ts.index],
        "mtm": ts["mtm"].round(2).tolist(),
    })

    # /markout
    write_json(OUT / "markout.json", {
        "horizons_sec": list(DEFAULT_HORIZONS_SEC),
        "by_client": by_client.round(4).to_dict(orient="records"),
        "overall": overall_markout(markout_df).round(4).to_dict(orient="records")[0],
    })

    # /clients (with default segmentation thresholds)
    seg = classify_clients(by_client, SegmentationConfig(
        horizon_sec=5.0, benign_threshold_bps=0.10, toxic_threshold_bps=0.10,
    )).reset_index(drop=True)
    write_json(OUT / "clients.json", {
        "horizon_sec": 5.0,
        "benign_threshold_bps": 0.10,
        "toxic_threshold_bps": 0.10,
        "clients": seg.round(4).to_dict(orient="records"),
    })

    # /backtest
    cfgs = standard_sweep(half_spread=DEFAULT_HALF_SPREAD, inventory_cap=5_000_000.0)
    bt = run_backtest(trades, mids, cfgs)
    write_json(OUT / "backtest.json", {
        "runs": bt.round(4).to_dict(orient="records"),
    })

    files = sorted(OUT.glob("*.json"))
    print(f"wrote {len(files)} JSON files to {OUT.relative_to(ROOT)}:")
    for f in files:
        size = f.stat().st_size
        print(f"  {f.name:20s} {size:>8,} bytes")


if __name__ == "__main__":
    main()
