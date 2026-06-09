# eFX Market-Making Analytics

**[Live demo →](https://quantmaverick.github.io/efx-market-making-analytics/)**

A full-stack analytics dashboard demonstrating how an electronic FX
market-maker thinks about inventory, P&L, and client flow toxicity.
Python analytics backend + browser frontend, designed as a portfolio
piece for an eFX quant-developer role.

The centrepiece metric is **mark-out** — the post-fill drift of the mid
price, signed from the maker's perspective. Mark-out cuts through
directional luck and tells you which clients are systematically picking
you off vs. trading benign flow.

> **Important:** this project runs on **simulated data only**. It does
> not connect to any live venue, does not place real orders, and the
> simulator is a deliberately simplified microstructure. Numbers in this
> repo are illustrative, not real trading performance.

![Phase 3 mark-out heatmap](data/phase3_markout.png)

---

## Why mark-out matters

A market-maker's quoted spread is supposed to compensate them for two
risks:

1. **Inventory risk** — having to hold positions and mark them to a
   moving market.
2. **Adverse selection** — informed clients trading with you only when
   the price is about to move against your resulting position.

Captured spread can mask the second risk entirely. A "profitable"
session may actually be one where the maker collected spread while
systematically losing to informed flow — they just got lucky on the
inventory direction.

Mark-out makes this explicit. For each fill, you record the mid at
`t + h` for several horizons `h` (1s, 5s, 30s, 60s) and **sign** it so
that **positive mark-out means the maker gained from the post-fill
drift**, and **negative mark-out means the maker was adversely
selected**. Averaging by client gives a robust per-counterparty
toxicity score that you can use to widen spreads, reject flow, or
re-route to a different liquidity pool.

See `METHODOLOGY.md` for the formal sign conventions and skew model.

---

## Repo layout

```
efx-market-making-analytics/
├── README.md
├── METHODOLOGY.md
├── requirements.txt
├── app.py                       FastAPI backend
├── src/                         Analytics modules (Python)
│   ├── simulate.py              GBM mid + Poisson client trades + toxicity
│   ├── analytics.py             Position, cash, realized + unrealized P&L
│   ├── markout.py               Multi-horizon mark-out by client
│   ├── skew.py                  Inventory-based linear quote skew
│   ├── segmentation.py          Toxic / neutral / benign buckets
│   └── backtest.py              Skew sweep -> P&L vs inventory variance
├── tests/                       pytest (31 tests, hand-checked)
├── scripts/                     Phase checkpoint demos (run any directly)
├── frontend/                    Vanilla JS dashboard (plotly via CDN)
├── frontend-react/              React + Vite version (component-split)
└── data/                        Checkpoint plots and schema doc
```

## How to run

### 1. Backend + vanilla JS dashboard

```bash
pip install -r requirements.txt
python3 -m uvicorn app:app --host 127.0.0.1 --port 8000
# Then open http://127.0.0.1:8000/ui/
```

### 2. React build

```bash
cd frontend-react
npm install
npm run dev          # http://localhost:5173 (proxies /api -> :8000)
```

### 3. Tests

```bash
python3 -m pytest -v
```

### 4. Phase demos (matplotlib PNGs to `data/`)

```bash
python3 scripts/phase1_demo.py      # mid + sampled trades
python3 scripts/phase2_demo.py      # inventory + MTM P&L
python3 scripts/phase3_demo.py      # mark-out heatmap
python3 scripts/phase4_demo.py      # skew curves + segmentation bar
python3 scripts/phase5_demo.py      # skew sweep trade-off
```

---

## What's modelled (and what isn't)

### Modelled
- A continuous mid-price (geometric Brownian motion, ~5 bp / minute σ).
- A Poisson stream of client trades, ~1 / second on average.
- Per-client `toxicity ∈ [-1, 1]`: trade direction probabilistically
  aligned with the next-horizon mid drift.
- A 1-pip-wide quote with linear inventory skew clamped at a cap.
- A flow-elasticity model: under skew, adverse-side arrivals
  probabilistically don't execute.
- Avg-cost realized + unrealized P&L; mark-out at multiple horizons.

### Deliberately NOT modelled (would be needed for a real desk)
- **Last-look** / hold time / reject/accept asymmetry.
- **Queue priority** / partial fills on a real order book.
- **Latency**, network jitter, and last-message-wins races.
- **Funding** for held positions (carries, cross-currency interest).
- **News-event volatility regimes** — `σ` is constant.
- **Reference price slippage** from a single venue's mid vs. composite.
- **Risk-managed inventory caps** — skew clamps, but there's no
  hard stop or unwinding policy.

Treat any P&L number here as a simulation artefact for showcasing the
analytics, not as evidence of trading edge.

---

## Selected results (seed = 42, 1-hour session, 3,626 trades)

| metric | value |
|---|---|
| Total MTM P&L (no skew) | +$500,468 |
| Peak |inventory|         | 94.9M EUR |
| Maker mark-out at 60s    | **−$49,521** ← flow is net toxic |
| Most toxic client        | HFT_A (avg −1.03 bps at 60s) |
| Most benign client       | CORP_A (avg +0.30 bps at 60s) |

The big P&L number is almost entirely a **directional accident**: the
maker accumulated 50M+ EUR of one-sided inventory and the session
drifted up. Mark-out exposes that the flow itself was adverse.

Sweeping skew aggressiveness collapses peak inventory by 20× at the
cost of most of the apparent P&L — that's the canonical "tighter
inventory, less captured spread" trade-off.

---

## Authors / license

Built as a portfolio piece by Jotham Teo. No live venue connections,
no real money. MIT-style — see project metadata for details.
