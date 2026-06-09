# frontend-react

React + Vite version of the dashboard.

## Dev

```bash
# 1. From the project root, start the FastAPI backend on :8000
python3 -m uvicorn app:app --host 127.0.0.1 --port 8000

# 2. In this directory, start the Vite dev server
npm install
npm run dev   # opens http://localhost:5173, proxies /api -> :8000
```

## Production build

```bash
npm run build      # writes ./dist
npm run preview    # serves the built bundle on :4173
```

## Layout

```
src/
├── main.jsx                  ← React entry point
├── Dashboard.jsx             ← top-level dashboard (data fetching & layout)
├── api.js                    ← getJSON helper
├── plotTheme.js              ← dark plotly theme + formatters
├── PlotlyChart.jsx           ← thin wrapper around plotly.js-basic-dist-min
└── components/
    ├── KpiRow.jsx
    ├── MidPnlPanel.jsx
    ├── InventoryPanel.jsx
    ├── MarkoutHeatmap.jsx
    ├── SkewCurvePanel.jsx
    ├── SweepPanel.jsx
    └── ClientsTable.jsx
```

`plotly.js-basic-dist-min` is used instead of full plotly to keep the
bundle at ~430 KB gzipped (vs ~1 MB+).

See `SECURITY.md` for `npm audit` notes.
