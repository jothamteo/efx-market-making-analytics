import React from "react";
import Plot from "../PlotlyChart.jsx";
import { plotTheme, plotConfig } from "../plotTheme.js";

export default function MidPnlPanel({ position, pnl }) {
  if (!position || !pnl) return <div className="panel full"><h2>Mid + MTM P&L</h2></div>;
  return (
    <div className="panel full">
      <h2>Mid + MTM P&L</h2>
      <Plot
        style={{ width: "100%", height: 340 }}
        data={[
          { x: position.timestamps, y: position.mid, name: "mid", type: "scatter", mode: "lines",
            line: { color: "#38bdf8", width: 1.2 } },
          { x: pnl.timestamps, y: pnl.mtm, name: "MTM P&L ($)", type: "scatter", mode: "lines",
            yaxis: "y2", line: { color: "#4ade80", width: 1.5 } },
        ]}
        layout={{
          ...plotTheme,
          yaxis: { ...plotTheme.yaxis, title: "mid" },
          yaxis2: { overlaying: "y", side: "right", showgrid: false, title: "MTM P&L ($)",
                    gridcolor: "#334155" },
          legend: { orientation: "h", y: 1.12, x: 0 },
          autosize: true,
        }}
        config={plotConfig}
        useResizeHandler
      />
    </div>
  );
}
