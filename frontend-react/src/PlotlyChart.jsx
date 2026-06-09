import React from "react";
import createPlotlyComponent from "react-plotly.js/factory";
import Plotly from "plotly.js-basic-dist-min";

// `plotly.js-basic-dist-min` ships scatter/bar/heatmap and is ~600KB vs ~3MB
// for full plotly. It covers everything this dashboard renders.
const Plot = createPlotlyComponent(Plotly);
export default Plot;
