// During `npm run dev`, Vite proxies /api -> http://127.0.0.1:8000.
// In production builds you would set VITE_API_BASE.
const BASE = import.meta.env.VITE_API_BASE ?? "/api";

export async function getJSON(path) {
  const r = await fetch(BASE + path);
  if (!r.ok) throw new Error(`HTTP ${r.status} on ${path}`);
  return r.json();
}
