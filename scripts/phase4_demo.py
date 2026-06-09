"""Phase 4 checkpoint: skewed quotes + client segmentation."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.simulate import simulate, PIP
from src.markout import compute_markout, markout_by_client
from src.skew import SkewConfig, quote_skew, quotes
from src.segmentation import SegmentationConfig, classify_clients


def main() -> None:
    # ---- (1) Show skewed quotes across an inventory range ------------------
    cfg = SkewConfig(aggressiveness=1.0 * PIP, inventory_cap=5_000_000.0, half_spread=0.5 * PIP)
    inv_axis = np.linspace(-7_500_000, 7_500_000, 200)
    bids, asks = quotes(1.0850, inv_axis, cfg)

    print("=== SKEW DEMO (mid = 1.0850) ===")
    print("inventory shown in M EUR, prices in pips offset from mid:")
    for inv in [-6_000_000, -3_000_000, 0, 3_000_000, 6_000_000]:
        b, a = quotes(1.0850, inv, cfg)
        print(f"  inv {inv/1e6:+5.1f}M  |  skew {quote_skew(inv, cfg)/PIP:+.2f} pips"
              f"  |  bid {(b - 1.0850)/PIP:+.2f} pips  |  ask {(a - 1.0850)/PIP:+.2f} pips")
    print()

    # ---- (2) Run the simulator and segment its clients ---------------------
    out = simulate(duration_seconds=3600, tick_ms=100, trade_rate_per_sec=1.0, seed=42)
    mids, trades = out["mids"], out["trades"]
    mo = compute_markout(trades, mids)
    by_client = markout_by_client(mo).reset_index(drop=True)
    seg = classify_clients(by_client, SegmentationConfig(horizon_sec=5.0,
                                                        benign_threshold_bps=0.10,
                                                        toxic_threshold_bps=0.10))

    print("=== CLIENT SEGMENTATION (5s mark-out, +/- 0.10 bps thresholds) ===")
    cols = ["client_id", "n_trades", "avg_markout_bps_1s", "avg_markout_bps_5s",
            "avg_markout_bps_30s", "avg_markout_bps_60s", "segment"]
    print(seg[cols].round(3).to_string(index=False))
    print()
    print("segment counts:", seg["segment"].value_counts().to_dict())

    # ---- (3) Plot: skewed quote curve + bar of avg mark-out by client ------
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    ax1 = axes[0]
    ax1.plot(inv_axis / 1e6, (bids - 1.0850) / PIP, label="bid", color="#1f77b4")
    ax1.plot(inv_axis / 1e6, (asks - 1.0850) / PIP, label="ask", color="#d62728")
    ax1.axhline(0, color="k", lw=0.4)
    ax1.axvline(0, color="k", lw=0.4)
    ax1.set_xlabel("inventory (M EUR)")
    ax1.set_ylabel("quote vs. mid (pips)")
    ax1.set_title("Skewed quotes (1 pip max skew, 5M cap)")
    ax1.legend(); ax1.grid(alpha=0.3)

    ax2 = axes[1]
    seg_color = {"toxic": "#d62728", "neutral": "#bbbbbb", "benign": "#2ca02c"}
    colors = [seg_color[s] for s in seg["segment"]]
    ax2.barh(seg["client_id"], seg["avg_markout_bps_5s"], color=colors)
    ax2.axvline(0, color="k", lw=0.4)
    ax2.set_xlabel("avg mark-out @ 5s (bps)")
    ax2.set_title("Client segmentation (red=toxic, grey=neutral, green=benign)")
    ax2.grid(alpha=0.3, axis="x")

    fig.tight_layout()
    out_path = ROOT / "data" / "phase4_skew_segmentation.png"
    fig.savefig(out_path, dpi=130)
    print(f"plot saved -> {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
