# GUI Verification Report (Deliverable 12)

**Status:** VERIFIED
**Recorded:** 2026-12-12 · **Commits:** `23beafe` (e2e + D-020), D-016 fixes in `b5e47c9`/`23beafe` lineage; release-candidate SHA in `RELEASE_REPORT.md`.

## 1. Scope

The web GUI (`apps/web`, React + Vite + three.js) runs on the **same verified calculation core** as the API: every number shown comes from a FastAPI endpoint that calls the tested engine modules. Verification covers:

1. unit/component tests (vitest),
2. type-check + production build,
3. **full end-to-end testing in a real Chromium browser against the real backend** (`tests/e2e/gui_e2e.mjs`), executed locally in this verification and wired into GitHub Actions (`.github/workflows/ci.yml`, job `gui-e2e`).

## 2. D-016 remediation (fabricated/misleading GUI values)

| Finding | Fix | Evidence |
|---|---|---|
| (a) constant "SHA-256 HMAC Checksum: 3a0e5fd3…" | removed; line now states the server-side keyed-HMAC requirement | e2e checks 09–10: disclosure present, digest absent |
| (b) hardcoded "+0.35 m margin" | real `safety_margin_m` from `calcResult` | e2e check: "+0.35m margin" absent |
| (c) ki = 0.08 / R = 20 m for every class | per-class ki (Table 11: 0.08/0.06/0.04) + Table 2 radius | e2e check: `ki=0.0(8|6|4)` + "Table 11" |
| (d) "1.83 Ω (Type B Ring)" placeholder + "Compliant < 10 Ω" | measured value with no-universal-limit disclosure; placeholder removed | e2e: "1.83 ohm" and "Compliant < 10 ohm" absent |
| (e) badge "COMPLIANT (PASS)"/"VIOLATION DETECTED" | scoped `SEPARATION: PASS / FAIL / REVIEW REQUIRED (WARNING)`; separation tab shows engine status | e2e check 05: badge vocabulary matched |
| (f) UQ "95% Confidence (P95)" | "P95 (95th percentile of the simulated distribution — not a confidence bound)" | e2e checks 16–18 |
| silent console-only catches (UQ, DOCX, PDF) | visible error banners + HTTP status checks on downloads | e2e check 17 (no UQ error banner on success path) |

## 3. D-020 remediation (payload contract breaks found by e2e)

The first e2e runs exposed six GUI/API breaks that had been hidden by the old silent catches (full evidence: DEFECT_REGISTER D-020):

1. UQ missing `ring_radius_m` → 422 (every UQ run had silently failed);
2. nodal missing per-node `node_type` → 422;
3. nodal missing `total_injection_current_a` → 422 (now IEC 62305-1 Table 3 class peak, 200/150/100 kA);
4. nodal segments missing `cross_section_mm2`/`resistivity_ohm_m` → 422 (Cu 50 mm², Table 7);
5. unconnected down-conductor branches → singular admittance matrix → HTTP 500 (fixed with roof-conductor + earth-ring interconnects; solver now CONVERGED, residual 2.7e-15 A);
6. earthing missing `conductor_diameter_m` → 422 (10 mm default input, footprint-derived ring radius).

Plus: per-solver error states (`sepError`/`nodalError`/`earthError`) so one success can no longer clear another solver's failure; errors render in a header banner.

## 4. Endpoint exposure (D-016 scope item)

The **Calculations (API)** tab exposes 18 previously unsurfaced endpoints through `apps/web/src/calculationPresets.json`. Every preset is POSTed to the live API by `tests/test_gui_calc_presets.py` (19 assertions; HTTP 200 required; coverage test pins the exact endpoint set). The IFC import endpoint is multipart and explicitly excluded from the JSON runner (stated in the UI).

## 5. E2E results (real browser, real servers)

Runner: `node tests/e2e/gui_e2e.mjs` — spawns uvicorn (`aegislps_api.main:app`) + Vite dev server, launches Chromium (official Playwright in CI; `@sparticuz/chromium` fallback in sandboxes without browser downloads), drives the app.

**Result: ALL 22 CHECKS PASSED** (release-candidate run):

1. API healthy · 2. Vite serving · 3. title identifies AegisLPS · 4. header brand ·
5. scoped separation badge (`SEPARATION: REVIEW REQUIRED`) · 6. no solver error banner ·
7. nodal tab CONVERGED · 8. earthing tab computed status · 9. keyed-HMAC disclosure ·
10. no fabricated checksum · 11. no hardcoded margin · 12. no earthing placeholder ·
13. per-class ki + Table 11 reference · 14. no unscoped "< 10 Ω" claim ·
15. UQ tab present · 16. P95 percentile wording · 17. no UQ error banner ·
18. no "95% Confidence" anywhere · 19. Calculations tab renders ·
20. preset run returns live API JSON · 21. forbidden-string sweep clean ·
22. zero uncaught page errors.

Exit code is non-zero on any failure; failures are printed, never retried away.

## 6. Component tests, types, build

| Gate | Result |
|---|---|
| `vitest run` | 5 passed |
| `tsc --noEmit` (strict) | pass |
| `vite build` | pass |

## 7. CI wiring (Phase 9/10)

- Job `gui-e2e` installs backend + `npm ci` + `npx playwright install --with-deps chromium`, then runs the same script.
- Job `release-gate` aggregates `python-tests`, `frontend-build`, `gui-e2e` and fails on any `failure`/`cancelled`/`skipped` result — a single required check for branch protection; no `continue-on-error` anywhere.
- Workflow triggers: push to `main`/`dev`, PRs to `main`, tags `v*`, and `workflow_dispatch`.

## 8. Statement

GUI verification confirms the interface displays values produced by the verified core with correct scoping and disclosures. It does not certify any installation and must not be presented as a compliance certificate.
