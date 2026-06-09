export const plotTheme = {
  paper_bgcolor: "#1e293b",
  plot_bgcolor:  "#1e293b",
  font: { color: "#e2e8f0", size: 11 },
  margin: { l: 50, r: 20, t: 24, b: 36 },
  xaxis: { gridcolor: "#334155", zerolinecolor: "#475569" },
  yaxis: { gridcolor: "#334155", zerolinecolor: "#475569" },
};

export const plotConfig = { responsive: true, displaylogo: false };

export const fmtDollars = (v) => (v >= 0 ? "+$" : "-$") +
  Math.abs(v).toLocaleString("en-US", { maximumFractionDigits: 0 });

export const fmtSize = (v) => (v / 1e6).toFixed(2) + "M";

export const segClass = { toxic: "seg-toxic", neutral: "seg-neutral", benign: "seg-benign" };
