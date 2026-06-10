import React from "react";
import Plot from "../PlotlyChart.jsx";
import { plotTheme, plotConfig } from "../plotTheme.js";

export default function SweepPanel({ sweep }) {
  if (!sweep) return <div className="panel"><h2>Skew sweep</h2></div>;
  return (
    <div className="panel">
      <h2>Skew sweep (P&L vs inventory std-dev)</h2>
      <Plot
        style={{ width: "100%", height: 280 }}
        data={[{
          x: sweep.runs.map(r => r.inventory_std / 1e6),
          y: sweep.runs.map(r => r.total_pnl),
          text: sweep.runs.map(r => r.label),
          mode: "markers+text",
          type: "scatter",
          marker: { size: 12, color: "#38bdf8" },
          // Stagger label positions so overlapping points stay legible on narrow screens
          textposition: sweep.runs.map((_, i) =>
            ["top center", "bottom right", "top right", "bottom center", "top left"][i % 5]),
          textfont: { color: "#e2e8f0", size: 11 },
          cliponaxis: false,
        }]}
        layout={{
          ...plotTheme,
          xaxis: { ...plotTheme.xaxis, title: "inventory std-dev (M EUR)" },
          yaxis: { ...plotTheme.yaxis, title: "total P&L ($)" },
          margin: { l: 60, r: 30, t: 30, b: 44 },
          autosize: true,
        }}
        config={plotConfig}
        useResizeHandler
      />
    </div>
  );
}
