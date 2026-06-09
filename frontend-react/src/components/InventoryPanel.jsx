import React from "react";
import Plot from "../PlotlyChart.jsx";
import { plotTheme, plotConfig } from "../plotTheme.js";

export default function InventoryPanel({ position }) {
  if (!position) return <div className="panel"><h2>Inventory (M EUR)</h2></div>;
  return (
    <div className="panel">
      <h2>Inventory (M EUR)</h2>
      <Plot
        style={{ width: "100%", height: 280 }}
        data={[{
          x: position.timestamps, y: position.inventory_M,
          fill: "tozeroy", type: "scatter", mode: "lines",
          line: { color: "#f59e0b", width: 1.2 },
          fillcolor: "rgba(245,158,11,0.18)",
          name: "inventory (M)",
        }]}
        layout={{ ...plotTheme, yaxis: { ...plotTheme.yaxis, title: "M EUR" }, autosize: true }}
        config={plotConfig}
        useResizeHandler
      />
    </div>
  );
}
