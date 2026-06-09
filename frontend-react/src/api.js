// In dev (`npm run dev`), Vite proxies /api -> http://127.0.0.1:8000.
// In production builds (GitHub Pages, npm run build), STATIC=true and we
// read pre-baked JSON files from public/data/ instead.
const STATIC = import.meta.env.PROD || import.meta.env.VITE_STATIC === "true";
const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";

const STATIC_FILE = {
  "/summary":  "summary",
  "/position": "position",
  "/pnl":      "pnl",
  "/markout":  "markout",
  "/clients":  "clients",
  "/backtest": "backtest",
};

export async function getJSON(path) {
  let url;
  if (STATIC) {
    const cleanPath = path.split("?")[0];
    const file = STATIC_FILE[cleanPath];
    if (!file) throw new Error(`No static mapping for ${path}`);
    url = `${import.meta.env.BASE_URL}data/${file}.json`;
  } else {
    url = API_BASE + path;
  }
  const r = await fetch(url);
  if (!r.ok) throw new Error(`HTTP ${r.status} on ${path}`);
  return r.json();
}
