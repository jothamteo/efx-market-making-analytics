"""Phase 3 checkpoint: mark-out by client across multiple horizons."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.simulate import simulate
from src.markout import compute_markout, markout_by_client, overall_markout


HORIZONS = (1.0, 5.0, 30.0, 60.0)


def main() -> None:
    out = simulate(duration_seconds=3600, tick_ms=100, trade_rate_per_sec=1.0, seed=42)
    mids, trades = out["mids"], out["trades"]

    mo = compute_markout(trades, mids, horizons_sec=HORIZONS)
    by_client = markout_by_client(mo, horizons_sec=HORIZONS).reset_index(drop=True)
    overall = overall_markout(mo, horizons_sec=HORIZONS)

    print("=== MARK-OUT BY CLIENT (sorted: most toxic first) ===")
    cols_to_show = ["client_id", "n_trades"] + [f"avg_markout_bps_{h:g}s" for h in HORIZONS]
    print(by_client[cols_to_show].round(3).to_string(index=False))
    print()
    print("Total markout $ by client and horizon:")
    cols_dollars = ["client_id"] + [f"total_markout_{h:g}s" for h in HORIZONS]
    print(by_client[cols_dollars].round(0).to_string(index=False))
    print()
    print("=== OVERALL MAKER MARK-OUT ===")
    print(overall.round(3).T)
    print()

    # --- Heatmap: clients x horizons, avg mark-out bps -----------------------
    matrix = by_client[[f"avg_markout_bps_{h:g}s" for h in HORIZONS]].to_numpy()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    vmax = float(np.nanmax(np.abs(matrix)))
    im = ax.imshow(matrix, aspect="auto", cmap="RdYlGn", vmin=-vmax, vmax=vmax)
    ax.set_xticks(range(len(HORIZONS)))
    ax.set_xticklabels([f"{h:g}s" for h in HORIZONS])
    ax.set_yticks(range(len(by_client)))
    ax.set_yticklabels(by_client["client_id"])
    ax.set_title("Phase 3 — avg mark-out (bps) by client and horizon\n"
                 "green = maker gains (benign flow), red = adverse selection")
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            ax.text(j, i, f"{matrix[i, j]:+.2f}", ha="center", va="center",
                    color="black", fontsize=9)
    fig.colorbar(im, ax=ax, label="bps")
    fig.tight_layout()
    out_path = ROOT / "data" / "phase3_markout.png"
    fig.savefig(out_path, dpi=130)
    print(f"plot saved -> {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
