"""Phase 2 checkpoint: P&L + position from the simulated session."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.simulate import simulate
from src.analytics import per_trade_pnl, pnl_time_series, pnl_summary


def main() -> None:
    out = simulate(duration_seconds=3600, tick_ms=100, trade_rate_per_sec=1.0, seed=42)
    mids, trades = out["mids"], out["trades"]

    pt = per_trade_pnl(trades)
    ts = pnl_time_series(trades, mids, sample_freq="1s")
    summary = pnl_summary(trades, mids)

    print("=== P&L SUMMARY ===")
    for k, v in summary.items():
        if isinstance(v, float):
            print(f"  {k:18s} {v:>14.4f}")
        else:
            print(f"  {k:18s} {v}")
    print()

    print("=== PER-CLIENT P&L (realized contribution) ===")
    by_client = pt.groupby("client_id").agg(
        n=("size", "count"),
        realized=("realized_step", "sum"),
    ).round(2).sort_values("realized")
    print(by_client)
    print()

    # --- Plot stack: mid, inventory, MTM P&L ----------------------------------
    fig, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
    axes[0].plot(ts.index, ts["mid"], lw=0.6, color="#1f77b4")
    axes[0].set_ylabel("mid"); axes[0].grid(alpha=0.3)
    axes[0].set_title("Phase 2 — mid, inventory, MTM P&L (simulated EURUSD, 1h)")

    axes[1].plot(ts.index, ts["inventory"] / 1e6, lw=0.7, color="#ff7f0e")
    axes[1].axhline(0, color="k", lw=0.4)
    axes[1].set_ylabel("inventory (M EUR)"); axes[1].grid(alpha=0.3)

    axes[2].plot(ts.index, ts["mtm"], lw=0.7, color="#2ca02c")
    axes[2].axhline(0, color="k", lw=0.4)
    axes[2].set_ylabel("MTM P&L ($)"); axes[2].set_xlabel("time")
    axes[2].grid(alpha=0.3)

    fig.tight_layout()
    out_path = ROOT / "data" / "phase2_pnl.png"
    fig.savefig(out_path, dpi=130)
    print(f"plot saved -> {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
