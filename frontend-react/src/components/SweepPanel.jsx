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
          marker: { size: 14, color: "#38bdf8" },
          textposition: "top right",
          textfont: { color: "#e2e8f0" },
        }]}
        layout={{
          ...plotTheme,
          xaxis: { ...plotTheme.xaxis, title: "inventory std-dev (M EUR)" },
          yaxis: { ...plotTheme.yaxis, title: "total P&L ($)" },
          autosize: true,
        }}
        config={plotConfig}
        useResizeHandler
      />
    </div>
  );
}
