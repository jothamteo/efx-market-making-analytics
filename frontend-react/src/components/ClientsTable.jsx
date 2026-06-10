import React from "react";
import { fmtDollars, fmtSize, segClass } from "../plotTheme.js";

export default function ClientsTable({ clients }) {
  if (!clients) return <div className="panel full"><h2>Client segmentation</h2></div>;
  return (
    <div className="panel full">
      <h2>Client segmentation @ {clients.horizon_sec}s horizon</h2>
      <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Client</th><th>Trades</th><th>Total size</th>
            <th>1s bps</th><th>5s bps</th><th>30s bps</th><th>60s bps</th>
            <th>Total $ 60s</th><th>Segment</th>
          </tr>
        </thead>
        <tbody>
          {clients.clients.map((c) => (
            <tr key={c.client_id}>
              <td>{c.client_id}</td>
              <td>{c.n_trades}</td>
              <td>{fmtSize(c.total_size)}</td>
              <td>{c.avg_markout_bps_1s.toFixed(3)}</td>
              <td>{c.avg_markout_bps_5s.toFixed(3)}</td>
              <td>{c.avg_markout_bps_30s.toFixed(3)}</td>
              <td>{c.avg_markout_bps_60s.toFixed(3)}</td>
              <td>{fmtDollars(c.total_markout_60s)}</td>
              <td className={segClass[c.segment]}>{c.segment.toUpperCase()}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </div>
  );
}
