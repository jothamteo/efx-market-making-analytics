// Dashboard wiring. When served from /ui by FastAPI we use a relative API
// base; when opened as a static file it falls back to localhost:8000.
const API_BASE = (location.protocol === "file:") ? "http://127.0.0.1:8000" : "";

const plotTheme = {
  paper_bgcolor: "#1e293b",
  plot_bgcolor:  "#1e293b",
  font: { color: "#e2e8f0", size: 11 },
  margin: { l: 50, r: 20, t: 24, b: 36 },
  xaxis: { gridcolor: "#334155", zerolinecolor: "#475569" },
  yaxis: { gridcolor: "#334155", zerolinecolor: "#475569" },
};

const segClass = { toxic: "seg-toxic", neutral: "seg-neutral", benign: "seg-benign" };

function fmtDollars(v) {
  const sign = v >= 0 ? "+" : "-";
  return sign + "$" + Math.abs(v).toLocaleString("en-US", { maximumFractionDigits: 0 });
}

function fmtSize(v) {
  return (v / 1e6).toFixed(2) + "M";
}

function getJSON(path) {
  return fetch(API_BASE + path).then(r => {
    if (!r.ok) throw new Error("HTTP " + r.status + " on " + path);
    return r.json();
  });
}

function setKpi(id, val, isPnl) {
  const el = document.getElementById(id);
  el.textContent = isPnl ? fmtDollars(val) : val.toLocaleString();
  if (isPnl) {
    el.classList.toggle("pos", val >= 0);
    el.classList.toggle("neg", val < 0);
  }
}

async function loadSummaryAndPnl() {
  const summary = await getJSON("/summary");
  setKpi("kpi-trades", summary.n_trades, false);
  setKpi("kpi-realized", summary.realized_pnl, true);
  setKpi("kpi-unrealized", summary.unrealized_pnl, true);
  setKpi("kpi-total", summary.total_pnl, true);

  const pos = await getJSON("/position?points=600");
  const pnl = await getJSON("/pnl?points=600");

  // Combined chart: mid (left axis) + mtm (right axis)
  Plotly.newPlot("plot-pnl", [
    {
      x: pos.timestamps, y: pos.mid,
      name: "mid", type: "scatter", mode: "lines",
      line: { color: "#38bdf8", width: 1.2 },
    },
    {
      x: pnl.timestamps, y: pnl.mtm,
      name: "MTM P&L ($)", type: "scatter", mode: "lines",
      yaxis: "y2", line: { color: "#4ade80", width: 1.5 },
    },
  ], {
    ...plotTheme,
    yaxis: { ...plotTheme.yaxis, title: "mid" },
    yaxis2: { overlaying: "y", side: "right", showgrid: false, title: "MTM P&L ($)", gridcolor: "#334155" },
    legend: { orientation: "h", y: 1.12, x: 0 },
  }, { responsive: true });

  Plotly.newPlot("plot-inv", [{
    x: pos.timestamps, y: pos.inventory_M,
    fill: "tozeroy", type: "scatter", mode: "lines",
    line: { color: "#f59e0b", width: 1.2 },
    fillcolor: "rgba(245,158,11,0.18)",
    name: "inventory (M)",
  }], { ...plotTheme, yaxis: { ...plotTheme.yaxis, title: "M EUR" } }, { responsive: true });
}

async function loadMarkout() {
  const mo = await getJSON("/markout");
  const horizons = mo.horizons_sec;
  const clients = mo.by_client.map(r => r.client_id);
  const z = mo.by_client.map(r => horizons.map(h => r[`avg_markout_bps_${h}s`]));

  const absMax = Math.max(...z.flat().map(Math.abs));
  Plotly.newPlot("plot-mo", [{
    z, x: horizons.map(h => `${h}s`), y: clients, type: "heatmap",
    colorscale: [[0, "#7f1d1d"], [0.5, "#1e293b"], [1, "#14532d"]],
    zmin: -absMax, zmax: absMax,
    text: z.map(row => row.map(v => v.toFixed(2))),
    texttemplate: "%{text}", textfont: { size: 11, color: "#f1f5f9" },
    colorbar: { title: "bps" },
  }], plotTheme, { responsive: true });
}

async function loadClientsTable() {
  const r = await getJSON("/clients?horizon_sec=5");
  const tbody = document.querySelector("#tbl-clients tbody");
  tbody.innerHTML = "";
  for (const c of r.clients) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${c.client_id}</td>
      <td>${c.n_trades}</td>
      <td>${fmtSize(c.total_size)}</td>
      <td>${c.avg_markout_bps_1s.toFixed(3)}</td>
      <td>${c.avg_markout_bps_5s.toFixed(3)}</td>
      <td>${c.avg_markout_bps_30s.toFixed(3)}</td>
      <td>${c.avg_markout_bps_60s.toFixed(3)}</td>
      <td>${fmtDollars(c.total_markout_60s)}</td>
      <td class="${segClass[c.segment]}">${c.segment.toUpperCase()}</td>
    `;
    tbody.appendChild(tr);
  }
}

async function loadSkewCurve() {
  const agg = parseFloat(document.getElementById("ctrl-agg").value || "1.0");
  const r = await getJSON(`/skew?aggressiveness_pips=${agg}&inventory_cap=5000000&half_spread_pips=0.5`);
  Plotly.newPlot("plot-skew", [
    { x: r.inventory_M, y: r.bid_pips_vs_mid, name: "bid", type: "scatter", line: { color: "#38bdf8", width: 2 } },
    { x: r.inventory_M, y: r.ask_pips_vs_mid, name: "ask", type: "scatter", line: { color: "#f87171", width: 2 } },
  ], {
    ...plotTheme,
    xaxis: { ...plotTheme.xaxis, title: "inventory (M EUR)" },
    yaxis: { ...plotTheme.yaxis, title: "quote vs. mid (pips)" },
    legend: { orientation: "h", y: 1.12, x: 0 },
  }, { responsive: true });
}

async function loadSweep() {
  const r = await getJSON("/backtest");
  const runs = r.runs;
  Plotly.newPlot("plot-sweep", [{
    x: runs.map(r => r.inventory_std / 1e6),
    y: runs.map(r => r.total_pnl),
    text: runs.map(r => r.label),
    mode: "markers+text",
    type: "scatter",
    marker: { size: 14, color: "#38bdf8" },
    textposition: "top right",
    textfont: { color: "#e2e8f0" },
  }], {
    ...plotTheme,
    xaxis: { ...plotTheme.xaxis, title: "inventory std-dev (M EUR)" },
    yaxis: { ...plotTheme.yaxis, title: "total P&L ($)" },
  }, { responsive: true });
}

document.getElementById("ctrl-agg").addEventListener("change", loadSkewCurve);

(async function init() {
  try {
    await Promise.all([loadSummaryAndPnl(), loadMarkout(), loadClientsTable(), loadSkewCurve(), loadSweep()]);
  } catch (e) {
    console.error(e);
    document.body.insertAdjacentHTML("afterbegin",
      `<div style="background:#7f1d1d;padding:8px 12px;border-radius:6px;margin-bottom:8px">Failed to load: ${e.message}</div>`);
  }
})();
