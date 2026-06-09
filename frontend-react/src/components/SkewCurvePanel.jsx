import React, { useEffect, useState } from "react";
import Plot from "../PlotlyChart.jsx";
import { getJSON } from "../api.js";
import { plotTheme, plotConfig } from "../plotTheme.js";

export default function SkewCurvePanel() {
  const [agg, setAgg] = useState(1.0);
  const [data, setData] = useState(null);

  useEffect(() => {
    getJSON(`/skew?aggressiveness_pips=${agg}&inventory_cap=5000000&half_spread_pips=0.5`)
      .then(setData)
      .catch(console.error);
  }, [agg]);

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
      {data && (
        <Plot
          style={{ width: "100%", height: 280 }}
          data={[
            { x: data.inventory_M, y: data.bid_pips_vs_mid, name: "bid",
              type: "scatter", line: { color: "#38bdf8", width: 2 } },
            { x: data.inventory_M, y: data.ask_pips_vs_mid, name: "ask",
              type: "scatter", line: { color: "#f87171", width: 2 } },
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
      )}
    </div>
  );
}
