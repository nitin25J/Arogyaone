# AROGYAONE — LOGIN FOLDER INTEGRATION & DEPLOYMENT COMPATIBILITY AUDIT

**Audit Date:** 2026-12-21  
**Scope:** Read-only technical audit of `Arogyaone/frontend/login/` against `Arogyaone/frontend/`, `Arogyaone/backend/`, Vercel deployment, Render deployment, and API key/environment configuration.  
**Safety Compliance:** Zero source files modified, zero files deleted/moved, zero packages installed, zero Git operations executed, zero secrets printed.

---

## A. Executive Summary

**Verdict: COMPATIBLE WITH REQUIRED FIXES** *(Not deployable as-is)*

The newly added `frontend/login/` folder contains a single standalone static file, `arogyaone-login-interface.html` (32,886 bytes, plain HTML5 + inline CSS + vanilla JavaScript), implementing the 3-step guest onboarding flow (Human Verification demo -> Care Profile & Preferences -> Personalised Overview).

While the file has **no conflicting npm dependencies, React version conflicts, or backend API incompatibilities**, it **will not work in production as-is** due to five blocking integration gaps:
1. **Excluded from Vite Build & Vercel Output:** `vite.config.ts` only builds `index.html`. `frontend/login/` is not in `build.rollupOptions.input` and not in `public/`, so `vite build` omits it from `dist/` entirely.
2. **Broken Dashboard Navigation Target:** The final CTA (`href="arogyaone-dashboard.html"`) points to a relative standalone prototype HTML file (`frontend/arogyaone-dashboard.html`) rather than the React/Vite dashboard (`/`), and resolves to `/login/arogyaone-dashboard.html` (404) when served from `/login/`.
3. **Unwired Action Buttons:** All three `"Open ->"` buttons (`<button data-go-dashboard>`) on the Personalised Overview screen have no JavaScript event listener attached and do nothing when clicked.
4. **Session Storage Key & Schema Mismatch:** The login page writes to `sessionStorage` key `arogyaoneProfile` (camelCase), whereas the React app (`WorkspaceContext.tsx`) reads from `arogyaone_profile` (snake_case). Selected preferences are silently lost on transition.
5. **No Initial Entry Routing & Missing Vercel SPA Rewrites:** Visiting `/` loads the React `DashboardPage` directly rather than the onboarding flow, and there is no `vercel.json` to handle SPA rewrites or `/login` routing.

---

## B. Folder Analysis (`frontend/login/`)

- **Contents:** Only one file exists in `Arogyaone/frontend/login/`:
  - `Arogyaone/frontend/login/arogyaone-login-interface.html` (62 lines, 32,886 bytes)
- **Technology Stack:** Plain HTML5, embedded `<style>` CSS, and embedded vanilla `<script>` JavaScript. No React, TypeScript, JSX, or build tooling.
- **Entry Point:** `arogyaone-login-interface.html` (self-contained).
- **Package Management:** No `package.json`, `package-lock.json`, or `node_modules` inside `frontend/login/`. Zero npm dependencies.
- **External CDN Dependencies:**
  - Google Fonts (`https://fonts.googleapis.com` and `https://fonts.gstatic.com`, `Manrope` weights `400;500;600;700;800`). Matches `frontend/index.html`.
- **Assets & Paths:** All UI icons are inline Unicode glyphs (`♧`, `▣`, `⌖`, `♡`, `⌁`, `▧`, `⌂`, `✚`, `▤`, `✧`, `✓`, `→`, `←`, `⊕`, `ⓘ`) and CSS shapes (`.mark`, `.orbit-art`, `.leaf`). No local image, font, or external CSS/JS files are referenced.
- **Browser Storage:** Uses `sessionStorage.setItem('arogyaoneProfile', JSON.stringify(profile))` inside a `try/catch` block when clicking `#buildView` ("Build my care view ->").
- **API Endpoints:** **None.** Zero `fetch`, `XMLHttpRequest`, or backend URLs. Tile counts (`159`, `1,856`, `2,453`) and district list (`22` hardcoded MP districts) are static.
- **External File Dependencies:** Links to `arogyaone-dashboard.html` via `<a class="primary continue" href="arogyaone-dashboard.html">`. No other external file references.

---

## C. Frontend Compatibility

### Existing Frontend Inspection (`Arogyaone/frontend/`)
- **Framework:** React `^19.1.0`, React DOM `^19.1.0`, React Router DOM `^7.6.0`, Vite (`@vitejs/plugin-react` `^4.5.0`), Tailwind CSS `^4.1.7` (`@tailwindcss/vite`), TypeScript `^5.8.3`, `lucide-react` `^0.511.0`.
- **Entry Point:** `frontend/index.html` -> `src/main.tsx` -> `src/App.tsx` (`BrowserRouter` + `WorkspaceProvider` + `AppShell`).
- **Vite Config (`frontend/vite.config.ts`):** Standard single-page Vite config (`plugins: [react(), tailwindcss()]`, `server: { port: 5173, strictPort: true }`). No `base` override, no `build.rollupOptions.input`.
- **Routing (`src/App.tsx`):** `/` (`DashboardPage`), `/find` (`DiscoveryPage`), `/compare` (`ComparePage`), `/estimator` (`EstimatorPage`), `/budget` (`BudgetPage`), `/plans` (`PlansPage`), `/reports` (`ReportsPage`), `/assistant` (`AssistantPage`), `/profile` (`ProfilePage`), and `*` -> `<Navigate to="/" replace />`.

### Compatibility Matrix
1. **Multiple HTML entry points:** Incompatible with current `vite.config.ts` (only `index.html` is bundled).
2. **Conflicting React versions:** None (`login/` uses vanilla JS).
3. **Duplicate dependencies:** None (`login/` has no `package.json`).
4. **Conflicting CSS / global styles:** None if kept as a separate HTML page; would conflict if naively injected into `index.html` due to global selectors (`*`, `body`, `h1`, `.page`).
5. **Conflicting JS variables:** None if kept separate; `const $ = s => ...` is page-scoped.
6. **Incompatible routing systems:** `login/` uses DOM `.hidden` toggling without URL updates; React uses `BrowserRouter` with `*` catch-all redirect to `/`.
7. **Incorrect asset paths / navigation:** `href="arogyaone-dashboard.html"` targets the static prototype file instead of `/` (React app) and breaks under `/login/`.
8. **Storage incompatibility:** `login/` writes `arogyaoneProfile` (`{ state, district, budget, budgetType, needs, priorities }`); React `WorkspaceContext.tsx` reads `arogyaone_profile` (`{ district, budget, budgetType, priorities }`). Also `login/` uses priority ID `'nearby'` while `ProfilePage.tsx` uses `'empanelment'`.

### Recommended Integration Approach
- **Recommended: Option A (Integrate the 3 onboarding screens as React components/routes inside `src/`)** — e.g. `/welcome` or gated first-visit onboarding in `App.tsx` / `WorkspaceContext.tsx`. This guarantees single-bundle deployment on Vercel, native `react-router-dom` navigation (`/find`, `/estimator`, `/`), shared `WorkspaceContext` state, live backend district/metadata counts instead of hardcoded `PREVIEW DATA`, and zero multi-page routing issues.
- **Alternative: Option B (Vite Multi-Page App via `build.rollupOptions.input`)** — Only viable if `arogyaone-login-interface.html` must remain vanilla HTML, and still requires fixing `href="/"`, wiring `[data-go-dashboard]` buttons, aligning `sessionStorage` key to `arogyaone_profile`, and adding `vercel.json` rewrites.

---

## D. Navigation Verification (Code-Level Trace)

| Step | Expected Behaviour | Actual Code Behaviour | Status |
|---|---|---|---|
| 1. Initial landing | App opens login/onboarding first | `/` renders `DashboardPage` directly (`App.tsx` L20) | **BROKEN** (not wired as entry) |
| 2. Human verification | Check "I'm not a robot" -> Continue enabled | `#robot` toggles `.checked` and enables `#verifyNext` (demo-only, no server check) | **WORKS (Demo)** |
| 3. Care preferences | Select district, budget, scope, needs, priorities (max 2) | Event listeners update `profile` object and DOM classes | **WORKS** |
| 4. Preference persistence | Preserved to Overview & Dashboard | Preserved to Overview DOM; written to `arogyaoneProfile` (wrong key for React `arogyaone_profile`) | **BROKEN** (cross-app) |
| 5. Overview -> "Open ->" buttons | Navigate to Hospitals / Doctors / Costs | `<button data-go-dashboard>` has **no click listener** | **BROKEN** |
| 6. Overview -> "Continue to dashboard" | Navigate to Arogyaone React dashboard | `href="arogyaone-dashboard.html"` (relative static prototype, 404 under `/login/`) | **BROKEN** |
| 7. Page refresh / Back button | Preserve step or step back cleanly | `show(id)` does not update URL/hash/history; refresh resets to Step 1; browser Back leaves page | **BROKEN** |
| 8. Direct dashboard URL (`/`) | Opens dashboard directly | `App.tsx` serves `DashboardPage` at `/` | **WORKS** |
| 9. Responsive CSS | Adapts at `<=1050px` and `<=680px` | `@media(max-width:1050px)` and `@media(max-width:680px)` rules present | **PRESENT (Untested live)** |

---

## E. Vercel Compatibility

- **Repository Configuration:** No `vercel.json` exists anywhere in `Arogyaone/`.
- **Build & Output:** With Vercel's Vite preset (Root Directory: `Arogyaone/frontend` or `frontend`, Build Command: `npm run build` -> `tsc -b && vite build`, Output Directory: `dist`):
  - **Will `frontend/login/` be included in `dist/`?** **NO.** Vite only processes `index.html` and `public/`. `frontend/login/arogyaone-login-interface.html` is completely ignored during `vite build`.
  - **Will `/login` or `/login/arogyaone-login-interface.html` work on Vercel?** **NO** (returns 404 or falls back to `index.html` if SPA rewrites exist).
  - **Will page refreshes on React routes (`/find`, `/compare`, etc.) work?** **NO** unless `vercel.json` configures SPA rewrites (`"rewrites": [{ "source": "/(.*)", "destination": "/index.html" }]`).
  - **Environment Variables:** `frontend/.env.example` defines `VITE_API_BASE_URL=http://127.0.0.1:8000`. In Vercel, `VITE_API_BASE_URL` must be set to the production Render HTTPS URL (no trailing slash).

---

## F. Render Compatibility

- **Backend Entry Point:** `Arogyaone/backend/app/main.py` (`create_app()`, `app = create_app()`).
- **API Prefix & Health:** `/api/v1` (`router.py` registers 13 sub-routers), `/health` and `/health/live`.
- **Authentication:** **None (Stateless Public API).** Confirmed in `FRONTEND_HANDOFF_GUIDE.md` ("The frontend independently owns login, signup, logout, and user sessions").
- **Human Verification Distinction:** The `#robot` checkbox in `arogyaone-login-interface.html` is explicitly a **frontend-only UI demo** (`"Demo interaction only. A real bot-protection service is not connected in this prototype."`). It provides **zero** server-side bot protection or CAPTCHA verification; the Render backend has no CAPTCHA verification endpoint.
- **CORS (`backend/app/main.py` & `config.py`):**
  - Default `cors_origins`: `http://localhost:3000`, `http://127.0.0.1:3000`, `http://localhost:5173`, `http://127.0.0.1:5173`.
  - `allow_credentials=False`, `allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]`, `allow_headers=["*"]`.
  - Production Render deployment **must** set `CORS_ORIGINS` to include the exact deployed Vercel origin (e.g., `https://<app>.vercel.app`).
- **Login -> Render Communication:** `frontend/login/` makes **no** API calls. All backend communication is performed by `frontend/src/services/api.ts` using `VITE_API_BASE_URL`.

---

## G. Test Results

| Test | Result | Evidence |
|---|---|---|
| Login application loads | **NOT TESTED** | `frontend/node_modules` is missing locally; Vite dev/preview server could not be started without installing packages (prohibited by audit rules). |
| Assets load correctly | **PASS (Code Inspection) / NOT TESTED (Runtime)** | Code inspection confirms zero local image/CSS/JS asset dependencies; only Google Fonts CDN (`Manrope`) is referenced. Runtime network check not executed. |
| Verification screen works | **PASS (Code Inspection) / NOT TESTED (Runtime)** | `#robot` click handler toggles `.checked` and enables `#verifyNext`. Demo-only; no server-side CAPTCHA. |
| Preference selection works | **PASS (Code Inspection) / NOT TESTED (Runtime)** | Event listeners for `#district`, `#budgets`, `#budgetType`, `#needs`, `#priorities` (max 2) are implemented in `<script>`. |
| Preferences persist | **FAIL** | `arogyaone-login-interface.html` writes `sessionStorage` key `arogyaoneProfile`, while `WorkspaceContext.tsx` reads `arogyaone_profile`. Preferences do not transfer to React dashboard. |
| Dashboard navigation works | **FAIL** | `<button data-go-dashboard>` (3 buttons) have no click handlers; `<a href="arogyaone-dashboard.html">` points to static prototype instead of `/` and 404s under `/login/`. |
| Dashboard direct URL works | **PASS (Code Inspection) / NOT TESTED (Runtime)** | `App.tsx` maps `/` to `DashboardPage`. Runtime not executed due to missing `node_modules`. |
| Vite production build | **FAIL** | Executed `npm run build` in `Arogyaone/frontend`: failed with exit code `1` (`'tsc' is not recognized`, `node_modules` missing). Also `vite.config.ts` does not include `login/`. |
| Vercel configuration | **FAIL** | No `vercel.json` exists; `vite.config.ts` excludes `frontend/login/` from `dist/`. |
| Render API connectivity | **NOT TESTED** | Production Render URL is not present in repo (only placeholder `https://<your-render-service>.onrender.com`); `backend/.venv` is missing locally. |
| CORS compatibility | **PASS (Code Inspection) / NOT TESTED (Live)** | `backend/app/main.py` configures `CORSMiddleware` from `CORS_ORIGINS` (`allow_credentials=False`); requires Vercel origin in Render env vars. |
| Mobile responsiveness | **NOT TESTED** | `@media(max-width:1050px)` and `@media(max-width:680px)` rules exist in `arogyaone-login-interface.html`, but live browser rendering was not executed. |

---

## H. Issues Found

1. **[Critical] `frontend/login/` is excluded from Vite production build and Vercel deployment**
   - **File:** `Arogyaone/frontend/vite.config.ts` (lines 1–11) & missing `vercel.json`
   - **Code:** `defineConfig({ plugins: [react(), tailwindcss()], server: { port: 5173, strictPort: true } })`
   - **Why it's a problem:** Vite only bundles `index.html` into `dist/`. `frontend/login/arogyaone-login-interface.html` will not exist in `dist/` on Vercel.
   - **Recommended correction:** Integrate the 3 onboarding screens as React routes in `src/` (recommended), or add `build.rollupOptions.input` in `vite.config.ts` and configure `vercel.json`.

2. **[Critical] Broken dashboard link (`arogyaone-dashboard.html`)**
   - **File:** `Arogyaone/frontend/login/arogyaone-login-interface.html` (line 41)
   - **Code:** `<a class="primary continue" href="arogyaone-dashboard.html">Continue to Arogyaone dashboard →</a>`
   - **Why it's a problem:** Points to the 1.06 MB static prototype file (`frontend/arogyaone-dashboard.html`) instead of the React app (`/`), and resolves to `/login/arogyaone-dashboard.html` (404) when served from `/login/`.
   - **Recommended correction:** Route to `/` (React `DashboardPage`).

3. **[High] `sessionStorage` key and schema mismatch with React `WorkspaceContext`**
   - **Files:** `Arogyaone/frontend/login/arogyaone-login-interface.html` (line 59) vs `Arogyaone/frontend/src/context/WorkspaceContext.tsx` (line 146) and `ProfilePage.tsx` (line 20)
   - **Code:** `sessionStorage.setItem('arogyaoneProfile', JSON.stringify(profile))` vs `readSession('arogyaone_profile', DEFAULT_PROFILE)`
   - **Why it's a problem:** Preferences chosen during onboarding are never read by the React dashboard. Additionally, `login/` uses priority ID `'nearby'` whereas `ProfilePage.tsx` uses `'empanelment'`.
   - **Recommended correction:** Align storage key to `arogyaone_profile` and unify the `GuestProfile` schema and priority IDs.

4. **[High] Unwired `"Open ->"` action buttons on Overview screen**
   - **File:** `Arogyaone/frontend/login/arogyaone-login-interface.html` (line 41)
   - **Code:** `<button data-go-dashboard>Open →</button>` (x3)
   - **Why it's a problem:** No JavaScript event listener is bound to `[data-go-dashboard]`, so clicking "Explore hospitals", "Find doctors", or "Understand costs" does nothing.
   - **Recommended correction:** Bind navigation handlers to `/find` (with appropriate tab/filter) or `/estimator`.

5. **[Medium] Browser Back button and page refresh break onboarding state**
   - **File:** `Arogyaone/frontend/login/arogyaone-login-interface.html` (line 53)
   - **Code:** `function show(id){['verify','preferences','overview'].forEach(x=>$('#'+x).classList.toggle('hidden',x!==id)); ...}`
   - **Why it's a problem:** Screen transitions do not update URL/history; refreshing resets to Step 1 and browser Back exits the site.
   - **Recommended correction:** Use React Router routes or `history.pushState` / hash routing.

6. **[Medium] Missing `vercel.json` for SPA routing**
   - **File:** `Arogyaone/` (absent)
   - **Why it's a problem:** Direct visits or refreshes on React routes (`/find`, `/compare`, `/estimator`, `/profile`) on Vercel will 404 without SPA rewrites.
   - **Recommended correction:** Add `vercel.json` with SPA rewrite to `/index.html`.

7. **[Low] Hardcoded `PREVIEW DATA` counts and district list in login overview**
   - **File:** `Arogyaone/frontend/login/arogyaone-login-interface.html` (lines 40, 46)
   - **Why it's a problem:** Hardcodes `159` diagnostics, `1,856` procedures, `2,453` medicines, and `22` districts instead of reading live `/api/v1/meta/summary` and `/api/v1/facilities/facets`.
   - **Recommended correction:** Fetch live counts from the backend if integrated into React.

---

## I. Required Fixes (Prioritised Minimum Changes)

1. **Integrate onboarding into the React/Vite app (`src/`)** *(or configure Vite multi-page build + `public/`)* so `vite build` includes it in `dist/` and `/` or `/welcome` serves the onboarding flow cleanly.
2. **Fix dashboard navigation targets:** Point the final CTA to `/` and wire the three `"Open ->"` buttons to `/find` and `/estimator`.
3. **Unify `sessionStorage` key and schema:** Use `arogyaone_profile` (`{ district, budget, budgetType, priorities }`) and align priority IDs between onboarding and `ProfilePage.tsx`.
4. **Add `vercel.json`** in the Vercel Root Directory (`frontend/`) with SPA rewrites to `/index.html`.
5. **Configure deployment environment variables:** Set `VITE_API_BASE_URL` in Vercel (to the Render HTTPS URL) and `CORS_ORIGINS` in Render (to the Vercel HTTPS origin).

---

## J. Final Deployment Recommendation

1. **Can I safely keep the login folder in its current location?**  
   No—not if you expect Vercel to serve it. In its current location (`frontend/login/`), `vite build` ignores it completely.
2. **Is it compatible with the existing Vite frontend?**  
   It has no dependency or library conflicts, but it is **not integrated** with `vite.config.ts`, `App.tsx`, or `WorkspaceContext.tsx` (`sessionStorage` key mismatch and broken `arogyaone-dashboard.html` link).
3. **Will it work with the current Vercel deployment configuration?**  
   No. Without `vite.config.ts` multi-page config or React integration, `frontend/login/` is omitted from `dist/`, and `vercel.json` is missing.
4. **Can it communicate with the Render backend?**  
   `frontend/login/` makes no API calls itself. The React dashboard communicates with Render via `VITE_API_BASE_URL`, which requires `CORS_ORIGINS` on Render to include the Vercel origin.
5. **Is the existing dashboard at risk?**  
   No. The existing React dashboard (`frontend/src/`) is untouched and unaffected by `frontend/login/` sitting on disk.
6. **Is any architectural change necessary?**  
   Yes—converting the 3 onboarding screens into React components/routes inside `frontend/src/` (or configuring Vite multi-page + fixing links/storage) is required.
7. **Can I proceed with the integration, or must I fix something first?**  
   **Fix first.** Do not deploy to production expecting `frontend/login/` to work until the build inclusion, dashboard links, `arogyaone_profile` storage key, and `vercel.json` rewrites are resolved.

---

## K. API Key & Environment Configuration Audit

### 1. Inventory of API Dependencies in `frontend/login/`
- **External APIs used by `frontend/login/`:** **None** (except Google Fonts CSS CDN `fonts.googleapis.com`, which requires no API key).
- **CAPTCHA / Human Verification:** **None.** The `#robot` widget is a local UI demo (`"A real bot-protection service is not connected in this prototype."`).
- **Supabase / Gemini / Mapping / Geolocation Keys:** **None** in `frontend/login/` or `frontend/src/`. (`DATABASE_URL` for Supabase and `AI_API_KEY` for Gemini are strictly server-side in `backend/`.)

### 2. Environment Configuration Inspection
- Checked `frontend/login/.env`, `frontend/login/.env.local`, `frontend/.env`, `frontend/.env.local`, `backend/.env`, `backend/.env.local`: **All 6 files are absent locally.**
- Only templates exist: `Arogyaone/frontend/.env.example` (`VITE_API_BASE_URL=http://127.0.0.1:8000`) and `Arogyaone/backend/.env.example`.
- `frontend/src/services/api.ts` references `import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'` (follows Vite `VITE_*` convention and has a local fallback).

### 3. API Key & Environment Availability Table

| API / Service | Environment Variable | Required? | Local Configuration | Vercel Configuration | Status |
|---|---|---|---|---|---|
| Arogyaone Backend API (Frontend) | `VITE_API_BASE_URL` | Yes (Production) | Missing (`.env` absent; falls back to `http://127.0.0.1:8000` in `api.ts`) | Unknown (no `vercel.json` / dashboard not accessible) | **NOT VERIFIED** |
| Human Verification / CAPTCHA | None | No (Demo-only UI) | N/A | N/A | **PASS (No key used)** |
| Google Fonts CDN (`Manrope`) | None | No (Public CSS) | N/A | N/A | **PASS** |
| Supabase PostgreSQL (Backend) | `DATABASE_URL` | Yes (Backend) | Missing (`.env` absent; only `.env.example`) | N/A (Render) | **NOT VERIFIED** |
| Gemini AI Provider (Backend) | `AI_API_KEY` | Optional (Assistant) | Missing (`.env` absent; commented in `.env.example`) | N/A (Render) | **NOT VERIFIED** |
| Backend CORS Allowed Origins | `CORS_ORIGINS` | Yes (Production) | Defaults to localhost/127.0.0.1 (`config.py`) | N/A (Render) | **NOT VERIFIED** |

### 4. Vercel & Render Environment Checks
- Neither the Vercel dashboard nor the Render dashboard could be inspected directly from this local workspace, and production URLs are not recorded in the repo. Deployment-level key verification remains **PENDING**.

### 5. API Key Security Audit
- **Hardcoded secrets in `frontend/login/` or `frontend/src/`:** None found.
- **Secret keys exposed via `VITE_*`:** None found (`VITE_API_BASE_URL` is a public endpoint URL).
- **Credentials in production build:** None.
- **`.gitignore` exclusion:** `Arogyaone/.gitignore` properly excludes `.env`, `.env.*`, `backend/.env`, `backend/.env.*` while allowing `!.env.example` and `!backend/.env.example`.
- **Sensitive credentials in browser network requests:** None.

### 6. Missing Configuration & Recommended Fixes
- **Local development:** Copy `frontend/.env.example` to `frontend/.env` and `backend/.env.example` to `backend/.env` (with real `DATABASE_URL` and `AI_API_KEY`) before running locally.
- **Vercel (Production):** Set `VITE_API_BASE_URL` to the live Render HTTPS URL in Vercel Project Settings -> Environment Variables.
- **Render (Production):** Set `CORS_ORIGINS` to include the live Vercel HTTPS origin, plus `DATABASE_URL`, `ENVIRONMENT=production`, `AI_API_KEY` (if assistant enabled), and `RATE_LIMIT_TRUST_PROXY_HEADERS=true`.
- **Live Verification Pending:** Provide the production Vercel URL and Render URL to complete live HTTP/CORS/browser verification.
