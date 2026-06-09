import React from "react";
import { fmtDollars } from "../plotTheme.js";

function Kpi({ label, value, isPnl }) {
  const cls = isPnl ? (value >= 0 ? "kpi-value pos" : "kpi-value neg") : "kpi-value";
  const text = isPnl ? fmtDollars(value) : Number(value).toLocaleString();
  return (
    <div className="kpi">
      <div className="kpi-label">{label}</div>
      <div className={cls}>{text}</div>
    </div>
  );
}

export default function KpiRow({ summary }) {
  if (!summary) return <div className="kpis" />;
  return (
    <div className="kpis">
      <Kpi label="Trades" value={summary.n_trades} />
      <Kpi label="Realized P&L" value={summary.realized_pnl} isPnl />
      <Kpi label="Unrealized P&L" value={summary.unrealized_pnl} isPnl />
      <Kpi label="Total P&L" value={summary.total_pnl} isPnl />
    </div>
  );
}
