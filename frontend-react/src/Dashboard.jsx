import React, { useEffect, useState } from "react";
import { getJSON } from "./api.js";
import KpiRow from "./components/KpiRow.jsx";
import MidPnlPanel from "./components/MidPnlPanel.jsx";
import InventoryPanel from "./components/InventoryPanel.jsx";
import MarkoutHeatmap from "./components/MarkoutHeatmap.jsx";
import SkewCurvePanel from "./components/SkewCurvePanel.jsx";
import SweepPanel from "./components/SweepPanel.jsx";
import ClientsTable from "./components/ClientsTable.jsx";

export default function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [position, setPosition] = useState(null);
  const [pnl, setPnl] = useState(null);
  const [markout, setMarkout] = useState(null);
  const [clients, setClients] = useState(null);
  const [sweep, setSweep] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const [s, p, l, m, c, b] = await Promise.all([
          getJSON("/summary"),
          getJSON("/position?points=600"),
          getJSON("/pnl?points=600"),
          getJSON("/markout"),
          getJSON("/clients?horizon_sec=5"),
          getJSON("/backtest"),
        ]);
        setSummary(s); setPosition(p); setPnl(l);
        setMarkout(m); setClients(c); setSweep(b);
      } catch (e) {
        setError(e.message);
      }
    })();
  }, []);

  return (
    <>
      <h1>eFX Market-Making Analytics</h1>
      <div className="subtitle">
        React build • simulated EURUSD session • mark-out signed from the maker's perspective
      </div>
      {error && <div className="error-banner">Failed to load: {error}</div>}
      <KpiRow summary={summary} />
      <div className="grid">
        <MidPnlPanel position={position} pnl={pnl} />
        <InventoryPanel position={position} />
        <MarkoutHeatmap markout={markout} />
        <SkewCurvePanel />
        <SweepPanel sweep={sweep} />
        <ClientsTable clients={clients} />
      </div>
    </>
  );
}
