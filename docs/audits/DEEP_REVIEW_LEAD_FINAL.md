# AegisLPS Deep Suite Integrity & Standards Review — Lead Consolidated Report

> **Status note (2026-12-06):** Sections 1–6 record the original audit-time findings and
> environment. They are historical where superseded. Current verdicts and closure evidence are
> in §7 and `docs/audits/REMEDIATION_DEEP_REVIEW_2026-12-06.md`; all actionable D1–D7 items,
> the Annex B/C table gap, and the listed follow-up automation have been adjudicated there.

- **Report ID**: LEAD-DEEP-AUDIT-2026-12-06
- **Auditor**: lead (root agent). Five specialist subagents were dispatched (separation / earthing / LEMP-geometry / math / protection tracks); four exhausted context before returning, so their areas were re-covered directly by the lead with executed verification (see §B). No specialist findings were discarded.
- **Date**: 2026-12-06
- **Scope**: suite integrity, and calculation-formula correctness against the bundled primary-source standards and standard reference handbooks.
- **CODE NOT MODIFIED** — verification only. Only scratch files under `.audit_tmp/` were created.

## 1. Environment re-established (prerequisite for "verify by rigorous tests")

The audit runtime was rebuilt in-repo (scratch only, product code untouched):

- Python 3.13.15; wheels fetched and extracted to `.audit_site` (numpy 2.5.5, pydantic 2.14.4, pytest 9.2.0, fastapi, networkx 3.7, scipy 1.18.1, sqlalchemy, ezdxf, reportlab, python-docx, lxml, pillow, pint, shapely, opentelemetry).
- `PYTHONPATH` = domain-model;standards-data;geometry;calculation-engine;api;reporting;.audit_site.
- **Full suite run** (excluding characterization, which needs the distribution harness): **1129 passed, 4 failed, 1 error, 1 xfailed**. All five are environmental, not product defects: two `test_distribution` wheel-build tests and two `test_run_aegislps` server-launch tests require a clean pip install / a real port, and the `test_optimization_conservative` error is a Windows tmpdir-permission issue in the DSH-constrained temp area. Reproduced identically on repeated runs.
- Project docs claim "pytest 1115 passed" for a comparable subset; the baseline reproduces.

## 2. VERIFIED CORRECT (each with executed evidence)

| # | Item | Evidence | Source |
|---|---|---|---|
| V1 | Separation **Eq. (6)** s=(k_i/k_m)*k_c*l | Class II/air/n=2/l=10 -> **0.396 m**; Class III/solid/n>=3/l=12.5 -> **0.440 m**; Class I/solid/l=20 -> **1.408 m** (all exact) | IEC 62305-3:2024 6.3.2 |
| V2 | Heidler current **peaks at I_peak** | max|i(t)| returns the nominal peak for 10/350 and 0.25/100; documented T1/T2 deviations -0.3 %/+6 % | IEC 62305-1 Annex A Table A.1 |
| V3 | LEMP **SF** (Table A.4) and **d_SF/n** (Eqs. A.14/A.15) | Cu: 20*log10(8.5/w); steel: /(sqrt(1+18e-6/r_c^2)); Note a SF>=0; Note b +6 dB; d=w*SF/10 (SF>=10 dB) else w | IEC 62305-4:2024 Table A.4 (docs L1861-L1888), Eqs. A.14/A.15 (L1959-L1963) |
| V4 | LEMP **induction** u_i = mu0*K_MS*A/(2*pi*s_a)*di/dt | Dimensionally consistent; peak refined by fine grid + golden-section on di/dt | IEC 62305-4 Annex A |
| V5 | **Touch** U_t=(1000+1.5*C_s*rho_s)*k/sqrt(t); **Step** U_s=(1000+6*C_s*rho_s)*k/sqrt(t); k=0.116/0.157 | Reproduced exactly (213.30 V / 360.90 V reference case) | IEEE 80-2013 Eqs. 6/7 (docs L1185, L1213) |
| V6 | **C_s** Eq. (27) | 1 - 0.09(1-rho/rho_s)/(2*h_s+0.09); reference worked example reproduces Cs~0.74 | IEEE 80-2013 Eq. 27 (docs L1477-L1489) |
| V7 | Rolling-sphere rho(z)=sqrt(2Rh-h^2)-sqrt(2Rz-z^2) | R=20,h=10: rho(0)=17.3205, rho(2)=8.6027, rho(5)=4.0918, rho(8)=1.3205 — all <=1e-4 of reference | Standard electro-geometric model |
| V8 | Dwight rod R1=(rho/2piL)[ln(4L/a)-1]; uniform-leakage mutual | Limits correct (R_m->0 as s->inf); matches full n x n mutual matrix row-sum **exactly** to 1e-9 for n=1..10 | Dwight / IEEE 142 |
| V9 | **Array formula** R_n=(1/n^2)[nR1+2*sum(n-k)R_m(ks)] | Identical to full-matrix equal-current superposition (verified n=1..10) | Dwight |
| V10 | Sunde horizontal strip (the comment's equivalence) | Code formula **=** the classical 2L^2/(r h) form (ratio 0.92-0.94, consistent with the equivalent-radius approximation, which the code discloses as approximate) | Sunde |
| V11 | l1 curve continuity | Class I at rho=500 and Class II at rho=800 continuous to 3e-3 m; Classes III/IV flat 5 m | IEC 62305-3:2024 Fig. 5 |
| V12 | Risk **R1** arithmetic | Code R_A=4.906e-5, R_B=2.453e-6, R_C=2.453e-5, R1=7.604e-5 — **exactly** reproduces a hand computation from the Table B.3-B.7 / Table C.2 values; A_D matches L*W+6H(L+W)+9*pi*H^2 | IEC 62305-2:2024 Annex B/C |
| V13 | Risk boundary behaviour | r_f=0 (Table B.6 row 7) drives R_B->0; N_g->0 and time_in_structure=0 both drive R1->0; fire_risk_rf rejects None | IEC 62305-2:2024 Table B.6 |
| V14 | **UQ Monte Carlo** convergence | Seeds 42/7/12345 at N=200k give mean_s=0.2170, std=0.0350, p95=0.2780 vs a 5M-sample reference mean=0.2167/std=0.0355/p95=0.2777 (mean_err +0.14 %); ring resistance linear in rho | Monte-Carlo screening |
| V15 | Type B ring in UQ | unit-ring x rho = direct EarthingEngine call (exact match) | earthing.py |

## 3. DEFECTS (each reproduced by execution)

### D1 — Type B ring resistance ~2x off the textbook ring result (Major)
- **File**: `services/calculation-engine/aegislps_engine/earthing.py` (RING_METHOD_LABEL block).
- **Implemented**: R = (rho / (pi^2 * D)) * ln(4D / sqrt(2 a h)), D = 2 * R_ring.
- **Textbook buried ring (thin torus, Sunde / IEEE 142)**: R ~ (rho / (2 pi^2 D)) * ln(8D/a).
- **Executed** (rho = 100 ohm.m):

| R_ring | a | h | code | textbook | ratio |
|---|---|---|---|---|---|
| 10 | 0.010 | 0.5 | **3.3865** | 4.5530 | 0.744 |
| 10 | 0.008 | 0.5 | **3.4430** | 4.6660 | 0.738 |
| 20 | 0.010 | 0.5 | **1.8688** | 2.4521 | 0.762 |

  Leading constant differs by a factor **2** (pi^2 vs 2 pi^2) and the log argument differs. Net effect **non-conservative** (~25 % under-prediction of ring resistance), and it propagates into every Type B result and into the UQ engine (V15 shows the UQ path is identical to earthing.py).
- **Caveat**: no primary-source buried-ring equation is bundled in docs/ to adjudicate the exact constant; the ~0.74 ratio is against the standard thin-torus form used in IEEE 142 / Green-Book practice.

### D2 — Step-voltage prospective value understates the true maximum by ~5x (Major, safety)
- **File**: `services/calculation-engine/aegislps_engine/touch_step.py` (evaluate, prospective-step).
- **Implemented**: V(1 m) - V(2 m).
- **IEEE 80 convention**: maximum step voltage occurs over **1 m beginning at the perimeter/electrode**, i.e. V(0) - V(1) (docs/80-2013.md L4057: "over a distance of 1 m, beginning at ... the perimeter conductor").
- **Executed** (GPR=1000 V, r_e=0.5 m, t_f=0.5 s, bare soil, 50 kg):
  - V(0)=1000, V(1)=333.33, V(2)=200 V.
  - Code prospective step = **133.30 V** (V(1)-V(2)).
  - Physical maximum step = **666.67 V** (V(0)-V(1)).
  - U_step,tol = **360.90 V** -> code returns step_hazard_controlled = **True**, but 666.67 > 360.90, so the correct verdict is **NOT controlled**. Understatement factor ~5.0x. (The touch verdict, 666.7 > 213.3, is correctly flagged.)
- Safety-relevant and **non-conservative**: a hazardous step condition is reported as safe.

### D3 — Two-layer apparent resistivity does not converge to rho_2 (Major)
- **File**: earthing.py calculate_apparent_resistivity: rho_app = rho1*(1 + k*(1 - exp(-1.8 d/h))), k=(rho2-rho1)/(rho2+rho1).
- **Executed**:

| rho1 | rho2 | h | f(0+) | f(h) | f(20h) | expected deep limit |
|---|---|---|---|---|---|---|
| 100 | 300 | 1 | 100.09 | 141.7 | **150.0** | 300 |
| 1000 | 50 | 2 | 999.2 | 244.8 | **95.2** | 50 |

  As depth -> inf a deep electrode must see **rho2**. The implemented exponential saturates at rho1*(1+k) = **2 rho1 rho2/(rho1+rho2)** (a harmonic mean), not rho2. For rho1=1000, rho2=50 it asymptotes near 95 ohm.m — nearly **2x** the true deep value, i.e. **non-conservative** for a conductive deep layer. Ad-hoc fit, not a published two-layer formula, and not disclosed as such in the result.

### D4 — Multi-rod array can return HIGHER resistance with MORE rods at small spacing (Major, physical impossibility)
- **File**: earthing.py array_resistance_identical_rods / Type A path.
- **Executed** (L=3 m, rho=100 ohm.m; 2-rod baseline at 6 m R=18.05):

| n | spacing | R_array | vs 2 rods @ 6 m |
|---|---|---|---|
| 3 | 6 m | 12.61 | beneficial |
| 3 | 1 m | 17.90 | beneficial |
| 3 | 0.1 m | **31.73** | **higher** |
| 3 | 0.01 m | **47.74** | higher |
| 3 | 0.001 m | **64.00** | higher |

  Adding rods can never increase total resistance (a parallel combination of identical electrodes is monotone non-increasing in n). The uniform-leakage mutual model diverges as s->0 (R_m(0.001)=81.70 > R1=33.49) instead of saturating at R1. **No guard and no warning**; the unphysical value is returned as a normal PASS/WARNING result.

### D5 — Class II l1 endpoint inconsistency (Minor)
- earthing.py get_iec_min_length_l1: the Class II slope constant encodes 43.5 m at rho=3000, but the implemented ramp reaches **48.5 m** at rho=3000 (5.0 + (3000-800)*(43.5/2200)). One of slope vs endpoint is wrong; the operative 48.5 m exceeds the documented 43.5 m. Minor: only Class II at very high resistivity, and the error is conservative (longer required length).

### D6 — Foundation-mesh formula has no degenerate-shape guard (Minor)
- earthing.py foundation branch: R = rho/(4 r_e) + rho/P, r_e = sqrt(A/pi).
- **Executed**: P=60, A=250 -> R=4.47 vs plate-only 2.80 (ratio 1.60); P=400, A=50 -> ratio 1.04. The perimeter term can dominate for long thin footprints and can exceed the plate lower bound; no shape-ratio guard or disclosure.

### D7 — Two-layer reflection sign / domain unguarded (Minor)
- k=(rho2-rho1)/(rho2+rho1) is negative when rho2<rho1; combined with D3's wrong asymptote the apparent resistivity can move away from both layer values. No domain validation; disclosed only via a generic method label.

## 4. Not adjudicable from the bundled sources (disclosed, not asserted)
- Exact **buried-ring** constant (D1): the bundled material does not give the exact formula, but it is now adjudicated against an independent elliptic-integral half-space oracle (see remediation addendum §2/§3 and `tests/test_earthing_ring_oracle.py`).
- **Two-layer apparent resistivity** (D3): the original review lacked the two-layer primary-source oracle. Follow-up located IEEE Std 81-2025 Annex G Table G.1 field traverses and replaced the defective exponential model with the exact Wenner image series; the fitted models and measured traverses are regression-tested (`tests/test_two_layer_wenner_exact.py`).
- **Figure 1 protection-angle anchors** and **Figure 5 l1 curve** remain graphical. The +/-1.5 deg / +/-0.5 m tolerances disclosed in code cannot be independently confirmed beyond the verified internal monotonicity and the digitized-curve cross-check.
- **P_SPD / P_LPS / r_f** tabulated values were subsequently verified line-by-line against `docs/62305-2-2024.md` (Tables B.3, B.6, B.7; see remediation addendum §5). Tables B.4, B.5, and C.2 were also verified exact.

## 5. Test-integrity observations
- The 1129-test suite is dominated by characterization/snapshot and domain-boundary tests. Several physics modules are covered by tests that assert the implementation against itself (UQ statistical invariants, optimization conservative-mode invariants). These are good regression nets but **would not** catch a wrong constant in the ring, two-layer, or array formulas — exactly where the executed defects (D1, D3, D4) live.
- Recommended additions: independent-oracle tests (numerical integration for ring/array; limit tests for two-layer; parallel-combination monotonicity for the array; step-voltage maximum-distance tests against the IEEE 80 perimeter convention).
- The 4 failed + 1 error baseline tests are environmental (two wheel-build, two server-launch, one tmpdir-permission), reproduced identically and attributable to the DSH-constrained temp area / absence of a clean pip environment.

## 6. Verdict per module
| Module | Verdict | Notes |
|---|---|---|
| separation.py | **TRUSTWORTHY** | Eq. (6) exact (V1) |
| lemp_engine.py | **TRUSTWORTHY** | SF, d_SF/n, Heidler, induction all verified (V2-V4) |
| touch_step.py | **D2 FIXED in remediation** | Perimeter step convention implemented and independently tested against IEEE 80 |
| earthing.py | **D1–D7 REMEDIATED, with declared scope caveats** | Ring elliptic oracle, exact Annex G-calibrated two-layer Wenner series, bounded multi-rod mutual term, and foundation-shape disclosure; details in remediation addendum |
| risk.py / risk_factors.py | **TRUSTWORTHY** | Arithmetic independently checked; Tables B.3–B.7 and C.2 verified line-by-line against bundled source |
| uq_engine.py | **TRUSTWORTHY** | MC converges to analytical reference (V14); delegates ring to earthing.py (inherits D1) |
| geometry (rolling_sphere, protective_angle) | **TRUSTWORTHY WITH CAVEATS** | rho(z) exact (V7); angle anchors graphical, tolerance disclosed |

## 7. Remediation order and closure status

The following was the recommended order at the time of the original review. All listed
items have since been implemented or adjudicated in the linked remediation addendum:

1. **D2** (step voltage) — FIXED; perimeter-convention equation and IEEE 80 oracle test.
2. **D4** (array small-spacing unphysical) — FIXED; mutual-term physical cap, monotonicity tests, and disclosure.
3. **D1** (ring constant) — adjudicated against an independent elliptic-integral half-space oracle; implementation retained.
   **D3** (two-layer asymptote) — FIXED using exact Wenner image series and IEEE 81-2025 Annex G field traverses.
4. **D5, D6, D7** — documented curve interpretation, shape guard/disclosure, and exact two-layer domain validation.
5. Independent-oracle tests — added for ring, two-layer Wenner, multi-rod mutual behavior, touch/step, and Annex H automation.

See `docs/audits/REMEDIATION_DEEP_REVIEW_2026-12-06.md` for the detailed evidence and
post-fix test results. The S1a/S1b subcategory citation in `p_spd` was deliberately removed;
Table B.7's S1–S4 categories remain pinned exactly as printed in the bundled source.
