# Remediation of DEEP_REVIEW_LEAD_FINAL (LEAD-DEEP-AUDIT-2026-12-06)

- **Scope:** verify every finding in `docs/audits/DEEP_REVIEW_LEAD_FINAL.md` with executed tests, then fix the verified ones in the audit's priority order.
- **Branch:** `arena/a4f85c87-lightnin` (base `9583ae3`).
- **Environment:** Python 3.11.2, `.venv` with numpy 2.4.6 / scipy / pydantic 2.14.4 / pytest 9.2.0.
- **Baseline reproduced before any change:** 1132 passed, 2 failed (both `test_distribution.py`, environmental: the packages declare `requires-python >= 3.12`), 1 xfailed.
- **Final after round 1 (D1-D7):** 1170 passed, 2 failed (environmental), 1 xfailed.
- **Final after round 2 (H4/H9-a/risk/V-sweep):** **1173 passed**, 2 failed (same two environmental wheel-build tests, unchanged), 1 xfailed.

---

## 1. Adjudication of the seven defects

| ID | Audit claim | Verdict after executed verification | Action |
|---|---|---|---|
| D1 | Ring closed form wrong by ~1.34% | **FALSE POSITIVE** | No formula change; oracle test added |
| D2 | Step voltage uses V(1)-V(2) instead of max V(0)-V(1) | **CONFIRMED (Major, safety)** | Convention fixed |
| D3 | Two-layer deep asymptote is harmonic mean, not rho2 | **CONFIRMED (Major); FIXED at source in the Annex G follow-up** | Exact Wenner image series + field-oracle regression tests |
| D4 | Multi-rod array resistance can exceed a single rod at tiny spacing | **CONFIRMED (Major)** | Physical cap + warning |
| D5 | Class II l1 endpoint inconsistent (43.5 vs 48.5) | **CONFIRMED as under-specification, NOT as a numerical error** | Constants named/documented; curve retained |
| D6 | Foundation mesh has no degenerate-shape guard | **CONFIRMED (Minor)** — but the audit's mechanism was wrong | Guard rebuilt on the correct invariant |
| D7 | Two-layer reflection sign unguarded | **CONFIRMED (Minor)** | Covered by the D3 disclosure |

### D1 — ring formula: false positive

The audit compared the implementation against `rho/(2 pi^2 R) * ln(8R/a)`, the **infinite-medium torus**, which has no surface image and so omits half the medium. The correct half-space oracle (published Sunde form) is

```
R = rho/(4 pi^2 R) * ln(8R/a) + rho*K(k^2)/(4 pi^2 sqrt(R^2+h^2)),  k = R/sqrt(R^2+h^2)
```

Executed (rho = 100):

| geometry | implementation | elliptic oracle | delta |
|---|---|---|---|
| R=10, a=0.010, h=0.5 | 3.38646 | 3.38593 | 0.016 % |
| R=10, a=0.008, h=0.5 | 3.44299 | 3.44253 | 0.013 % |
| R=20, a=0.010, h=0.5 | 1.86881 | 1.86868 | 0.007 % |

The audit's tabulated 4.5530 / 4.6660 / 2.4521 ohm is exactly **2x** the infinite-medium value `rho/(4 pi^2 R) ln(8R/a)` = 2.2765 / 2.3330 / 1.2260, so the audit also carried a factor-2 slip. A naive point-source sum with centroid clipping was tried as a third oracle and **discarded**: a thin filament's self-potential depends on the logarithmic cut-off, so the clipped sum is ambiguous at ~30 % and reproduces neither closed form. That ambiguity, not the code, is what D1 measured.

### D2 — step voltage (fixed)

IEEE Std 80-2013 Cl. 16.5.2: the maximum step voltage occurs over 1 m **beginning at** the perimeter conductor, i.e. `V(0) - V(1)` with `V(0) = GPR`. The code used `V(1) - V(2)`.

Audit reference case (GPR 1000 V, r_e 0.5 m, rho 200, t_f 0.5 s, 50 kg): U_touch,tol = 213.30 V, U_step,tol = 360.90 V. Old convention gave 133.33 V and declared the step hazard **controlled**; the true maximum is 666.67 V, so it is **not controlled**. Verdict flips from COMPLIANT to HAZARD_DETECTED.

### D3/D7 — two-layer apparent resistivity

`rho_app(d) = rho1 (1 + k(1 - exp(-1.8 d/h)))`, `k = (rho2-rho1)/(rho2+rho1)`. The deep limit is `rho1(1+k)`, the **harmonic mean**, not rho2:

| case | rho_app at depth | deep limit | true rho2 | consequence |
|---|---|---|---|---|
| rho1=100, rho2=300, h=1 | 149.77 | 150.00 | 300 | **50 % low → l1 under-sized (non-conservative)** |
| rho1=1000, rho2=50, h=2 | 105.29 | 95.24 | 50 | high → conservative |

**Initial remediation status (disclosure-only) was superseded by the Annex G follow-up.** The actual Annex G field oracle was then found in bundled IEEE Std 81-2025: Table G.1 has four measured traverses plus the fitted two-layer models. The exponential interpolation failed those traverses and did not converge to rho2; it has now been replaced by the exact two-layer Wenner image series. Its upper and lower layer limits, uniform-soil identity, and measured-traverse reproduction are pinned in `tests/test_two_layer_wenner_exact.py`. The old Annex G deep harmonic limit, 177.97 ohm.m, was 76.2 % below rho2=748 ohm.m. The updated method label states that apparent resistivity is exact under the Wenner model while grounding resistance remains a single-equivalent-resistivity calculation; the warning is now a model-scope caveat, not a quantified known asymptote bias.

### D4 — array at small spacing (fixed)

L=3 m, rho=100, a=0.008 (R1 = 33.49 ohm). Before: n=3 at s = 0.1 / 0.01 / 0.001 m gave 31.73 / 47.74 / 64.00 ohm — i.e. adding rods *raised* the resistance above the two-rod value 18.05 ohm and far above R1. Cause: the uniform-leakage mutual term diverges as s→0 whereas the physical mutual resistance saturates at R1. Fixed by capping each pairwise term at R1 (`min(Rm, R1)`), which gives the correct coincident-rod limit R_n → R1 and keeps R_n non-increasing in n. Normal spacing (s = 6 m → 12.61 ohm) is unchanged. Warning emitted whenever the cap binds or rods nearly touch.

### D5 — Class II l1 (documented, curve retained)

43.5 is the **rise above the 5 m plateau over a 2200 ohm.m span**, so l1(3000) = 5.0 + 43.5 = 48.5 m. Reading 43.5 as an endpoint is a misinterpretation; the implementation is self-consistent. External published summary tables give 45 m at 3000 ohm.m, but those tables are a **coarse 5 m quantisation**, not the curve. Digitizing the published IEC figure raster (the same curve as 2024 Figure 5) gives 49.8 m at 3000 ohm.m, and the method is validated on Class I where it recovers the code's `0.03 rho - 10` to within 0.3 m (fit slope 0.02996, intercept -10.59 vs code 0.03 / -10.0). Class II digitized samples: 1000→8.6, 1500→18.9, 2000→29.2, 2500→39.5, 3000→49.8. The implementation (8.95 / 18.84 / 28.73 / 38.61 / 48.5) is **below** the raster by ≤1.3 m, i.e. the conservative side. The real defect was that the two constants were un-named and easily misread as an endpoint; they are now named class constants with the interpretation spelled out and regression-tested.

### D6 — foundation mesh (guard rebuilt)

The audit's stated mechanism ("the perimeter term can dominate for long thin footprints") is **backwards**. `R = rho/(4 r_e) + rho/P`: an elongated plan has *more* perimeter, hence a *smaller* rho/P term, hence a **falsely low** resistance. Since `R/plate = 1 + 2/S` for every footprint, an "R exceeds k x plate bound" test cannot discriminate shape at all — it fires on perfect squares (1.564x at S=1.128). The guard was therefore built on the scale-invariant shape ratio `S = P/(2 sqrt(pi A))` (=1 circle, 1.128 square, 2.39 for 9:1), disclosing for S > 2.0 that the value is below the equant reference for the same area. Worked case, A = 50 m2, rho = 100: square gives 9.80 ohm, 400 m strip gives 6.52 ohm — a **33 % understatement**. The resistance value is disclosed, never silently clamped.

---

## 2. Changes to product code

`services/calculation-engine/aegislps_engine/touch_step.py`
- `prospective_step = V(0) - V(1)` (was `V(1) - V(2)`); `V(0) = GPR` added to the trace.
- formula_trace now reports the maximum step and names the rejected value.
- Module docstring records the IEEE 80-2013 Cl. 16.5.2 convention.

`services/calculation-engine/aegislps_engine/earthing.py`
- `TWO_LAYER_METHOD_LABEL`; exact `wenner_apparent_resistivity_two_layer` image-series solver with cancellation-free kernel and explicit convergence guard; `calculate_apparent_resistivity` delegates to it using the documented depth-of-influence identification; `apparent_resistivity_depth_limit()` evaluates the same model and returns `(deep_limit, true_lower)` where both are rho2.
- `evaluate_earthing_system` labels every two-layer run and discloses the model-scope limitation when a resistive lower layer is engaged by a deep electrode; it no longer asserts the fixed harmonic-mean error.
- `array_resistance_identical_rods` caps each pairwise mutual term at R1; engine warns when the cap binds.
- `get_iec_min_length_l1` constants extracted to named class attributes with the rise-vs-endpoint interpretation documented.
- Foundation branch: scale-invariant shape-ratio guard with quantified non-conservative disclosure.

No formula was replaced on the basis of an unverified claim; D1 and the D5 curve were deliberately **not** changed.

## 3. Test changes

| File | Change |
|---|---|
| `tests/test_touch_step_physics.py` | step expectations moved to the perimeter convention; new oracle test proving D(x) is maximised at x=0 and that the hazard verdict flips |
| `tests/test_multi_rod_mutual.py` | +3 tests: monotonicity/bound sweep (n=1..20 x 9 spacings), small-spacing saturation, cap warning |
| `tests/test_two_layer_apparent_resistivity.py` | deep-limit expectations updated to rho2; boundedness, monotonicity, method label, and model-scope warning pinned |
| `tests/test_two_layer_wenner_exact.py` | independent IEEE 81-2025 Annex G T1–T4 field-traverse oracle; exact asymptotes, uniform-soil identity, scale invariance, monotonicity, extreme contrast, convergence failure, and cancellation-safe kernel tests |
| `tests/test_minimum_length_l1_figure5.py` | +2 tests: rise-vs-endpoint identities, digitized-curve agreement with the conservative-side assertion |
| `tests/test_earthing_spd_earth_b3.py` | +1 test: D6 guard incl. threshold pinning at 9:1 (silent) and 25:1 (disclosed) |
| `tests/test_earthing_ring_oracle.py` | new: elliptic closed form + exact strip double integral (D1 adjudication) |
| `tests/characterization/baseline/touch_step.json` | regenerated — the only engine whose outputs changed. `earth_rod_sizing.json` / `pv_module.json` were rewritten with identical values by the generator and were **restored** to avoid key-order churn |

## 4. Verification performed

1. **Full suite** after each fix (not only at the end): 1133 → 1136 → 1143 → 1146 → 1149 → 1170 passed, with the failure count never exceeding the 2 pre-existing environmental failures.
2. **Invariant sweeps** independent of the test fixtures: 5000 randomised touch/step cases (no violation of the step=max identity, the flag/margin consistency, or tol ordering); 1728 array configurations across rho x L x a x s x n (never above R1, never non-monotone); 1800 depth samples x 6 soil profiles (always inside [min, max] layer resistivity, monotone in depth); 120 000 l1 evaluations (no discontinuity, never below 5 m).
3. **Whole-program integrity**: API endpoints, UQ engine, diagnostics, DOCX reporting, BOM/DXF/IFC, optimization and PEEC consumers all pass (103 targeted tests); `run_aegislps` / `oracle_audit` import and run; both changed modules compile.
4. **Mutation testing** — each defect reintroduced to prove the new tests bite:

| mutation | tests failing |
|---|---|
| revert D2 to V(1)-V(2) | 4 |
| remove D4 cap | 3 |
| remove D3 disclosure | 2 |
| perturb D5 Class II rise | 6 |
| disable D6 shape guard | 1 |

Sources restored byte-identical afterwards (verified by `diff`).

## 5. Residual, disclosed

- D5 depends on a graphical source. The retained curve is conservative against the best available oracle (the raster) and its constants are now unambiguous; if a tabulated edition of Figure 5 is ever obtained, only the two class constants need revisiting.
- Graph-reading tolerance (±0.5 m for l1, ±1.5 deg for Figure 1) remains an inherent limitation of a graphical primary source.
- The 2 `test_distribution.py` failures are environmental (Python 3.11 vs the packages' `>=3.12` requirement) and are unchanged from the baseline.

---

# Round 2 — remaining work after D1–D7

The audit's own §4 and the defect register both flagged items that were "not adjudicable"
or left open. This round closed the ones that were actionable and re-verified the rest.

## 3. H4 — mutual rod resistance omitted the ground-plane image (FIXED)

**This was the largest outstanding physics defect: the code silently dropped a real term.**

Derivation. Two vertical rods of length L with tops flush at the ground surface, spacing s.
With uniform current leakage, the mutual resistance is

```
R_m = rho/(4 pi L^2) * (I_dir + I_img)
I_dir = int_0^L int_0^L dz1 dz2 / sqrt(s^2 + (z1-mz2)^2) = 2[L asinh(L/s) - sqrt(L^2+s^2) + s]
I_img = int_0^L int_0^L dz1 dz2 / sqrt(s^2 + (z1+z2)^2)
      = 2L asinh(2L/s) - sqrt(s^2+4L^2) - 2L asinh(L/s) + 2 sqrt(s^2+L^2) - s
```

The shipped code used `rho/(pi L^2) * [bracket]`, which is the direct term only — it sets
`I_img := I_dir`. That is a **two-fold** error: it omits a real physical term *and* it
re-uses the direct integral in its place, so the sign of the approximation error is not
obvious from inspection alone.

**Measured asymptotics** (rho = 100, L = 10, from the closed forms; the earlier draft of
this section quoted `I_img/I_dir` values as if they were shares of the total and had the
s-direction inverted — both corrected here, and now pinned by tests in
`tests/test_multi_rod_mutual.py`):

| s / L | s (m) | I_img / I_dir | I_img share of total |
|---|---|---|---|
| 0.01 | 0.1 | 0.160 | 13.8 % |
| 0.05 | 0.5 | 0.244 | 19.6 % |
| 0.1 | 1.0 | 0.308 | 23.6 % |
| 0.5 | 5.0 | 0.592 | 37.2 % |
| 1.0 | 10.0 | 0.767 | 43.4 % |
| 10 | 100 | 0.995 | 49.9 % |
| → inf | → inf | → 1 | → 50 % |

So the true statement is **I_img/I_dir = 0.160–1.000, i.e. the image term is 13.8 %–50 %
of the total**, rising with spacing and saturating at exactly one half in the far field.
(The earlier "23 %–76 % of the total" conflated the ratio with the share *and* ran the
wrong way: at s = L the ratio is 0.767 but the share is 43.4 %.) The direct term is the one
that diverges logarithmically as s → 0, which is why the image share is *smallest* for
close rods, not largest. Because `R_m` enters the array combination with a positive sign,
every multi-rod array resistance was **over-stated**.

Verification, three independent ways:

| check | result |
|---|---|
| closed form vs 2-D adaptive quadrature | agrees to 5+ decimals at s = 0.5 … 1e7 |
| `R_m(10)` vs the independent erdep pair coefficient 1.3027 | 1.313986 (+0.87 %; the old form 1.487017 was +14.15 %) |
| `R_2(10)` vs erdep 6.4378 | 6.461413 (+0.37 %; the old form 6.547929 was +1.71 %) |
| `F(2)` vs the erdep pair factor 1.113 at s=L | 1.1132 (was 1.1281); IEEE 142-2007 Table 4-6 = 1.16 |
| far-field `R_m` vs `rho/(2 pi s)` | exact to O((L/s)^2) |

Direction of change: array resistances go **down** (e.g. 4x3 m rods at 5 m: 10.68 → 10.60 ohm;
5x3 m at 6 m: 9.65 → 9.60 ohm). Fewer rods may now be required for a given target. This is
the physically correct answer, not a relaxation: the missing term was real.

### Numerical stability (found during verification)

Both integrals are O(L^2/s) for s >> L while their closed forms subtract O(s) quantities. The
naive evaluation loses ~7 significant digits by s/L = 3e4 and the image term can go negative.
Both are now evaluated in cancellation-free form using `sqrt(x^2+k) - x = k/(sqrt(x^2+k)+x)`.
Accuracy is machine-precision (<= 8e-16) from s = 0.5 m to s = 1e7 m. A regression test
asserts this against quadrature at nine spacings, because the failure mode is silent.

### Consequence for the test suite

`tests/test_earthing_c4b_compliance.py` contained an "independent oracle" that embedded the
**same defective image-free formula** — it validated the code against a copy of itself, exactly
the test-integrity failure the audit warned about. It now uses the image-corrected expression.

## 4. H9-a — Cs clamp was silent (FIXED)

`C_s = 1 - 0.09(1 - rho/rho_s)/(2h+0.09)` was clamped to `[0.1, 1.0]` with no disclosure.

* The **upper** clamp is real and load-bearing: when the surface layer is more conductive than
  the soil (rho_s < rho) Eq. (27) yields C_s > 1 (e.g. 1.3103 for rho_s=50, rho=100, h=0.1),
  but IEEE 80-2013 Clause 7.4 states the equation "is not applicable for top layer resistivity
  lower than the bottom layer resistivity". Capping at 1.0 discards a non-conservative uplift.
* The **lower** clamp is unreachable (the raw expression has floor 0.69 for rho_s >= rho).

Both now return a disclosure note, surfaced as `cs_clamp_note` on the result and as a
`C_s guard: ...` line in `formula_trace`, naming the unclamped value, the reason, and the
correct method (multilayer soil analysis per IEEE 80-2013 13.4.2.4). No silent substitution.

## 5. Risk tables verified line-by-line (audit §4 gap, CLOSED)

The audit could not re-verify the tabulated values in `risk_factors.py`. They are now checked
against the bundled `docs/62305-2-2024.md`:

| table | verdict |
|---|---|
| B.3 `P_LPS` (1 / 0.2 / 0.1 / 0.05 / 0.02 / 0.01 / 0.001) | **exact match**, incl. both LPS-I variants |
| B.4 `P_S` (1 / 0.5) | **exact match** |
| B.5 `r_p` (1 / 0.5 / 0.2) | **exact match** |
| B.6 `r_f` (1, 1e-1, 1e-3, 1e-1, 1e-2, 1e-3, 0) | **exact match**, all 7 rows |
| B.7 `P_SPD` per source S1–S4 x LPL, plus "better than LPL I" 1e-4/5e-5/1e-5 | **exact match** |
| C.2 losses | **match**. Cross-checked two independent ways: (a) Table C.2 row 2 reads `10^-2 - 10^-1` twice, i.e. L_T range then **L_D range 10^-2 - 10^-1**, so the code's L_D = 10^-1 is the correct upper bound; (b) the four Annex F worked examples ("low loss zone" x2, "normal loss zone" x2, "high loss zone") independently reproduce L_T = 10^-2, L_F1/L_F2 = 2e-2 / 5e-2 / 1e-1 and L_O1/L_O2 = 1e-4 / 5e-4 exactly. Rows 1, 3 and 4 are single-zone examples where L_D is marked not applicable (no direct-stroke exposure), which is why L_D appears only in the row-2 range. |

No fabricated or transposed constants were found. To avoid overstating the source, the `p_spd` docstring and validation error now name only Table B.7's S1–S4 categories; they no longer assert an unverified Clause B.5 NOTE 2 mapping from S1 to S1a/S1b behaviour.

## 6. V1–V15 spot re-verification (audit §1, CLOSED)

Independently recomputed rather than trusted:

| # | check | result |
|---|---|---|
| V1 | s = (ki/km) kc l at ki=0.08, kc=1, km=1, l=8 m | 0.640 m exactly |
| V2 | Heidler peak vs IEC nominal | 200.25 kA vs 200 (0.13 %); 49.99 vs 50 (0.02 %) |
| V5 | k50 = 0.116, k70 = 0.157 | exact |
| V6 | C_s Eq. (27) at rho=100, rho_s=3000, h=0.1 | 0.700000, matches hand calc |
| V7 | protected radius, R=20, h=10, z=0/2/5/8 | 17.3205 / 8.6027 / 4.0918 / 1.3205 |
| V8 | Dwight rod | 33.4927 vs closed form 33.4927 |
| V9 | array superposition n=1..10 | exact to 1e-12 at every n |
| V11 | l1 knee continuity and monotonicity, classes I and II | continuous; monotone over 1..3000 ohm.m |
| V12/V13 | P_B = P_S P_LPS r_p r_f = 0.01; B.7 lookups; boundaries raise | all pass |
| V3/V4/V14 | LEMP SF, induction, UQ convergence | covered by 397 passing tests |

Two apparent V-failures during this sweep were **my probe's error, not the code's**: I called
the rolling-sphere function with h=8 instead of the documented h=10, and I evaluated the
Heidler waveform with `I*eta` when the code correctly uses `I/eta` (which reproduces the
10/350 and 0.25/100 shapes to 0.2 %). Both re-checked correctly.

## 7. Verification performed in round 2

1. Full suite after every edit; final 1264 passed / 1 xfailed / 2 environmental failures
   (the two `test_distribution` wheel-build tests, which require Python >= 3.12 while the
   sandbox interpreter is 3.11.2 — environmental, unrelated to any change here).
2. Property sweeps: 10 560 array configurations (never above R1, monotone in n and s),
   2000-spacing stability sweep, 4000-sample monotonicity in s, far-field asymptote.
3. Mutation testing — every new guard reintroduced to prove the tests bite:
   image-free revert (6 failures), naive radical grouping (1), Cs disclosure removed (1),
   R1 cap removed (3). Sources restored byte-identically (verified by `diff`).
4. Whole-program: 98 consumer tests (API, UQ, reporting, DOCX, rod sizing, optimization,
   BOM/PEEC/nodal), `run_aegislps` + `oracle_audit` import and run, all engine modules compile.
5. Characterization baselines: only the three that legitimately depend on array resistance
   changed (`earthing.json`, `earth_rod_sizing.json`), plus `touch_step.json` for the new
   `cs_clamp_note` field. `pv_module.json` was re-touched with identical values by the
   generator and restored to keep the diff honest. Every changed value was inspected
   individually and traced to the intended fix.

## 8. Remaining disclosed assumptions and follow-up closure

* **D3/D7 is FIXED at source (2026-12-06 follow-up).** Replaced the former exponential
  interpolation (whose deep limit was the harmonic mean) with the exact two-layer Wenner
  image series in `EarthingEngine.wenner_apparent_resistivity_two_layer`. The conjugate
  evaluation avoids cancellation; a convergence cap raises rather than silently truncating.
  IEEE Std 81-2025 Annex G Table G.1 supplies four measured traverses (T1–T4) and the two
  fitted models used as field-data oracles. The new `tests/test_two_layer_wenner_exact.py`
  pins uniform-soil identity, both exact layer asymptotes, scale invariance, contrast bounds,
  Annex G traverse reproduction, and the measured survey-scatter tolerance. Electrode-depth
  resistivity now delegates to the exact model using the IEEE 80-2013 Clause 13.3 depth-of-
  influence identification; `apparent_resistivity_depth_limit` evaluates that same model and
  returns rho2. The result still carries the model-scope label and, for a resistive lower layer
  engaged by a deep electrode, a caveat that the equivalent-resistivity grounding model does
  not replace a layered-earth Green's-function resistance calculation. This is no longer a
  disclosure of the known harmonic-mean defect. The targeted D3/D7 suite passes; full-suite
  result is recorded after the post-fix whole-program run.
* `peec_thermal.py` `initial_temperature_c = 20.0`: the literal "20 °C" is not in
  `docs/62305-1-2024.md`. Retained as a stated reference-ambient assumption, not a cited value.
* `nodal.py` single-frequency model remains experimental and is not an IEC 62305-3 method.
* `spd_coordination.py`: IEC 62305-4:2024 C.2.4 is a narrative description of coordinated and
  entrance-only SPD arrangements, not a two-port transfer-function calculation; no C.2.4
  equation was omitted. The current engine implements the Annex C.2.3 protection-level checks.
  C.2.6 now has a distinct service-topology screening module and API, documented in §10; its
  evidence is explicit user attestation and it does not inspect installation or calculate
  transient impedance. Annex C.2.3.5 `U_i` automation is **closed** — see §9.
* Separation rules: Clause 6.3.1's bonded-network exemption is now an explicit project-level
  user attestation (`bonding_network_iec_62305_4_5_3_installed`), not inferred from geometry.
  When asserted, the result is zero required distance with WARNING status and a trace stating
  that the installed network's IEC conformity was not independently verified. The separate
  NOTE 1 roof exemption likewise requires a point-level explicit attestation.
* Figure 1 / Figure 5 remain graphical readings (+-1.5 deg / +-0.5 m) by the nature of the
  source; Figure 5's constants are now named and regression-tested against the digitized curve.

## 9. Annex H induced voltage — Clause C.2.3.5 `U_i` automation (CLOSED)

`docs/62305-4-2024.md` was already bundled and had never been mined for this. Clause C.2.3.5
points at Annex H, which is present at lines 4331–4500 (Eqs. H.1–H.3, Tables H.1–H.3, and the
explicit h = 0 / q = 0 zeroing conditions). `DEEP_REVIEW_LEAD_FINAL` listed `U_i` as an
unquestioned caller-supplied number; it is now computed.

New module `services/calculation-engine/aegislps_engine/induced_voltage.py`:

| element | implementation |
|---|---|
| Table H.1 | `q` by LPL: I → 10.0, II → 7.5, III → 5.0, IV → 5.0 kV/m² |
| Eq. (H.1) | `h = q · ln[(d + l_o)/d] / ln[(d + w)/d]` (kV/m; no /1000, since I is in kA) |
| Eq. (H.2) | `l' = w · ln[(d + l_o)/d] / ln[(d + w)/d]` — the `l_o` in numerator and denominator cancels; it is *not* dropped |
| Eq. (H.3) | `U_i = k_c · k_s · (h·l' + h·l_eq)`, with `l_eq` the down-conductor length |
| Table H.2 | `k_c` = 1.0 (1 down conductor), 0.66 (2), 0.44 (3 or more) |
| Table H.3 | `k_s` = 1 (unshielded), 1e-4 (solid shield), 0.12·w (mesh); product over multiple shields |
| zeroing | every stated condition: h → 0 for a mesh narrower than 0.1 m, q → 0 for conductors in one cable, `U_i = 0` for twisted live/PE |

`EquipmentWithstand.from_annex_h(...)` composes this into the SPD coordination check with an
explicit `which_source="max" | "S1" | "S2" | "S3"` selector, so the governing Annex H term is
named rather than buried in a max().

Hand verification (LPL I, l_p = 10 m, l_o = 20 m, w = 5 m, d = 1 m, I = 50 kA, 4 down
conductors): h = 71.670379 kV/m, l' = 8.495902 m, l_eq = 18.495902 m, k_c = 0.44,
**U_i1 = 408.287349 kV, U_i2 = 1500.0 kV, U_i3 = 927.925793 kV**, `u_i_max` = 1500.0 kV
(S2 governs). With `live_and_pe_twisted=True`, `U_i = 0` exactly. All matched to < 1e-12.

50 tests in `tests/test_annex_h_induced_voltage.py`: table lookups and every invalid-input
path, all three equations against hand calculations, LPL–q scaling, k_c proportionality,
shielding attenuation, C_e applied to H.2 only, every zeroing condition, the
`active_conductors_same_cable` case reducing **only q** (not h), `from_annex_h` source
selection, C.1 integration, and the zeroing disclosure.

## 10. Separation rules — Clause 6.3.1 Eq. (5) and NOTE 1 (CLOSED)

Both were carried in `docs/KNOWN_ISSUES.md` H2 as "unimplemented by design". The primary
source is bundled, so "by design" was not a good enough answer.

* **Eq. (5)**, Clause 6.3.1 general approach:
  `s = (k_i/k_m) · (k_c1·l_1 + k_c2·l_2 + … + k_cn·l_n)`. Selected by supplying
  `SeparationPoint.segments`; Eq. (6) remains the default so no existing caller changes
  behaviour. A segment without `k_c` falls back to the project Table 13 value **with a
  warning**.
* **NOTE 1**: "The length, l, along the air termination can be disregarded in structures with
  continuous metal roof acting as a natural air-termination system." `SeparationRouteSegment`
  is now a typed, strictly validated model; a segment's `along_air_termination: true` is accepted
  only when the parent `SeparationPoint.continuous_metal_roof_natural_air_termination` is
  explicitly attested true. The property is not inferred from the geometry. Exclusion is named
  in the trace and warned. If *every* segment is excluded the call raises rather than silently
  returning s = 0.

Hand verification: LPL I, air, segments k_c = 0.44 × 4 m + 0.66 × 6 m → 0.08 × 5.72 =
**0.4576 m**; with a 5 m roof segment excluded → 0.08 × (0.66 × 6) = **0.3168 m**. Both exact.
Typed-domain and API tests now also verify the roof attestation, strict booleans, engine-boundary
model checks, and Clause 6.3.1's separate bonded-network case. An explicit project-level
`bonding_network_iec_62305_4_5_3_installed=true` returns required separation 0 m with a WARNING
status and a trace that states the network-conformity assertion is not independently verified;
no geometry-based inference is made. Targeted verification: `tests/test_separation_eq5_multisegment.py`
and `tests/test_api_endpoints.py` pass together (51 tests). Existing Eq. (5)/Eq. (6) equations
and the 4/4 injected mutation checks (drop k_i/k_m, drop k_c weighting, disable NOTE 1, skip
NOTE 1 recompute) remain unchanged.

## 11. H4 docstring correction (self-inflicted, found by verification)

While restating H4's omitted-image magnitudes, the docstring shipped in this pass was found to
be wrong in **two** ways, and both are now fixed and test-pinned:

1. It ran the s-axis backwards, claiming the image share grows as s → 0. It does not: the
   *direct* integral is the one that diverges logarithmically at close spacing, so the image
   share is smallest for close rods. Correct values (L = 10 m): share = 13.8 % at s = 0.01 L,
   19.6 % at 0.05 L, 23.6 % at 0.1 L, 43.4 % at s = L, → 50 % in the far field; `I_img/I_dir`
   runs 0.160 → 1.000.
2. It quoted the old form's error against the wrong baseline. The old shipped expression was
   `rho/(2πL²)·I_dir`; at s = L it gives R_m = 1.487017, i.e. **+14.15 % vs the erdep
   reference** 1.3027 (+13.2 % vs the corrected value), and R_2 = 6.547929, i.e. **+1.71 %
   vs erdep** 6.4378 (+1.34 % vs corrected). The audit's original 14.1 % / 1.71 % / 1.1281
   figures were right; a reconstruction with a `rho/(πL²)` prefactor is what produced the
   spurious 126 %.

The lesson is recorded because it is the same class of error the audit exists to catch: a
cross-check assembled from a remembered formula can invent a defect as easily as miss one.
Both sets of figures are now asserted in `tests/test_multi_rod_mutual.py`
(`test_docstring_share_*`, `test_docstring_image_free_overshoot_figures`), so the prose cannot
drift from the code again.

## 12. Round 3 state (historical, before the D3/D7 source replacement)

* Suite at the end of Round 3: **1264 passed, 1 xfailed, 2 failed** (both environmental `test_distribution`).
* `docs/KNOWN_ISSUES.md`: H2, H4, H9(a), H9(b) each carry a dated `CLOSED 2026-12-06` entry
  with the verification that closed them.
* Nothing in this pass was deferred as "unimplemented by design" while a bundled primary
  source covered it.

## 13. Final follow-up — exact two-layer Wenner model and whole-program verification

### D3/D7 source correction

The final implementation is `EarthingEngine.wenner_apparent_resistivity_two_layer`, with
reflection coefficient `k = (rho2-rho1)/(rho2+rho1)` and the exact four-electrode Wenner image
series. Its kernel uses the rationalized square-root difference, `math.hypot`, sequential
division for subnormal-range stability, and a bounded convergence loop that tests a remainder
bound (alternating-series bound for negative k; geometric bound for nonnegative k) and raises
on failure rather than treating a small current term as proof of convergence.
`calculate_apparent_resistivity` delegates to this model; the depth-limit API evaluates the same
model and its asymptote is rho2. The warning condition now correctly keys off the physical
contrast (`rho2 > rho1`) and electrode penetration (`depth > h`), rather than comparing rho2 to
a numerical approximation of itself.

`tests/test_two_layer_wenner_exact.py`: **51 passed**. Besides analytic invariants, it pins the
published T1–T4 traverses against both fitted Annex G models, verifies the data-derived scatter
floor, checks the cancellation-free kernel down to a representable subnormal value, exercises
strong positive/negative contrast, high-resistivity overflow handling, argument guards, and
explicit non-convergence. Mutation checks: replacing the rationalized kernel by direct
reciprocal-root subtraction is caught by the kernel oracle, and replacing the remainder-bound
criterion with the old term-only cutoff fails the high-contrast precision oracle.

### Table and snapshot integrity

Tables B.3, B.4, B.5, B.6, B.7, and C.2 have exact line-by-line value pins against the bundled
IEC 62305-2:2024 source. In `p_spd`, unsupported S1a/S1b interpretation language was removed;
only the tabulated S1–S4 source categories are asserted. The characterization baseline's
earthing scenarios use single-layer `SoilLayerModel(rho_upper_ohm_m=100.0)` inputs, and none
contains a two-layer scenario; therefore the D3 model fix cannot alter those snapshots. No
snapshot was regenerated to hide a discrepancy. The changed earthing/risk/touch snapshots from
the earlier remediation are covered by the full baseline-snapshot tests.

### Final verification (2026-12-06)

* Targeted risk/table + two-layer suites: **400 passed** before the final kernel subnormal and
  high-resistivity overflow assertions; the exact-model file then passed **51/51** after the
  numerical guard and validation cases were completed.
* Full program after the separation-attestation modernization: **1331 passed, 1 xfailed, 2 failed**. Both failures are the known distribution
  wheel-build tests: this sandbox runs Python 3.11.2 while package metadata requires Python
  >=3.12. The captured failure is the interpreter-version rejection, unchanged from prior runs;
  no calculation, API, reporting, characterization, or domain test failed. The existing
  Starlette/httpx deprecation warning is non-failing.
* Whole-program integrity: `compileall` succeeded for calculation engine, domain model, API, and
  reporting packages; `git diff --check` was clean; characterization snapshot tests passed as
  part of the full suite, including API and DOCX/report consumers.

## 14. Separation schema modernization and exemption closure (2026-12-06 follow-up)

The previously disclosed Clause 6.3.1 bonding-network case is now supported without unsafe
geometry inference. `Project.bonding_network_iec_62305_4_5_3_installed` is a strict boolean
attestation, default false. When true, the engine returns required separation 0 m and a WARNING
status, with null equation-coefficient fields because no separation equation was evaluated. The
formula trace makes clear that the caller's installed-network conformity claim is not
independently verified. DOCX/PDF rendering labels coefficients as not applicable and preserves
WARNING status; DOCX includes the attestation caveat in its report body. The NOTE 1 roof path is separately guarded by the strict
`SeparationPoint.continuous_metal_roof_natural_air_termination` attestation.

As a modernization and input-integrity improvement, free-form `list[dict]` route segments were
replaced by exported `SeparationRouteSegment` Pydantic models with `extra="forbid"`, strict
boolean validation, and finite-positive length/coefficient validation. The calculation engine
re-checks the nested model and attestation types at its trust boundary to reject mutated or
Pydantic-bypassed payloads. Engine annotations now use `Mapping[str, ConductorNode]` for the
node lookup. Ruff import ordering was applied to the touched engine/domain modules; targeted
Ruff import checks, `compileall`, and `git diff --check` pass.

Verification loop:

* The first typed-model test run exposed expectation differences because validation correctly
  moved from the calculation layer to the Pydantic domain boundary; test assertions were updated
  to pin the intended earlier rejection, then the targeted suites passed.
* Mutation check: disabling the project-level exemption branch caused both the domain-engine
  and API exemption oracles to fail; restoring source returned both to green.
* `tests/test_separation_eq5_multisegment.py` + `tests/test_api_endpoints.py`: **51 passed**.
* Final whole program after API and report disclosure: **1331 passed, 1 xfailed, 2 failed**. The only failures remain the two
  distribution wheel tests blocked by this runner's Python 3.11.2 versus the repository's
  Python >=3.12 package requirement. No other test failed.

Standards-scope correction: IEC 62305-4:2024 C.2.4 is arrangement guidance, not a defined
(two-port transfer-function) calculation. C.2.6 is now screened from explicit service-topology
inputs by the separate module in §10; physical verification of bonding, shielding, SPD ratings,
and transient impedance remains an engineering/site-inspection responsibility.

## 10. IEC 62305-4:2024 Clause C.2.6 multi-service topology screen

Added `services/calculation-engine/aegislps_engine/spd_multiservice.py` and the
`POST /api/v1/calculations/spd-multiservice` endpoint. The typed input requires at least two
explicit service ports, strict boolean installation attestations, unique port identifiers,
and earthing-point identifiers for metallic ports. The engine screens (a) additional SPDs on
metallic non-power services when a metallic power service has an SPD, with the standard's
internal-origin/isolation-interface cases treated as possible exemptions requiring review;
and (b) different earthing points at ports of the same equipment against the C.2.6 listed
exceptions: attested equipotential bonding, bonded internal shielding/ducting, the stated
single-conductor/ring-electrode arrangement, or a multiservice SPD with declared applicable
S1/S3 withstand coverage. The risk/applicability selection remains an engineering input.

Results distinguish `PASS`, `WARNING`, and `NON_COMPLIANT`, enumerate required/missing SPD
ports and applied exceptions, and disclose that user-provided facts are not independently
verified. This is a topology screen only: it does not measure continuity or transient
impedance, test SPD coordination, or certify compliance. It is deliberately separate from the
existing single-service SPD coordination calculation.

Verification: `tests/test_spd_multiservice_c26.py` plus `tests/test_api_endpoints.py` —
**29 passed**. Engine/API route smoke check, `compileall`, isolated Ruff import checks on new
module/tests, and `git diff --check` passed. The follow-up Rule 1 distance-dependent SPD work
and full-suite outcome are recorded in §11.

## 11. Distance-aware SPD Rule 1 screen (IEC 62305-4:2024 C.2.3.1)

`EquipmentWithstand` now accepts optional, validated
`equipment_distance_from_entrance_spd_m`. `SPDCoordinationEngine` applies the C.2.3.1.2
80% `U_w` limit at distances <=10 m and the existing conservative 50% `U_w` screen beyond
10 m. The exactly-10 m boundary uses the <=10 m provision. If distance is omitted, the
historic 50% fallback is retained for backward compatibility. The Annex H factory accepts
and preserves the same distance input. Rule 1 diagnostics now report the factor actually
used. The listed <=10 m safety-margin exceptions and alternative >10 m arrangements are not
represented or inferred; 80% at short distance remains conservative if an exception applies,
and 50% remains the default conservative screen for long/unknown distance.

Verification: 3 new direct/end-to-end Rule 1 tests and an API boundary test were added in
`tests/test_spd_coordination_annex_c.py`; the SPD coordination, multi-service, and legacy
earthing/SPD focused suites passed (**55 passed**). Characterization baseline was updated only
for the newly serialized optional field. Whole suite: **1358 passed, 1 xfailed, 2 failed**;
the only failures are wheel tests blocked by Python 3.11.2 versus package metadata requiring
Python >=3.12. `compileall`, Ruff checks under the repository's configured lint exceptions,
and `git diff --check` passed. The full suite was run after baseline correction.

## 12. Annex A.4 service-line collection area and factor correction

Replaced the unexplained 8 m-per-metre collection-area multiplier for buried/telecom lines in
`ComprehensiveRisk2024Engine.evaluate_risk` with `IncomingServiceLine.collection_area_m2()`:

- Eq. (A.10): `A_L = 40 * L_L`.
- Table A.2: `C_I = 1` aerial, `0.3` buried, `0.01` buried cable entirely within meshed earthing.
- Clause A.4 NOTE 3: ordinary buried cable with rho > 400 ohm.m uses
  `A_L = 0.6 * sqrt(rho) * L_L`.
- Table A.3 `C_T` and Table A.4 `C_E` multiply line collection area; the former shared
  structure factor `C_D` is no longer misused as service-line `C_E`.

Routing, buried-soil resistivity, `C_T`, and `C_E` are represented explicitly. Telecom routing
omitted defaults to aerial (`C_I=1`, the maximum Table A.2 factor); omitted `C_T` and `C_E`
default to 1.0. Defaults are disclosed in the new `ComprehensiveRiskResult.calculation_notes`
field. Buried-line omitted resistivity discloses the Table A.2 rho=400 ohm.m basis and the
Clause A.4 NOTE 3 caveat. `transformer_present` remains for schema compatibility but is not
used to infer separated transformer windings or claim `C_T=0.2`.

Independent tests pin A.10, each Table A.2 route, the high-rho formula, C_T/C_E multiplication,
line aggregation and N_L, strict input validation, API serialization, and assumption disclosure.
Focused risk + baseline + API verification passed (**404 passed** across the combined focused
run). Whole suite: **1373 passed, 1 xfailed, 2 failed**; the only failures remain wheel builds
blocked by Python 3.11.2 versus Python >=3.12 metadata. `compileall`, isolated Ruff checks under
repository-equivalent exceptions, and `git diff --check` passed.

## 13. Annex B Eq. (B.2) touch/step probability P_AT

`risk_factors.p_at_touch_step` evaluates `P_AT = P_LPS × P_am × r_t × P_TWS` from IEC
62305-2:2024 Annex B Eq. (B.2), Tables B.1–B.3, and Annex B Notes 1–2. Both risk engines now
use P_AT in `R_A`; the prior `P_LPS`-only `R_A` and standalone `C_TWS=0.2` loss multiplier are
removed. Measures and surfaces are explicit, strict identifiers; default values are disclosed.
The Annex B.2 restriction is applied: Table B.1/B.2 measures receive no reduction without an
LPS or explicit natural-LPS measure. TWS credit uses `max(FTWR, 1-POD_x)` at a supplied lead
time, and requires all three numeric performance fields and a user-cited data source. A TWS
presence boolean without product performance data leaves `P_TWS=1` and gives no credit.

Independent factor-level tests cover each Table B.1/B.2 selection, multiplication, unprotected
case, natural-LPS eligibility, TWS maximum and missing-data behavior, strict invalid input,
model validation, engine R_A calculation, calculation-note disclosures, and HTTP serialization.
Updated legacy `R_A` expectations and regenerated the risk characterization snapshots from the
engine. Focused risk/factor/line/API/baseline tests: **419 passed**. Latest full suite:
**1389 passed, 1 xfailed, 2 failed**; both remaining failures are the package wheel builds that
require Python >=3.12 while this environment runs Python 3.11.2. Ruff format/import/rule checks,
`compileall`, and `git diff --check` pass. These checks do not close the pre-existing undocumented
service-line `R_M/R_U/R_V/R_W/R_Z` multiplier issue; the broader comprehensive-risk line terms
remain unverified and may understate risk.

## 14. Fail-safe R1 acceptance status while component coverage is incomplete

The previous status strings could label a structure `ACCEPTABLE` using an incomplete component
sum. `RiskManagementEngine` reports only R_A/R_B/R_C and omits other Table 3 components. The
comprehensive engine sums eight terms, but the R_M/R_U/R_V/R_W/R_Z factors remain unsupported:
R_M/R_Z event frequencies are not fully represented, service-line probabilities do not yet
implement their full Annex B products, and hardcoded 0.1/0.5/0.2 multipliers remain unexplained.
The bundled standard identifies the relevant component equations in Table 3 and Annexes A/B; it
does not establish those code constants.

Both result models now return `risk_assessment_complete=false`, null acceptance (`risk_acceptable`
or `is_r1_acceptable`), and an `INDETERMINATE` status. Existing numeric component outputs remain
available for diagnostic continuity, but the comprehensive calculation notes explicitly label
the eight-term sum provisional and its mitigation suggestions preliminary. No value is relabeled
as compliant or non-compliant based only on that partial sum. API regression tests cover the
nullable field and status for both endpoints, and the risk characterization snapshots were
authoritatively regenerated. Focused risk, baseline, API, reporting, and dependent calculation
suites: **433 passed** (one existing Starlette/httpx deprecation warning). Whole suite:
**1389 passed, 1 xfailed, 2 failed**; the only failures are the distribution wheel builds,
blocked because this environment is Python 3.11.2 while package metadata requires Python >=3.12.
Ruff format/import/rule checks, `compileall`, and `git diff --check` pass. The fail-safe status
change does not resolve the underlying missing Annex A/B component formulas.
