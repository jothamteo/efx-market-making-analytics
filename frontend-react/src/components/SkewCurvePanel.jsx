import React, { useMemo, useState } from "react";
import Plot from "../PlotlyChart.jsx";
import { plotTheme, plotConfig } from "../plotTheme.js";

// Default config matches src/skew.py defaults and src/simulate.py PIP.
const MID = 1.0850;
const HALF_SPREAD_PIPS = 0.5;
const INV_CAP = 5_000_000;
const N = 120;

// Linear skew (pips): -aggressiveness * clip(inv / cap, -1, +1).
// bid/ask are returned as pips OFFSET from mid for direct plotting.
function buildCurve(aggPips) {
  const xs = new Array(N), bids = new Array(N), asks = new Array(N);
  const min = -1.5 * INV_CAP, max = +1.5 * INV_CAP;
  for (let i = 0; i < N; i++) {
    const inv = min + (max - min) * (i / (N - 1));
    const norm = Math.max(-1, Math.min(1, inv / INV_CAP));
    const skewPips = -aggPips * norm;
    xs[i] = inv / 1e6;
    bids[i] = skewPips - HALF_SPREAD_PIPS;
    asks[i] = skewPips + HALF_SPREAD_PIPS;
  }
  return { xs, bids, asks };
}

export default function SkewCurvePanel() {
  const [agg, setAgg] = useState(1.0);
  const { xs, bids, asks } = useMemo(() => buildCurve(agg), [agg]);

  return (
    <div className="panel">
      <h2 style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span>Skewed quote curve</span>
        <span className="controls">
          <label>aggressiveness (pips)</label>
          <input type="number" step="0.1" min="0" max="5" value={agg}
                 onChange={(e) => setAgg(parseFloat(e.target.value || "0"))} />
        </span>
      </h2>
      <Plot
        style={{ width: "100%", height: 280 }}
        data={[
          { x: xs, y: bids, name: "bid", type: "scatter",
            line: { color: "#38bdf8", width: 2 } },
          { x: xs, y: asks, name: "ask", type: "scatter",
            line: { color: "#f87171", width: 2 } },
        ]}
        layout={{
          ...plotTheme,
          xaxis: { ...plotTheme.xaxis, title: "inventory (M EUR)" },
          yaxis: { ...plotTheme.yaxis, title: "quote vs. mid (pips)" },
          legend: { orientation: "h", y: 1.12, x: 0 },
          autosize: true,
        }}
        config={plotConfig}
        useResizeHandler
      />
    </div>
  );
}
