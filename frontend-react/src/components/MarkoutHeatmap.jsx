import React from "react";
import Plot from "../PlotlyChart.jsx";
import { plotTheme, plotConfig } from "../plotTheme.js";

export default function MarkoutHeatmap({ markout }) {
  if (!markout) return <div className="panel"><h2>Mark-out heatmap</h2></div>;
  const horizons = markout.horizons_sec;
  const clients = markout.by_client.map(r => r.client_id);
  const z = markout.by_client.map(r => horizons.map(h => r[`avg_markout_bps_${h}s`]));
  const absMax = Math.max(...z.flat().map(Math.abs));
  const text = z.map(row => row.map(v => v.toFixed(2)));

  return (
    <div className="panel">
      <h2>Mark-out heatmap (avg bps, clients × horizons)</h2>
      <Plot
        style={{ width: "100%", height: 280 }}
        data={[{
          z, x: horizons.map(h => `${h}s`), y: clients, type: "heatmap",
          colorscale: [[0, "#7f1d1d"], [0.5, "#1e293b"], [1, "#14532d"]],
          zmin: -absMax, zmax: absMax,
          text, texttemplate: "%{text}",
          textfont: { size: 11, color: "#f1f5f9" },
          colorbar: { title: "bps" },
        }]}
        layout={{
          ...plotTheme,
          xaxis: { ...plotTheme.xaxis, type: "category", title: "horizon" },
          yaxis: { ...plotTheme.yaxis, type: "category" },
          margin: { l: 60, r: 20, t: 24, b: 40 },
          autosize: true,
        }}
        config={plotConfig}
        useResizeHandler
      />
    </div>
  );
}
