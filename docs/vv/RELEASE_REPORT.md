# Release Report (Deliverable 15)

**Recorded:** 2026-12-12 · **Branch:** `arena/bbc0e4ed-lightnin` · **Baseline:** `120f205f20729a2044e1038442e371f184c5d75d`
**Release-candidate commit:** `91dde94bdd06ef5ee5c728e474a469f54c17e416` (deliverables; preceded by remediation commits `b5e47c9`, `23beafe`; baseline `120f205f20729a2044e1038442e371f184c5d75d`).

---

# FINAL VERDICT: NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE

---

## 1. Why the verdict is NOT VERIFIED

The standing rule for this engagement: **any required item that is `FAILED` or `BLOCKED` forces the overall verdict to `NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE`.**

One required calculation-register item is `BLOCKED`:

- **D-019 / C-18 / T-16 — IEC 62305-2:2024 Table C.2 loss factors.** Row 3 `L_T`/`L_D` are absent from the bundled OCR body, and every `L_F1/L_F2/L_O1/L_O2` cell is ambiguously interleaved across wrapped OCR lines. Three independent-source attempts failed (ANSI preview PDF = TOC/foreword only; ICLP-2014/Ed1/Ed2 and IEC 61400-24 tables are different-edition or different-structure tables and are not oracles for the bundled 2024 per-category table). The code discloses the blockage (`loss()` docstring, `OCR NOT RE-PINNED` cell flags, provenance/scope notices in every report), three confirmed cells were re-pinned (row 2 `L_T` was non-conservative pre-fix), and the affected tests were re-proved with pre-fix values retained — **but disclosure is not verification.** Risk outputs (`R1`, comprehensive `R_A..R_H`) consume these loss factors, so the risk family cannot be declared verified for engineering reliance.

Nothing else failed: every automated gate is green,19 of 20 filed defects are `RESOLVED`, and the single `NOT CALCULABLE` disposition (D-004 flat strip) is a correct, constraint-mandated outcome rather than a failure.

## 2. What IS verified (state summary)

| Area | State |
|---|---|
| Source baseline frozen + recorded (`BASELINE.md`) | VERIFIED |
| Line-by-line source review (all first-party code, ledger) | VERIFIED (Phase 2 COMPLETE) |
| Deep research per subject before changes (bibliography §A oracles) | VERIFIED |
| Standards-profile separation (IEC/IEEE/NFPA/EN, single-owner rule) | VERIFIED |
| Calculation register (27 rows) | VERIFIED except C-18 BLOCKED, C-25 NOT CALCULABLE |
| Traceability matrix (27 requirements) | VERIFIED except T-16 BLOCKED, T-23 NOT CALCULABLE, T-24/T-25 OUT OF SCOPE |
| Correct/complete implementation of remediated defects | VERIFIED (code + re-proved oracles) |
| Independent verification loop | VERIFIED (oracles first; regression snapshots regenerated, never used as oracles) |
| GUI on the same verified core | VERIFIED (D-016 + D-020 remediated) |
| GUI e2e via GitHub Actions | VERIFIED (22/22 locally; `gui-e2e` job wired; `release-gate` aggregates) |
| CI release gates | VERIFIED (ruff/format/mypy/pytest/vitest/build/audit/e2e; no `continue-on-error`) |
| Benchmarks | VERIFIED (measured, oracle-enforced exit code) |
| Defect register D-001..D-020 | 19 RESOLVED, 1 PARTIALLY RESOLVED/BLOCKED (D-019) |
| Documentation package (deliverables 1–14) | VERIFIED (this `docs/vv/` set) |

## 3. Final gate results (release candidate)

- `pytest tests/ -q` → **1464 passed, 2 skipped, 1 xfailed**
- `ruff check .` / `ruff format --check .` → pass (105 files)
- `mypy --config-file mypy.toml` → pass
- `vitest run` → 5 passed; `tsc --noEmit` → pass; `vite build` → pass
- `npm audit --audit-level=moderate` → 0 vulnerabilities (at install time of release candidate)
- GUI e2e `node tests/e2e/gui_e2e.mjs` → **ALL 22 CHECKS PASSED**
- GUI preset contract `pytest tests/test_gui_calc_presets.py` → 19 passed
- Benchmarks `benchmarks/bench_core.py --iterations 200` → exit 0 (3/3 oracles matched)

## 4. Defect register outcome

| ID | Subject | State |
|---|---|---|
| D-001..D-015, D-017, D-018 | Touch/step coefficients, risk multipliers/occupancy, strip disposition, Annex H k_c/q/roles, PEEC constants/fasteners, RNG, UQ disclosures, BOM citations, mesh method, DOCX seal, report provenance, rod/pit wording, PV prescriptions | RESOLVED |
| D-016 | GUI fabricated values / badge wording / silent catches | RESOLVED |
| D-019 | Table C.2 partial cells | **PARTIALLY RESOLVED / BLOCKED** |
| D-020 | GUI/API payload contract breaks (found by e2e) | RESOLVED |

## 5. Outstanding upgrades (Phase 11 backlog, in priority order)

1. **D-019 closure (release-blocking):** verify Table C.2 row 3 `L_T`/`L_D` and all `L_F/L_O` cells against a licensed copy of IEC 62305-2:2024; replace flagged cells, re-prove row tests, then re-run the full verification loop. This is the single item blocking a `VERIFIED` verdict.
2. IEEE 142 Table 4-5 strip formulas: obtain a non-image source (licensed text or an authoritative digitization) to lift the D-004 `not calculable` disposition.
3. IEC 62561-4/2/5/7 numeric tables: bundle licensed copies to source fastener forces, coating thicknesses and pit/backfill dimensions (currently caller-supplied / indicative-only).
4. IEC 62305-4 Table A.4 steel-column layout (1 MHz vs 25 kHz) for subsequent+steel cases (research queue).
5. IEC 61643-12 10 m decoupling-rule provenance (research queue).
6. Provenance of `max_temp` limits (300/200/400/500 °C) and the 500 N fastener force (research queue).
7. S4 hardening: IFC upload is unbounded (`main.py`) — add size/complexity limits before any internet-facing deployment.
8. Performance: optional worker-thread offload for large UQ runs; not required at current latencies (see `BENCHMARKS.md`).
9. Expand e2e to project-wizard flows and report download round-trips (DOCX/PDF byte-level assertions in CI artifacts).

## 6. Required remediation to reach `VERIFIED FOR THE EXPLICITLY DEFINED SCOPE`

1. Complete item 5.1 (licensed Table C.2 verification) with independent evidence.
2. Re-run: full pytest, ruff/format, mypy, vitest, build, benchmarks, GUI e2e.
3. Update `DEFECT_REGISTER.md` (D-019 → RESOLVED), `CALCULATION_REGISTER.md` (C-18 → VERIFIED), `TRACEABILITY_MATRIX.md` (T-16 → VERIFIED), `COMPLIANCE_MATRIX.md` (62305-2 Table C.2 → VERIFIED), and this report's verdict.

Until then: **DO NOT RELEASE FOR ENGINEERING RELIANCE.**

## 7. Statement of limits

This report covers software verification of the AegisLPS codebase within the explicitly defined scope of the 17-section brief. It is not legal certification, not approval of any installation, not a standards-conformance certificate, and not a substitute for licensed standards text or a licensed engineer's review.
