# Numerical Verification Report (Deliverable 11)

**Current status:** NOT VERIFIED. This historical report is superseded for D-001/D-021 by `INDEPENDENT_AUDIT_2026-12-12.md` and the 2026-12-12 standards-source follow-up in `RELEASE_REPORT.md`. IEEE 80 is restricted to an AC grounding-fault screen, with lightning-surge use excluded; the IEC 62305-2 risk calculation remains partial/BLOCKED; D-019 Table C.2 is verified against the supplied copy.

> **Reconciliation 2026-12-23 (RELEASE_REPORT §19):** the "IEC 62305-2 risk calculation remains partial/BLOCKED" statement above is historical. The zoned engine (C-29) now calculates every Table 3/Table 4 component for its declared scope (Annex F oracles), excluding Annex E, TWS credit and DOCX/PDF reporting by owner instruction; the two legacy risk endpoints remain partial by design (C-16/C-17, totals OUT OF SCOPE). Current states live in `CALCULATION_REGISTER.md` / `TRACEABILITY_MATRIX.md`; the overall verdict remains **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.
**Recorded:** 2026-12-12 (follow-up correction) · **Historical baseline commits:** baseline `120f205f20729a2044e1038442e371f184c5d75d`; remediation `b5e47c9`, `23beafe`, plus the release-candidate commit recorded in `RELEASE_REPORT.md`.

## 1. Method

1. **Independent oracles first.** Every numerical claim is checked against a value derived from the bundled standards text or from hand/analytic computation — never against the program's own prior output. Oracle values are recorded in `docs/vv/RESEARCH_BIBLIOGRAPHY.md` §A.
2. **Regression ≠ verification.** Characterization snapshots (`tests/characterization/`) are regression baselines only; they were regenerated after remediation (`generate_baseline.py`, 20 files) and are never used as oracles.
3. **Fail-closed.** Unsupported inputs raise or return `not calculable` / `None`; no plausible-number fallbacks (D-004, D-009, D-012).
4. **No oracle edits to match output.** The old D-001 oracle was wrong: it treated the garbled OCR-derived 5.1 coefficient as the touch limit. It has been corrected to the independently derived 1.5 term; the historical mistake is preserved in the defect register.

## 2. Headline oracles (all independently computed)

| Oracle | Expected (independent) | Actual (engine) | Result |
|---|---|---|---|
| Touch tolerance equation-only check (IEEE 80 Eq. 30; AC grounding-fault screen only): ρ 200 Ω·m, t_f 0.5 s, 50 kg | (1000 + 1.5·1·200)·0.116/√0.5 = **213.26 V** | 213.3 V after coefficient correction | PASS for equation arithmetic; lightning-surge use OUT OF SCOPE |
| Separation Class I, air, l = 6 m equivalent (self-test) | s = (0.08/1.0)·k_c·l = **1.200 m** | 1.200 m | PASS |
| Dwight ring rod set (self-test, ρ 180 Ω·m class case) | hand-computed **2.51 Ω** | 2.51 Ω | PASS |
| Nodal conservation (GUI e2e default network) | residual < 1e-9 A | 2.7e-15 A, CONVERGED | PASS |
| PEEC adiabatic rise, Al 50 mm², prescribed step | hand-computed **21.598 K** | 21.6 K (field rounds to 0.1 K; abs 0.05) | PASS |
| Annex H shielded k_c | k_c = K_S1/2 | `kc == ks1_single/2` | PASS |
| LEMP no-LPS fixture u_i2 | **1500 kV** | 1500 kV | PASS |
| Separation required s (Class I, air, GUI defaults) | > 0 (bench oracle) | 1.200 m | PASS |
| Risk R1 finiteness (bench) | ≥ 0 and finite | 5.87e-6 /yr | PASS |

Benchmark capture: `docs/vv/BENCHMARKS.md` (script `benchmarks/bench_core.py`, exit code requires all oracle matches).

## 3. Test-suite results (historical release candidate; not current follow-up gates)

| Gate | Result |
|---|---|
| `pytest tests/ -q` | **1464 passed, 2 skipped, 1 xfailed** (2 environmental dist skips; 1 historical H7 xfail) |
| Characterization suite | 21 passed (20 baselines regenerated post-remediation) |
| `ruff check .` | pass |
| `ruff format --check .` | pass (105 files) |
| `mypy --config-file mypy.toml` | pass |
| `vitest run` (apps/web) | 5 passed |
| `tsc --noEmit` + `vite build` | pass |
| GUI e2e (`tests/e2e/gui_e2e.mjs`) | **22/22 checks passed** (see `GUI_VERIFICATION_REPORT.md`) |

## 4. Defect remediation numerics (originals retained)

| Defect | Pre-fix (evidence in DEFECT_REGISTER) | Post-fix (oracle) |
|---|---|---|
| D-001 | Correct touch threshold = 213.26 V for ρ_s=200, C_s=1, t=0.5 s, 50 kg | Prior 5.1 OCR-based result 331.38 V was incorrect; implementation restored to 1.5. |
| D-002 | fabricated multipliers on R_M..R_Z | unavailable terms remain `None`; both API paths serialize total R1 as `null` and leave the R_T comparison indeterminate while Table 3 components are missing |
| D-003 | L_T without occupancy time | `l_t = L_T·t_occupancy` (value unchanged for t = 1) |
| D-005 | k_c missing /2 | k_c = K_S1/2 |
| D-008 | max_temp invented; constants loose | Table D.2 exact; limit → caller-supplied or `None` |
| D-010 | global `np.random.seed` | local `RandomState` (MT19937 preserved) |
| D-011 | "95% confidence" wording | aleatory quantile + "NOT an IEC criterion" |
| D-019 | Historical OCR mapping placed loss values in wrong rows and misread merged/populated cells | All category/factor cells checked against supplied copy; merged high/normal cells mapped; very-high and low L_T/L_D values verified |

## 5. Mutation / property-style anchors retained

- Optimiser: RNG-stream mutation anchors (never switch RNG family again).
- k_c role separation: solid-circuit + open-structure ⇒ u_i ×1e-4 while k_c unchanged.
- Mesh +25 %: one-dimension perimeter-preserving rule tested at the boundary.
- Separation: k_m discrete values, k_c fallbacks, route-length Eq (5) vs single Eq (6).
- Integrity seal: fake digest must be absent from rendered reports.

## 6. Table C.2 source check (D-019)

D-019 was resolved on 2026-12-12 using the user-provided IEC 62305-2:2024 copy. The earlier OCR interpretation was incorrect about row and column assignments. The checked Table C.2 has a shared high/normal L_T/L_D cell; very-high L_T is populated and its L_D uses the merged range, while low L_T/L_D are populated ranges. The implementation applies the table's recommended highest-value default to ranges. See `TABLE_C2_SOURCE_VERIFICATION.md` for the source fingerprint and method; the copyrighted table is not reproduced.

This closes only the table transcription item. Partial risk-engine scope and IEEE 80 lightning-impulse applicability remain blockers to the overall verdict.

## 7. Statement

All software-verification results above are engineering-verification statements about this codebase only. They are **not** legal certification, not approval of any installation, and not a standards-conformance certificate.
