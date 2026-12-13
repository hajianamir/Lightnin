# Release Report (Deliverable 15)

**Historical release-candidate record:** 2026-12-12 · **Historical branch:** `arena/bbc0e4ed-lightnin` · **Historical baseline:** `120f205f20729a2044e1038442e371f184c5d75d`

> **Follow-up audit notice (2026-12-12):** this report records the historical release-candidate run only. The independent audit of merge `a43b2890595b470b9b399112ebde0a230b34dd83` found and corrected D-001 and D-021. Those corrections, current gate results, and remaining scope blockers are tracked in [`INDEPENDENT_AUDIT_2026-12-12.md`](INDEPENDENT_AUDIT_2026-12-12.md). The verdict remains **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.
**Release-candidate commit:** `91dde94bdd06ef5ee5c728e474a469f54c17e416` (deliverables; preceded by remediation commits `b5e47c9`, `23beafe`; baseline `120f205f20729a2044e1038442e371f184c5d75d`).

---

# FINAL VERDICT: NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE

---

## 1. Why the verdict is NOT VERIFIED

The standing rule for this engagement: **any required item that is `FAILED` or `BLOCKED` forces the overall verdict to `NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE`.**

The follow-up audit identified blockers beyond the now-verified Table C.2 transcription:

- **Partial IEC 62305-2 risk assessment (C-16/T-15 scope).** The engines do not implement all required risk components and remain indeterminate; checked Table C.2 data does not make the overall risk assessment complete.
- **D-001 / C-06 / C-07 / T-20 / T-21 — IEEE 80 touch/step model.** The touch coefficient was corrected from the OCR-induced 5.1 back to 1.5, but IEEE 80 grounding-fault equations are not established as lightning-impulse safety criteria for this application. This use remains BLOCKED pending a defined, justified scope and suitable primary-source review.

The supplied historical automated-gate results did not detect D-001 or D-021. Those fixes passed local checks, and the subsequent supplied-copy review resolved D-019. Remaining incomplete risk calculations, IEEE 80 applicability, and other unverified models continue to preclude an engineering-reliance verdict.

## 2. What IS verified (state summary)

| Area | State |
|---|---|
| Source baseline frozen + recorded (`BASELINE.md`) | VERIFIED |
| Line-by-line source review (all first-party code, ledger) | VERIFIED (Phase 2 COMPLETE) |
| Deep research per subject before changes (bibliography §A oracles) | VERIFIED |
| Standards-profile separation (IEC/IEEE/NFPA/EN, single-owner rule) | VERIFIED |
| Calculation register (28 rows) | Current: C-06/C-07/C-16 BLOCKED; C-18 verified; C-25 NOT CALCULABLE |
| Traceability matrix (28 requirements) | Current: T-15/T-20/T-21 blocked; T-16 verified; T-23 NOT CALCULABLE; T-24/T-25 OUT OF SCOPE |
| Correct/complete implementation of remediated defects | Historical statement; follow-up D-001 and D-021 code fixes passed local checks, but full engineering scope is not verified |
| Independent verification loop | Historical statement; follow-up audit limited to D-001/D-021 and did not independently re-audit all models |
| GUI on the same verified core | Historical claim; follow-up GUI e2e not run |
| GUI e2e via GitHub Actions | Historical 22/22 result; not rerun/checked during follow-up |
| CI release gates | Historical workflow wiring; remote Actions result not checked during follow-up |
| Benchmarks | Follow-up local benchmark passed corrected touch equation-only oracle; not a release qualification |
| Defect register at historical RC | Historical defect states were superseded by follow-up D-001/D-019/D-021 verification; see current entries in `DEFECT_REGISTER.md` |
| Documentation package | Historical package updated with follow-up audit; residual claims remain scoped in current addendum |

## 3. Historical gate results (release candidate; see follow-up addendum for current gates)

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
| D-001 (historical) | Incorrectly changed touch coefficient 1.5→5.1 from garbled OCR; corrected by follow-up audit to 1.5; lightning-impulse use remains BLOCKED | CORRECTED / SCOPE BLOCKED |
| D-002..D-015, D-017, D-018 | Other registered defects at historical RC | HISTORICAL RESOLVED claims; not re-audited here |
| D-016 | GUI fabricated values / badge wording / silent catches | HISTORICAL RESOLVED; not re-audited here |
| D-019 | Table C.2 category/factor mapping | RESOLVED against supplied IEC 62305-2:2024 copy (limited) |
| D-020 | GUI/API payload contract breaks (found by e2e) | HISTORICAL RESOLVED |
| D-021 | Simple risk engine omitted N_G→N_SG conversion | FIXED in follow-up working tree; full-gate verification pending |

## 5. Outstanding upgrades (Phase 11 backlog, in priority order)

1. **Risk engine completion / verification:** implement and independently verify the remaining required risk components and site-specific loss-factor selection. D-019 closes only the Table C.2 populated-cell transcription.
2. Define and independently justify whether the IEEE 80 grounding-fault model is applicable; do not use it as a lightning-impulse safety limit without evidence.
3. IEEE 142 Table 4-5 strip formulas: obtain a non-image source (licensed text or an authoritative digitization) to lift the D-004 `not calculable` disposition.
4. IEC 62561-4/2/5/7 numeric tables: bundle licensed copies to source fastener forces, coating thicknesses and pit/backfill dimensions (currently caller-supplied / indicative-only).
5. IEC 62305-4 Table A.4 steel-column layout (1 MHz vs 25 kHz) for subsequent+steel cases (research queue).
6. IEC 61643-12 10 m decoupling-rule provenance (research queue).
7. Provenance of `max_temp` limits (300/200/400/500 °C) and the 500 N fastener force (research queue).
8. S4 hardening: IFC upload is unbounded (`main.py`) — add size/complexity limits before any internet-facing deployment.
9. Performance: optional worker-thread offload for large UQ runs; not required at current latencies (see `BENCHMARKS.md`).
10. Expand e2e to project-wizard flows and report download round-trips (DOCX/PDF byte-level assertions in CI artifacts).
## 6. Required remediation to reach `VERIFIED FOR THE EXPLICITLY DEFINED SCOPE`

1. Complete independent standards and solver verification for all required calculation families, including remaining IEC 62305-2 risk components.
2. Define and independently justify whether the IEEE 80 grounding-fault model is applicable; do not use it as a lightning-impulse safety limit without evidence.
3. Re-run the complete verification set on the resulting revision and confirm remote CI.
4. Update registers and this report only when supporting evidence is available.

Until then: **DO NOT RELEASE FOR ENGINEERING RELIANCE.**

## Follow-up verification — IEC Table C.2 correction (2026-12-12)

**Active branch:** `arena/1dbf55f4-lightnin` (based on merge `c2cce86accdb8d11d675869581b38e3bec8374bf`).

After visually checking the supplied IEC 62305-2:2024 copy, the Table C.2 implementation, independent regression expectations, and V&V records were updated. The old OCR-derived disposition is superseded. Regression baselines were regenerated after a risk-result schema change; they remain characterization snapshots, not numerical oracles.

- Focused risk-factor/API checks: **363 passed**.
- Full Python suite: **1464 passed, 2 skipped, 1 xfailed**.
- Ruff lint and format checks: **passed** (109 files); mypy: **passed** (7 source files).
- `git diff --check`: **passed**.
- Frontend tests/build, GUI e2e, benchmarks, and remote CI were **not rerun** in this follow-up.
- Overall verdict remains **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE** because unrelated application-scope and incomplete-risk blockers remain.

## 7. Statement of limits

This report covers software verification of the AegisLPS codebase within the explicitly defined scope of the 17-section brief. It is not legal certification, not approval of any installation, not a standards-conformance certificate, and not a substitute for licensed standards text or a licensed engineer's review.
