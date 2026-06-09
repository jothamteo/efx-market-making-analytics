"""Phase 5 checkpoint: skew sweep -> P&L vs inventory variance trade-off."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.simulate import simulate, DEFAULT_HALF_SPREAD
from src.backtest import run_backtest, standard_sweep


def main() -> None:
    out = simulate(duration_seconds=3600, tick_ms=100, trade_rate_per_sec=1.0, seed=42)
    mids, trades = out["mids"], out["trades"]

    cfgs = standard_sweep(half_spread=DEFAULT_HALF_SPREAD, inventory_cap=5_000_000.0)
    results = run_backtest(trades, mids, cfgs)

    print("=== SKEW SWEEP RESULTS ===")
    cols = ["label", "aggressiveness_pips", "total_pnl", "realized_pnl",
            "unrealized_pnl", "final_inventory", "inventory_std", "max_abs_inventory"]
    pretty = results[cols].copy()
    pretty["total_pnl"] = pretty["total_pnl"].round(0)
    pretty["realized_pnl"] = pretty["realized_pnl"].round(0)
    pretty["unrealized_pnl"] = pretty["unrealized_pnl"].round(0)
    pretty["final_inventory"] = (pretty["final_inventory"] / 1e6).round(2).astype(str) + "M"
    pretty["inventory_std"] = (pretty["inventory_std"] / 1e6).round(2).astype(str) + "M"
    pretty["max_abs_inventory"] = (pretty["max_abs_inventory"] / 1e6).round(2).astype(str) + "M"
    print(pretty.to_string(index=False))
    print()

    # ---- Plot: trade-off frontier ------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))

    ax1 = axes[0]
    ax1.scatter(results["inventory_std"] / 1e6, results["total_pnl"], s=70)
    for _, row in results.iterrows():
        ax1.annotate(row["label"], (row["inventory_std"] / 1e6, row["total_pnl"]),
                     xytext=(6, 6), textcoords="offset points", fontsize=9)
    ax1.set_xlabel("inventory std-dev (M EUR)")
    ax1.set_ylabel("total P&L ($)")
    ax1.set_title("Skew trade-off: less inventory variance vs. less captured spread")
    ax1.grid(alpha=0.3)

    ax2 = axes[1]
    x = range(len(results))
    width = 0.4
    ax2.bar([i - width/2 for i in x], results["realized_pnl"], width=width,
            label="realized", color="#1f77b4")
    ax2.bar([i + width/2 for i in x], results["unrealized_pnl"], width=width,
            label="unrealized", color="#ff7f0e")
    ax2.set_xticks(list(x)); ax2.set_xticklabels(results["label"])
    ax2.axhline(0, color="k", lw=0.4)
    ax2.set_ylabel("P&L ($)")
    ax2.set_title("Realized vs unrealized split by skew setting")
    ax2.legend(); ax2.grid(alpha=0.3, axis="y")

    fig.tight_layout()
    out_path = ROOT / "data" / "phase5_skew_sweep.png"
    fig.savefig(out_path, dpi=130)
    print(f"plot saved -> {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
