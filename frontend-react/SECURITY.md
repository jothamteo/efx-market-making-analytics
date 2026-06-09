# frontend-react / SECURITY notes

## npm audit posture (last reviewed 2026-06-10)

- **Production deps:** 0 vulnerabilities (`npm audit --omit=dev`).
- **Dev deps:** 2 moderate findings, both via `esbuild <= 0.24.2`
  ([GHSA-67mh-4wv8-2f99](https://github.com/advisories/GHSA-67mh-4wv8-2f99)).
  The advisory only affects the LOCAL dev server: a malicious website
  visited in the same browser session can read responses from `vite dev`
  on a known port. Built (`vite build`) output is not affected.
- Vite 5.4.21 still pins `esbuild ^0.21.3`. Eliminating the finding
  requires upgrading to Vite 6 (a major version bump and out of scope
  for this portfolio piece).

## Mitigations applied
- `package-lock.json` is committed; the install is reproducible.
- No post-install scripts other than those shipped by react/vite.
- Production `npm audit --omit=dev` is clean.

## If you want zero findings
```
# (will bump to Vite 6, breaking change)
npm install -D vite@^6
```
