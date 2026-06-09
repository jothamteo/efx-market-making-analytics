# data/

Generated artefacts (plots, sample CSVs). All data in this project is **simulated**;
nothing here represents real trading activity.

## Schema (produced by `src.simulate.simulate`)

### `mids` (DataFrame indexed by timestamp)
| column | description |
|---|---|
| `mid` | mid-price at the tick (float) |

### `trades` (DataFrame, one row per fill)
| column | description |
|---|---|
| `timestamp`   | fill time |
| `pair`        | e.g. `EURUSD` |
| `client_id`   | originating client |
| `side`        | `buy` (client buys EUR from maker → maker SHORT) or `sell` (client sells EUR → maker LONG) |
| `size`        | base-ccy notional (always positive) |
| `fill_price`  | execution price |
| `mid_at_fill` | mid at the moment of the fill |
