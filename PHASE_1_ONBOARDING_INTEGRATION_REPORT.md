# AROGYAONE — PHASE 1 ONBOARDING INTEGRATION REPORT

**Date:** 2026-12-21  
**Scope:** Integration of the 3-step guest onboarding flow from `frontend/login/arogyaone-login-interface.html` into the existing Arogyaone React 19 + TypeScript + Vite + React Router application (`frontend/src/`).  
**Preservation Compliance:** Existing dashboard (`DashboardPage.tsx`, `AppShell.tsx`, and all 8 sub-pages), backend APIs, Supabase config, Vercel/Render settings, and `package.json`/`package-lock.json` remain untouched. Zero Git push/pull/commit operations performed.

---

## 1. Files Created and Modified

### Created
- `Arogyaone/frontend/src/components/onboarding/onboarding.css` — Scoped styles (`.onboarding-root`) preserving the exact visual design, typography, colors, orbit illustration, and responsive breakpoints (`<=1050px`, `<=680px`) from `arogyaone-login-interface.html` without leaking global styles into `AppShell`.
- `Arogyaone/frontend/src/components/onboarding/onboardingOptions.ts` — Shared constants (`ONBOARDING_BUDGETS`, `ONBOARDING_NEEDS`, `ONBOARDING_PRIORITIES`, `FALLBACK_MP_DISTRICTS`).
- `Arogyaone/frontend/src/components/onboarding/OnboardingHeader.tsx` — Onboarding top bar with brand mark, optional `← Back` button, and `Private by design` badge.
- `Arogyaone/frontend/src/components/onboarding/WelcomeVerifyStep.tsx` — Step 1: Welcome & demo-only human verification checkbox (`#robot`), explicitly labeled as a prototype demo interaction.
- `Arogyaone/frontend/src/components/onboarding/CarePreferencesStep.tsx` — Step 2: Care profile & preference selection (district from live `facets?.districts` with MP fallback, budget range, budget scope, care needs, and up to 2 priorities).
- `Arogyaone/frontend/src/components/onboarding/PersonalisedOverviewStep.tsx` — Step 3: Personalised overview showing selected preferences, live `metadata?.counts` (with preview fallback when offline), and wired navigation actions.
- `Arogyaone/frontend/src/pages/OnboardingPage.tsx` — Route wrapper managing step rendering, scroll-to-top, and verification guard (`!humanVerified` redirects to `/welcome`).

### Modified
- `Arogyaone/frontend/src/App.tsx` — Added `/welcome`, `/welcome/preferences`, `/welcome/overview` routes outside `AppShell`; added `RootEntryRoute` at `/` (redirects to `/welcome` until onboarding is completed, then renders `DashboardPage`); added `/dashboard` direct route to `DashboardPage`; preserved all existing routes (`/find`, `/compare`, `/estimator`, `/budget`, `/plans`, `/reports`, `/assistant`, `/profile`).
- `Arogyaone/frontend/src/context/WorkspaceContext.tsx` — Extended `GuestProfile` with optional `needs` and `state`; added `onboardingDone`, `humanVerified`, `setHumanVerified`, and `completeOnboarding` backed by `sessionStorage` (`arogyaone_onboarding_done`, `arogyaone_human_verified`) while keeping `arogyaone_profile` as the canonical profile key.
- `Arogyaone/frontend/src/pages/ProfilePage.tsx` — Aligned `PRIORITY_OPTIONS` to include `nearby` (`Stay nearby`) alongside `cost`, `clarity`, `public`, and `empanelment`.

---

## 2. Integration Architecture

- **Onboarding Routes (No Sidebar/Topbar):**
  - `/welcome` -> `OnboardingPage` (`step="verify"`)
  - `/welcome/preferences` -> `OnboardingPage` (`step="preferences"`)
  - `/welcome/overview` -> `OnboardingPage` (`step="overview"`)
- **Main Workspace Routes (`AppShell`):**
  - `/` -> `RootEntryRoute`: redirects to `/welcome` if `onboardingDone` is `false`; renders `DashboardPage` once `onboardingDone` is `true`.
  - `/dashboard` -> Direct access to `DashboardPage` at any time.
  - `/find`, `/compare`, `/estimator`, `/budget`, `/plans`, `/reports`, `/assistant`, `/profile` -> All existing modules preserved intact.

---

## 3. Navigation Changes

1. **Removed `arogyaone-dashboard.html` link:** Replaced with React Router navigation calling `completeOnboarding()` and navigating to `/`.
2. **Wired all 3 Overview `"Open →"` buttons:**
   - Explore hospitals -> `/find?tab=Hospitals`
   - Find doctors -> `/find?tab=Doctors`
   - Understand costs -> `/estimator`
3. **Browser Back & Refresh Support:** Each onboarding step now has its own React Router URL (`/welcome`, `/welcome/preferences`, `/welcome/overview`), and `humanVerified` + `profile` + `onboardingDone` persist in `sessionStorage`, so browser Back/Forward and page refreshes preserve step state cleanly.

---

## 4. Preference-Storage Integration

- **Resolved Mismatch:** Eliminated the `arogyaoneProfile` (camelCase) vs `arogyaone_profile` (snake_case) split. All onboarding and dashboard components now read/write exclusively through `WorkspaceContext` (`arogyaone_profile`).
- **Schema Alignment:** `GuestProfile` preserves `district`, `budget`, `budgetType`, and `priorities` (used by `DashboardPage.tsx` and `ProfilePage.tsx`) plus optional `needs` and `state` (used by `PersonalisedOverviewStep.tsx`).
- **Priority ID Alignment:** `ProfilePage.tsx` now supports `nearby` in addition to `cost`, `clarity`, `public`, and `empanelment`.

---

## 5. Build & Test Results

| Check | Result | Evidence |
|---|---|---|
| TypeScript & Vite production build (`npm run build`) | **NOT EXECUTED (Blocked)** | `frontend/node_modules` is not present locally (`'tsc' is not recognized`). `npm ci --prefer-offline` failed in the offline sandbox (`ENOTFOUND registry.npmjs.org`), and unsandboxed `npm ci` was not permitted. |
| Onboarding screens (1, 2, 3) runtime | **NOT TESTED** | Cannot start Vite dev/preview server without `node_modules`. |
| Preference selection & persistence runtime | **NOT TESTED (Verified in code)** | `CarePreferencesStep` calls `saveProfile()` -> `writeSession('arogyaone_profile', next)` -> read by `WorkspaceContext` & `DashboardPage`. |
| Overview navigation & direct `/dashboard` | **NOT TESTED (Verified in code)** | Wired in `PersonalisedOverviewStep.tsx` and `App.tsx`. |
| Browser Back, refresh, console errors, mobile layout | **NOT TESTED** | Requires running Vite server with installed `node_modules`. |

---

## 6. Remaining Issues & Next Steps

1. **Run `npm ci && npm run build` locally** in `Arogyaone/frontend/` where npm registry access is available to verify TypeScript (`tsc -b`) and Vite (`vite build`) compilation.
2. **Smoke-test the live flow** (`npm run dev`): visit `/` -> `/welcome` -> `/welcome/preferences` -> `/welcome/overview` -> `/` and `/dashboard`, verifying mobile viewport (`<=680px`) and console output.
3. **Optional cleanup:** `Arogyaone/frontend/login/arogyaone-login-interface.html` and `Arogyaone/frontend/arogyaone-dashboard.html` were left untouched per preservation rules; once verified, they can be archived or removed if no longer needed.
4. **Vercel SPA Routing:** Ensure Vercel has SPA rewrites to `/index.html` configured so direct visits/refreshes on `/welcome`, `/welcome/preferences`, `/find`, `/dashboard`, etc. resolve to the React app.
