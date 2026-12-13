# Numerical Verification Report (Deliverable 11)

**Current status:** NOT VERIFIED. This historical report is superseded for D-001/D-021 by `INDEPENDENT_AUDIT_2026-12-12.md`; IEEE 80 lightning-impulse applicability and IEC Table C.2 remain BLOCKED.
**Recorded:** 2026-12-12 · **Commits:** baseline `120f205f20729a2044e1038442e371f184c5d75d`; remediation `b5e47c9`, `23beafe`, plus the release-candidate commit recorded in `RELEASE_REPORT.md`.

## 1. Method

1. **Independent oracles first.** Every numerical claim is checked against a value derived from the bundled standards text or from hand/analytic computation — never against the program's own prior output. Oracle values are recorded in `docs/vv/RESEARCH_BIBLIOGRAPHY.md` §A.
2. **Regression ≠ verification.** Characterization snapshots (`tests/characterization/`) are regression baselines only; they were regenerated after remediation (`generate_baseline.py`, 20 files) and are never used as oracles.
3. **Fail-closed.** Unsupported inputs raise or return `not calculable` / `None`; no plausible-number fallbacks (D-004, D-009, D-012).
4. **No oracle edits to match output.** The old D-001 oracle was wrong: it treated the garbled OCR-derived 5.1 coefficient as the touch limit. It has been corrected to the independently derived 1.5 term; the historical mistake is preserved in the defect register.

## 2. Headline oracles (all independently computed)

| Oracle | Expected (independent) | Actual (engine) | Result |
|---|---|---|---|
| Touch tolerance equation-only check (IEEE 80 Eq. 30; not validated for lightning impulse): ρ 200 Ω·m, t_f 0.5 s, 50 kg | (1000 + 1.5·1·200)·0.116/√0.5 = **213.26 V** | 213.3 V after coefficient correction | PASS (equation only; application BLOCKED) |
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
| D-002 | fabricated multipliers on R_M..R_Z | `None` + 5-entry `not_calculable_components`; total = 3-sum |
| D-003 | L_T without occupancy time | `l_t = L_T·t_occupancy` (value unchanged for t = 1) |
| D-005 | k_c missing /2 | k_c = K_S1/2 |
| D-008 | max_temp invented; constants loose | Table D.2 exact; limit → caller-supplied or `None` |
| D-010 | global `np.random.seed` | local `RandomState` (MT19937 preserved) |
| D-011 | "95% confidence" wording | aleatory quantile + "NOT an IEC criterion" |
| D-019 | row 2 l_t = 10⁻² (non-conservative vs OCR 10⁻¹) | l_t = 10⁻¹ re-pinned; other cells flagged |

## 5. Mutation / property-style anchors retained

- Optimiser: RNG-stream mutation anchors (never switch RNG family again).
- k_c role separation: solid-circuit + open-structure ⇒ u_i ×1e-4 while k_c unchanged.
- Mesh +25 %: one-dimension perimeter-preserving rule tested at the boundary.
- Separation: k_m discrete values, k_c fallbacks, route-length Eq (5) vs single Eq (6).
- Integrity seal: fake digest must be absent from rendered reports.

## 6. Blocked numerical item (D-019)

IEC 62305-2:2024 Table C.2: row 3 L_T/L_D are absent from the bundled OCR body and all L_F/L_O cells are ambiguously interleaved across wrapped lines. Three attempts at an independent source failed (ANSI preview = TOC only; Ed1/Ed2 and wind-turbine tables are different structures). Cells keep pre-existing values flagged `OCR NOT RE-PINNED`; `loss()` discloses the blockage. **Until a licensed copy is checked, loss-factor data for rows 1/2/4 F/O and all of row 3 remain BLOCKED** — this blocks an overall `VERIFIED` verdict per the standing rule (see `RELEASE_REPORT.md`).

## 7. Statement

All software-verification results above are engineering-verification statements about this codebase only. They are **not** legal certification, not approval of any installation, and not a standards-conformance certificate.
