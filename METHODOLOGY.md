# METHODOLOGY

Formal definitions used across the project. Sign conventions are the
single most important correctness property here and are unit-tested in
`tests/`.

---

## 1. Sign conventions

The maker quotes a two-sided market around `mid(t)`. A client either:

- crosses the maker's **ask** (a "client BUY"), or
- crosses the maker's **bid** (a "client SELL").

We always describe trades from the **client's** side and account for
the maker's exposure as a derived signed quantity.

| event | client direction | maker direction | fills at | maker delta-qty | maker cash flow |
|---|---|---|---|---|---|
| client BUY  | buys EUR | delivers EUR (SHORT) | ask = mid + half_spread | `−size` | `+size · fill_price` |
| client SELL | sells EUR | receives EUR (LONG)  | bid = mid − half_spread | `+size` | `−size · fill_price` |

Equivalently, with `client_side_sign = +1 for buy, −1 for sell`:

```
maker_delta_qty(t)   = −client_side_sign · size
maker_cash_flow(t)   = +client_side_sign · size · fill_price
```

Cumulative inventory and cash are simple cumulative sums of those
quantities.

---

## 2. P&L decomposition

### Mark-to-market (MTM)
```
mtm(t) = cash(t) + inventory(t) · mid(t)
```
This is the "what is the maker worth if they unwound at the current
mid" number. It is path-independent at the terminal point and exactly
reconciles with realized + unrealized.

### Avg-cost realized / unrealized
Per fill, we track a signed inventory and the volume-weighted average
entry price (`avg`) of the open position.

- If the fill **adds** to inventory (same sign), `avg` is updated via
  the standard VWAP formula and no P&L is realized.
- If the fill **closes** part of the position, the closed portion
  realizes
  ```
  realized += (fill_price − avg) · qty_closed · sign(inventory_before)
  ```
- If the fill **flips** the position past zero, the closing portion
  realizes per the rule above and the leftover opens a new position
  at the fill price (new `avg`).

Unrealized at any time is `inventory · (mid − avg)`. By construction,
`realized + unrealized` equals MTM at every point along the path.

The 7 tests in `tests/test_analytics.py` verify a hand-checked
3-trade example:

| trade | client side | size | fill | mid | inv after | realized step |
|---|---|---|---|---|---|---|
| 1 | sell | 1,000,000 | 1.08495 | 1.08500 | +1,000,000 | 0 |
| 2 | buy  |   500,000 | 1.08515 | 1.08510 |   +500,000 | +$100 |
| 3 | buy  |   800,000 | 1.08560 | 1.08555 |   −300,000 | +$325 |

Final realized = +$425, unrealized = +$15, total = +$440. Independently
verified via the cash-plus-inventory-MTM identity.

---

## 3. Mark-out

For each fill at time `t` with mid `M_t` and a horizon `h`:

```
drift(h)            = mid(t + h) − mid(t)
maker_position_sign = −client_side_sign           ; +1 if maker is LONG
                                                   ; −1 if maker is SHORT
markout_$(h)        = maker_position_sign · drift(h) · size
markout_bps(h)      = maker_position_sign · drift(h) · 1e4 / mid(t)
```

So **positive** mark-out means the mid moved in the direction that
favoured the maker's resulting position (good); **negative** means
the maker was adversely selected (bad).

The "next mid" at `t + h` is taken as the **last available mid at or
before `t + h`** via right-side `searchsorted`. If `t + h` exceeds the
mid series, the final mid is used (this lets you compute mark-out for
near-end-of-session fills without dropping them).

### Aggregations
- `markout_by_client`: average bps and total dollars per
  `(client, horizon)`. Sorted ascending by the shortest horizon
  (most toxic first).
- `overall_markout`: a single-row aggregate across the book.

### Tests
The 7 mark-out tests in `tests/test_markout.py` build a deterministic
1-pip-per-second mid path and verify both signs and magnitudes:

| fill | client | size | t+1s | t+5s | t+30s | t+60s |
|---|---|---|---|---|---|---|
| client BUY  1M | maker SHORT | +1 pip → mark-out **−$100** | **−$200** | **−$300** | **−$400** |
| client SELL 1M | maker LONG  | +1 pip → mark-out **+$100** | **+$200** | **+$300** | **+$400** |

---

## 4. Inventory-based skew

```
skew(I) = −aggressiveness · clip(I / inventory_cap, −1, +1)
bid(I)  = mid + skew(I) − half_spread
ask(I)  = mid + skew(I) + half_spread
```

Interpretation:

- LONG inventory ⇒ `skew < 0` ⇒ **both** bid and ask shift down.
  The **ask** becomes cheaper (more attractive to client BUYers, which
  flatten the long). The **bid** becomes less attractive to client
  SELLers (which would grow the long).
- SHORT inventory is the mirror image.

Clients are **probabilistically gated** on the unfavourable side. For a
maker who is LONG, the unfavourable side is client SELL (it would grow
the long). The execution probability for an unfavourable arrival is:

```
p_execute_unfavourable = max(0, 1 − fill_sensitivity · |skew| / half_spread)
p_execute_favourable   = 1
```

When `aggressiveness = 0`, `skew = 0` for all inventory and the gate is
inert — every arrival executes (recovering the Phase 1–3 behaviour).
Setting `fill_sensitivity = 0.5` means at one half-spread of skew, the
adverse side has a 50% drop rate.

The 10 skew + segmentation tests in `tests/test_skew.py` verify:

- skew direction (long → quotes down, short → quotes up, zero → zero),
- the cap clamp,
- bid/ask symmetry around the skewed reference,
- fill prices respect the skewed quote when aggressiveness > half_spread,
- monotone fill-price degradation as inventory accumulates,
- and the segmentation buckets at threshold boundaries.

---

## 5. Segmentation

Given a reference horizon `h*` (default 5s) and symmetric thresholds:

```
toxic   : avg_markout_bps_{h*} < −toxic_threshold_bps
benign  : avg_markout_bps_{h*} > +benign_threshold_bps
neutral : otherwise
```

The defaults (±0.10 bps at 5s) correctly classify the planted
populations in `default_clients()` — HFTs as toxic, CORPs as benign,
RETAIL as neutral.

---

## 6. Backtest

The harness in `src/backtest.py` re-plays the **same** trade tape
under each named skew configuration. For each config it reports:

- realized / unrealized / total P&L
- terminal inventory, inventory std-dev over the session, peak |inventory|

The arrival sequence (timestamps, client_id, intended side) is held
constant across configs; only the fills and the execution gate
change. This isolates the effect of the skew without conflating it
with re-sampled noise.

### Caveat
A more realistic backtest would let skew also influence which clients
*arrive* (e.g. attracting more flow on the favourable side, not just
filtering more on the unfavourable side). The current model captures
the direction of the trade-off correctly but is a single-sided
approximation.

---

## 7. What this project is **not**

- It is not connected to any live venue.
- It does not execute orders.
- The numbers are simulation artefacts. They illustrate the analytics,
  not real trading performance.
- The microstructure is deliberately simplified (no last-look, no
  queue priority, no latency, constant volatility).
- "Real" eFX makers would also model funding, internalisation, hedging
  policy, and cross-venue arbitrage — all out of scope here.
