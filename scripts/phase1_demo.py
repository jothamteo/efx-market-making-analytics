"""Phase 1 checkpoint: run the simulator, dump summary stats, save mid plot."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless save
import matplotlib.pyplot as plt

# Allow running as a script from anywhere
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.simulate import simulate, PIP


def main() -> None:
    out = simulate(duration_seconds=3600, tick_ms=100, trade_rate_per_sec=1.0, seed=42)
    mids = out["mids"]
    trades = out["trades"]

    print("=== MID SERIES ===")
    print(f"ticks      : {len(mids):,}")
    print(f"duration   : {(mids.index[-1] - mids.index[0]).total_seconds():.0f}s")
    print(f"start mid  : {mids['mid'].iloc[0]:.5f}")
    print(f"end   mid  : {mids['mid'].iloc[-1]:.5f}")
    print(f"min / max  : {mids['mid'].min():.5f} / {mids['mid'].max():.5f}")
    print(f"range (pips): {(mids['mid'].max() - mids['mid'].min()) / PIP:.1f}")
    print()
    print(mids.head())
    print()

    print("=== TRADES ===")
    print(f"n_trades   : {len(trades):,}")
    print(f"buys       : {(trades['side'] == 'buy').sum()}")
    print(f"sells      : {(trades['side'] == 'sell').sum()}")
    print()
    print("by client:")
    print(trades.groupby("client_id").agg(
        n=("size", "count"),
        avg_size=("size", "mean"),
        buy_pct=("side", lambda s: (s == "buy").mean()),
    ).round(3))
    print()
    print("first 8 trades:")
    print(trades.head(8).to_string(index=False))
    print()

    # --- Plot mid with trade markers --------------------------------------
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(mids.index, mids["mid"], lw=0.6, color="#1f77b4", label="mid")

    # Overlay a sample of trades coloured by side (down-sample to keep readable)
    sample = trades.sample(min(200, len(trades)), random_state=0).sort_values("timestamp")
    buys = sample[sample["side"] == "buy"]
    sells = sample[sample["side"] == "sell"]
    ax.scatter(buys["timestamp"],  buys["fill_price"],  s=8, color="#d62728", alpha=0.6, label="client buy")
    ax.scatter(sells["timestamp"], sells["fill_price"], s=8, color="#2ca02c", alpha=0.6, label="client sell")

    ax.set_title("Phase 1 — simulated EURUSD mid with sampled client trades")
    ax.set_xlabel("time")
    ax.set_ylabel("mid")
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()

    out_path = ROOT / "data" / "phase1_midprice.png"
    fig.savefig(out_path, dpi=130)
    print(f"plot saved -> {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
