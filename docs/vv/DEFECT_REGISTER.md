# AegisLPS / Lightnin — Defect Register (Independent V&V)

- Branch: `arena/bbc0e4ed-lightnin`
- Baseline commit: `120f205f20729a2044e1038442e371f184c5d75d`
- Created: 2026-12-12 (Phase 2 line-by-line review, in progress)
- States used: `OPEN` | `FIXED` | `FAILED` | `BLOCKED` | `NOT APPLICABLE` | `OUT OF SCOPE`

Verification states for release items follow the task rules: `VERIFIED`, `FAILED`,
`BLOCKED`, `NOT APPLICABLE`, `OUT OF SCOPE`.

Severity scale: **S1** safety-critical wrong engineering result · **S2** incorrect/
incomplete standards implementation with disclosure · **S3** disclosure/traceability
gap · **S4** cosmetic/process.

---

## D-001 — IEEE 80 touch-voltage coefficient was incorrectly changed from 1.5 to 5.1

| Field | Value |
|---|---|
| Severity | S1 |
| State | CORRECTED in working tree (2026-12-12); full release verification pending |
| File | `services/calculation-engine/aegislps_engine/touch_step.py`; `tests/test_touch_step_physics.py`; `tests/test_touch_lemp_uq_b4.py` |
| Function | `TouchStepEngine.evaluate` → `u_touch_tol` |
| Re-audit revision | `a43b2890595b470b9b399112ebde0a230b34dd83` |
| Incorrect prior claim | The earlier Phase 6 entry declared 5.1 the tolerable-touch coefficient and changed the implementation and tests from 1.5 to 5.1. That claim was based on a garbled OCR line and was wrong. Preserve this row as historical evidence, not as a valid oracle. |
| Correct equation | IEEE 80 shock-duration touch limit: `E_touch = (1000 + 1.5·C_s·ρ_s)·k_t`; step limit remains `(1000 + 6·C_s·ρ_s)·k_t`. Two foot resistances of `3·C_s·ρ_s` in parallel produce `1.5·C_s·ρ_s`; 5.1 occurs in a distinct Thevenin touch-circuit impedance expression and is not the tolerable-limit coefficient. |
| Extract limitation | `docs/80-2013.md` is OCR-corrupted at the equation lines (1607/1617); the nearby 5.1 Thevenin term is not interchangeable with the tolerable-voltage equation. The bundled extract is not accepted as sole proof where its equation layout is garbled. |
| Independent regression case | `C_s=0.7`, `ρ_s=3000 Ω·m`, `t_s=0.5 s`, 50 kg gives `E_touch=680.80 V`; the hemispherical screen with `GPR=5000 V`, `r_e=2 m` gives prospective touch `1666.67 V`, hence `touch_hazard_controlled=False`. The previous 5.1 implementation returned 1921.0 V and incorrectly reported the case controlled. |
| Disposition | Restored coefficient 1.5 and tested the equation. IEEE Std 80-2013 HTML source (on main at source commit `2d0454e`, Scope 1.1) explicitly states that quantitative analysis of lightning surges is beyond scope. The endpoint identifies as an AC grounding-fault screen and sets `lightning_surge_assessment_supported=False`; it now also discloses that its prospective voltages use a simplified hemispherical GPR/equivalent-radius model, not an IEEE 80 grid/mesh-voltage design analysis, and does not issue a compliance verdict. |
| Status | FIXED in current working tree; targeted tests pass. Full suite / static gates are recorded in `docs/vv/INDEPENDENT_AUDIT_2026-12-12.md`; final release remains NOT VERIFIED. |

---

## D-002 — `comprehensive_risk.py` eight-component risk uses unverified fixed multipliers

| Field | Value |
|---|---|
| Severity | S2 (disclosed) |
| State | PARTIALLY RESOLVED / BLOCKED (2026-12-12 source-feasibility review) |
| File | `services/calculation-engine/aegislps_engine/comprehensive_risk.py` |
| Function | `ComprehensiveRisk2024Engine.evaluate_risk` |
| Commit | `120f205f20729a2044e1038442e371f184c5d75d` |
| Finding | `r_m = nd·0.1·pspd_s2·l_c`; `r_u = nl·p_lps·l_a·0.5`; `r_v = nl·p_b·l_b·0.5`; `r_w = nl·pspd_s3·l_c·0.5`; `r_z = nl·0.2·pspd_s4·l_c·0.5`. Fixed multipliers 0.1/0.5/0.2 are not traced to IEC 62305-2:2024 Table 3. Table 3 defines e.g. `R_M1 = N_M·P_M·P_e·L_M1`, `R_U = (N_L+N_DJ)·P_U·P_UT·L_U`, `R_Z = N_I·P_Z·P_e·L_Z1` etc. (verified from `docs/62305-2-2024.md` lines 1545–1600). Also `l_a = 1e-2·t_occ` hardcoded L_T=1e-2 regardless of `loss_category`. This historical Table C.2 value description was based on the earlier OCR interpretation and is superseded by D-019's 2026-12-12 visual verification; the current category mapping uses the checked Table C.2 values. |
| Disclosure | Engine self-labels `INDETERMINATE`, `risk_assessment_complete=False`, `is_r1_acceptable=None`, and identifies unavailable components. No false pass is emitted. |
| Disposition | Remove fabricated fixed multipliers; retain unsupported components as NOT CALCULABLE until required event rates, Annex B line/structure probabilities, exposure terms, risk zones, and zone losses are represented and independently verified. The supplied Annex B equations were reviewed against the current API; missing site data are not determined by the standard and cannot be safely defaulted. |
| Status | PARTIALLY RESOLVED — fabricated values removed. Current Priority 1 work changes `total_risk_r1`/`risk_r1_loss_of_life` to `None` whenever any applicable Table 3 component is unavailable, and keeps the R_T comparison indeterminate. Two limited Table 3 terms now calculate only with explicit inputs: R_AD requires exposed-person hours, and R_C1 requires equipment exposure hours for P_e and explicit C_LD topology from Table B.9. API and equation regressions cover both and total-null propagation. D-002 remains BLOCKED for complete Table 3 calculation and independent verification; see `IEC_62305-2_COMPONENT_FEASIBILITY.md`. **2026-12-23:** the complete Table 3 calculation is available in `zoned_risk.py` with Annex F as published oracles (C-29); these two endpoints remain partial by design. |

---

## D-003 — `risk.py` L_T hardcoded `1e-2·t_occupancy`

| Field | Value |
|---|---|
| Severity | S2 (disclosed) |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/risk.py` |
| Commit | `120f205f20729a2044e1038442e371f184c5d75d` |
| Finding | `L_T = 1e-2 · t_occupancy` with comment "kept unchanged per Step 2.5 scope". Same hardcoded-L_T issue as D-002; engine honestly reports `INDETERMINATE (partial R1 components only)`. |
| Disposition | Align with loss-category-driven Table C.2 value in Phase 6 completion of the risk path. |
| Status | RESOLVED — risk.py + comprehensive_risk.py source L_T from the visually checked Table C.2 category mapping and apply the occupancy factor. All four category values are covered by regression and engine tests; overall risk engines remain partial/indeterminate. |

---

## D-004 — Earthing flat-strip model not implemented (disclosed boundary)

| Field | Value |
|---|---|
| Severity | S2 (disclosed scope gap) |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/earthing.py` |
| Finding | `STRIP_MODEL_BOUNDARY_NOTE = "round-conductor equivalent (k = 2 - ln 2); flat-strip model not implemented"`. Horizontal electrodes are modelled with the round-conductor-equivalent Sunde form; the width-based flat-strip form (k=1) is absent. Test `tests/test_earthing_ring_strip.py:272` asserts the disclosure text. |
| Disposition | Either implement the flat-strip form with independent oracle, or keep as explicit OUT OF SCOPE item in COMPLIANCE_MATRIX. Do not claim flat-strip support. |
| Status | RESOLVED — Disposition: `not calculable` RETAINED (IEEE 142 Table 4-5 strip formulas image-only; multiple incompatible strip formulas exist — RESEARCH_BIBLIOGRAPHY External Sources). No code change. |

---

## D-005 — Annex H shielded-structure k_c missing the "/2" of Table H.2

| Field | Value |
|---|---|
| Severity | S2 |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/induced_voltage.py` |
| Function | `InducedVoltageEngine.evaluate` (shielded branch) |
| Commit | `120f205f20729a2044e1038442e371f184c5d75d` |
| Finding | For a shielded structure the code sets `kc = ks_coefficient(...)` (i.e. `K_S1`), but IEC 62305-4:2024 Table H.2 states shielded structure: `k_c = K_S1 / 2`. |
| Independent evidence | `docs/62305-4-2024.md` line ~4466: Table H.2 row `k  = K /2` under "Shielded structure" (OCR: `k  = K /2` with `S1` subscript). |
| Effect | U_i1 = 0.7·h·k_c·k_s2·l_eq is 2× the tabulated value for shielded structures (conservative direction, but incorrect). |
| Disposition | Apply /2; add independent oracle test from Table H.2. |
| Status | RESOLVED — induced_voltage.py: shielded kc = ks_coefficient/2.0 per Table H.2; oracle test_shielded_structure_kc_is_half_ks1 hand-computes U_i1; 52 annex-H tests green. |

---

## D-006 — Annex H q = 0 condition list wrongly includes "risk assessment does not require an LPS"

| Field | Value |
|---|---|
| Severity | S2 (non-conservative in a narrow condition) |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/induced_voltage.py` |
| Function | `InducedVoltageEngine.evaluate` — `q_zero_reasons = list(h_zero_reasons)` |
| Commit | `120f205f20729a2044e1038442e371f184c5d75d` |
| Finding | IEC 62305-4:2024 Annex H gives two SEPARATE lists: h = 0 includes "the risk assessment does not require the installation of an LPS"; q = 0 does NOT include that item (it ends with "the active conductors are in the same cable"). The code copies the whole h-list into q-list, so `lps_required_by_risk_assessment=False` incorrectly zeroes q (and U_i2). |
| Independent evidence | `docs/62305-4-2024.md` lines ~4425–4445: the two "It is possible to assume…" lists differ exactly in the last item (LPS vs active-conductors-same-cable). |
| Effect | U_i2 = 0 when only the no-LPS condition holds — non-conservative (understates induced voltage). |
| Disposition | Split the lists exactly as printed; regression test with `lps_required_by_risk_assessment=False` alone expecting q ≠ 0. |
| Status | RESOLVED — q_zeroes rebuilt independently (four shielding conditions + same-cable); no-LPS excluded; test_no_lps_condition_zeroes_h_but_not_q asserts u_i2=1500 kV. |

---

## D-007 — Annex H shield model conflates k_s1 (structure/zone) and k_s2 (circuit) into one parameter

| Field | Value |
|---|---|
| Severity | S3 (model scope / disclosure) |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/induced_voltage.py` |
| Finding | Table H.3 gives one `k_s1 = k_s2` column for "some copper shields", but k_s1 screens the STRUCTURE/ZONE grid while k_s2 screens internal CIRCUIT shields (H.2/H.3 text). The single `shield_type`/`n_shields` input sets `ks1 = ks2 = single**n_shields`, applying the multi-shield product rule (stated only for k_S2) to k_s1 as well. Combined structure+circuit shielding cannot be expressed. |
| Effect | Results for mixed shielding configurations are misrepresentable; product applied to k_s1 may understate U_i (non-conservative) when only one shield layer exists physically. |
| Disposition | Either split inputs into structure-shield and circuit-shield parameters, or disclose the limitation in result notes and COMPLIANCE_MATRIX. |
| Status | RESOLVED — structure_shield_type/_mesh_width_m (k_s1) and circuit_shield_type/_mesh_width_m (k_s2) inputs added; legacy shield_type fallback disclosed; role-separation oracle test added. |

---

## D-008 — PEEC thermal material constants do not match cited IEC 62305-1:2024 Table D.2

| Field | Value |
|---|---|
| Severity | S1 (wrong engineering result vs cited source) |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/peec_thermal.py` |
| Function | `PEECThermalEngine.MATERIAL_CONSTANTS`, `evaluate_thermal_and_electrodynamic_stress` |
| Commit | `120f205f20729a2044e1038442e371f184c5d75d` |
| Finding | Constants deviate from Table D.2 (`docs/62305-1-2024.md` L2016–2030): mild steel ρ0 1.50e-7 vs 1.20e-7, α 4.5e-3 vs 6.5e-3, γ 7800 vs 7700, Cw 460 vs 469; aluminium ρ0 2.82e-8 vs 2.9e-8, α 4.03e-3 vs 4.0e-3, Cw 900 vs 908; stainless α 1.0e-3 vs 0.8e-3, γ 7900 vs 8000. Copper matches exactly. Eq. (D.7) formula itself matches. `max_temp` limits (300/200/400/500 °C) are NOT in Table D.2/D.3 and have no cited provenance. |
| Independent oracle | Table D.3 temperature-rise table (`docs/62305-1-2024.md` L2030+): mild steel 25 mm² @ W/R=2.5 MJ/Ω → 211 K (IEC constants reproduce 211.2 K; code constants give 249.4 K, **+18 %**); aluminium 25 mm² @2.5 → 52 K (IEC constants 52.1 K; code 51.1 K); copper 16 mm² @10 → 309 K (code 309.1 K ✓). |
| Effect | Steel Δθ overstated ~18 % (conservative); aluminium slightly understated (non-conservative, ~2 %); results do not reproduce the standard's own Table D.3; `max_permitted_temp_c` is unsourced. |
| Disposition | Replace constants with Table D.2 values; add Table D.3 golden-case regression tests for all four materials; source or quarantine `max_temp` limits. |
| Status | RESOLVED — Table D.2 constants exact (Al 2.9e-8/4.0e-3/2700/908; steel 1.2e-7/6.5e-3/7700/469; SS 7.0e-7/0.8e-3/8000/500); max_temp → caller-supplied max_permitted_temperature_c (None → TEMPERATURE_RISE_ONLY_NO_LIMIT_SUPPLIED); Eq (D.7) oracle hand-computed in test. |

---

## D-009 — Unsourced engineering constants in PEEC fastener model; over-claiming status words

| Field | Value |
|---|---|
| Severity | S3 |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/peec_thermal.py` |
| Finding | (a) `max_holder_force_n = 500.0` ("typically <= 500 N per clip") has no cited source. (b) `status = "COMPLIANT_SAFE"` claims compliance from a material-temperature comparison only. (c) Equal current split `i1 = i2 = i_peak/2` is disclosed but the resulting `peak_repulsive_force_n_per_m` and fastener pitch inherit that assumption without a warning field. |
| Disposition | Attribute or remove the 500 N constant; rename status to a non-claiming label (e.g. `WITHIN_THERMAL_LIMIT` / `THERMAL_LIMIT_EXCEEDED`); add assumption to result warnings. |
| Status | RESOLVED — fastener pitch only with caller-supplied `fastener_holder_capacity_n`; without product capacity input → NOT CALCULABLE. IEC 62561-4:2017 HTML (main source commit `2d0454e`) confirms generic 200 N lateral and 50 N axial component type tests, but these do not establish installed-holder capacity. The former 500 N default is removed; `i1=i2` equal-sharing is disclosed; `COMPLIANT_SAFE` → `WITHIN_USER_SUPPLIED_LIMIT` / `LIMIT_EXCEEDED` / `TEMPERATURE_RISE_ONLY_NO_LIMIT_SUPPLIED`. |

---

## D-010 — Global `np.random.seed` mutation in optimizer

| Field | Value |
|---|---|
| Severity | S3 (reproducibility hygiene) |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/optimization.py` L277 |
| Finding | `np.random.seed(inp.random_seed)` seeds the process-global NumPy RNG; all sampling then uses global `np.random.*`. Any other consumer of global RNG in the same process (tests, future code) becomes order-dependent. `uq_engine.py` already uses an isolated `default_rng`. |
| Disposition | Switch to a local `np.random.default_rng(seed)`; keep the deterministic trajectory (re-baseline characterization snapshots if the stream changes — with evidence). |
| Status | RESOLVED — np.random.seed replaced with local np.random.RandomState (identical legacy MT19937 stream, no global mutation); mutation-test anchors updated to rng.rand(). |

---

## D-011 — UQ engine: unsourced km distribution; "RELIABLE" status; mislabeled confidence bound

| Field | Value |
|---|---|
| Severity | S3 |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/uq_engine.py` |
| Finding | (a) `km ~ Uniform(0.85, 1.0)` has no provenance statement (IEC Table 12 km values are 1.0/0.5/0.7 — the distribution matches no tabulated medium); the kc distribution is labelled a modelling assumption but km is not. (b) `status = "RELIABLE" if prob_violation < 5.0` — a 5 % screening threshold with no source, and "RELIABLE" over-claims what a Monte Carlo of an assumed-input model can establish. (c) insight text calls `p95_r_earth` a "95% confidence upper bound" — it is a 95th percentile of the simulated distribution (aleatory quantile), not a confidence bound (epistemic). (d) `_LPS_KI_MAP` duplicates the ki constants also held in `StandardsRepository` (currently consistent — duplication risk). |
| Disposition | Disclose km provenance or replace; rename status; fix percentile/confidence wording; source ki from StandardsRepository. |
| Status | RESOLVED — km provenance disclosed (modelling assumption; Table 12 discrete only); RELIABLE/UNRELIABLE → PASS_BELOW_5_PERCENT_SCREENING_THRESHOLD / WARNING_VIOLATION_AT_OR_ABOVE_5_PERCENT_OF_SAMPLES; threshold labelled non-IEC; p95 wording → aleatory quantile; _LPS_KI_MAP single-sourced from StandardsRepository. |

---

## D-012 — `bom_engine.py` fabricated clause/table citations and invented maintenance frequencies

| Field | Value |
|---|---|
| Severity | S1 (false traceability in a user-facing report) |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/bom_engine.py` |
| Commit | `120f205f20729a2044e1038442e371f184c5d75d` |
| Findings | (a) Docstring "IEC 62305-3 Table E.2 Periodic Maintenance Schedule" — 62305-3:2024 has no Annex E and no Table E.2 (tables are 1–13, A.1, D.1). (b) `clause="IEC 62305-3 §E.7.2"` ×3 — real content is **§D.7.2 (D.7.2.2 frequency, D.7.2.4 visual)**. (c) `clause="IEC 62305-4 §E.7.3"` — real content is **IEC 62305-4:2024 §9.3.2.2** (SPD status indicator, L1345–1363; which itself points to 62305-3 Clause C.6/D.7). 62305-4 Annex E is "Lightning current sharing using simulation modelling" with Figure E.7 — not an inspection clause. (d) Frequency scheme Class I/II = 1 yr visual / 2 yr electrical, Class III/IV = 2/4 yr is **not in D.7.2.2**, which offers: visual 1 yr + complete electrical 3 yr (selectable); complete every 2 yr if visual not done yearly; severe-weather 6 mo/1 yr; explosion-risk 1 yr/1 yr; sensitive buildings complete yearly. (e) Fastener pitch `dc_len_total / 0.8` (0.8 m) matches no Table D.1 value (1 000 mm / 500 mm depending on arrangement and conductor type). (f) Bonding criterion "≤ 0.2 ohm" is real but scoped: 62305-3 §D.5.3.5.2.2 — resistance between air-termination system and equipotential bonding bar for RC natural components (4-lead, ~10 A), not "all joints and bonding points". (g) SPD BOM ratings (I_imp 25 kA, I_n 20 kA, I_max 40 kA) and 10 %/5 % length waste factors are hardcoded project-independent examples with no disclosure. (h) Earth-rod quantity = `down_conductor_count` can emit a single-rod Type A arrangement, contradicting 62305-3 §5.4.2.2 (≥ 2 electrodes) enforced elsewhere in `earthing.py`. |
| Independent evidence | `docs/62305-3-2024.md` TOC L205–212 (no Annex E), L4642+ (D.7.2), L2880+ (Table D.1), L3456 (0,2 Ω in D.5.3.5.2.2), L4657+ (D.7.2.2 frequencies); `docs/62305-4-2024.md` L124 (Annex E title), L1345+ (9.3.2.2). |
| Disposition | Correct all clause strings to verified references; implement D.7.2.2 frequencies as selectable per the standard's actual wording (not class-invented); fix fastener pitch to Table D.1; scope the 0.2 Ω criterion; disclose or parameterize BOM example items; enforce ≥2 earth rods. |
| Status | RESOLVED — Inspection schedule → §D.7.2.2 (1 yr visual / 3 yr complete, all classes); 0,2 Ω scoped to §D.5.3.5.2.2; 10 Ω scoped to §5.4.2.2 Figure-5 exemption; §E.7.x citations removed; Table D.1 fixing centres (1 000 mm) replace 0.8 m pitch; SPD counts labelled placeholders; assumptions_notes added; docx fallback schedule corrected. |

---

## D-013 — Mesh method compliance incomplete vs §5.2.2.4; wrong clause cited; +25 % allowance missing

| Field | Value |
|---|---|
| Severity | S2 |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `packages/geometry/aegislps_geometry/mesh_method.py` |
| Commit | `120f205f20729a2044e1038442e371f184c5d75d` |
| Findings | (a) Docstring cites "Section 5.2.3" — mesh method is **§5.2.2.4** (§5.2.3 is flashes to the side of tall structures). (b) `is_fully_compliant`/`status="COMPLIANT"` is decided from only conditions (a-partial: perimeter flag) and (b) mesh size; §5.2.2.4 conditions **(c) two distinct metal routes to earth**, **(e) metal installations at earth potential needing protection**, and (f) are not evaluated at all. (c) Table 2 +25 % single-dimension allowance (with unchanged perimeter) not implemented — e.g. Class I cell 6.25 m × 3.75 m (perimeter preserved) is wrongly flagged non-compliant (conservative direction). (d) Protrusion check implements only the D.5.2.6.1 "higher than 0,3 m" criterion; the other three trigger criteria (area > 1,0 m², length > 2,0 m, within 1 m of ridge/edge) and the "not protected by an air termination" precondition are missing. |
| Independent evidence | `docs/62305-3-2024.md` L876–900 (5.2.2.4 a–f), L807–808 (Table 2 +25 % note), L3055–3067 (D.5.2.6.1 four criteria). |
| Disposition | Implement full 5.2.2.4 condition set or relabel result as partial screen (`PARTIAL_SCREEN` not `COMPLIANT`); add +25 % rule; add remaining fixture criteria; fix clause number. |
| Status | RESOLVED — mesh_method.py: §5.2.3 → §5.2.2.4; conditions a–f evaluated-or-disclosed (unevaluated_criteria); Table 2 +25 % one-dimension perimeter-preserving rule implemented; §D.5.2.6.1 four fixture criteria; status COMPLIANT/NON_COMPLIANT → PASS/FAIL scoped. |

---

## D-014 — DOCX report integrity seal is a hardcoded constant, presented as a verified HMAC

| Field | Value |
|---|---|
| Severity | S1 (false integrity/security claim in a generated deliverable) |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `packages/reporting/aegislps_reporting/docx_renderer.py` L46, L654–655; caller `services/api/aegislps_api/main.py` L560–561 |
| Commit | `120f205f20729a2044e1038442e371f184c5d75d` |
| Finding | `render_docx_report(..., checksum: str = "3a0e5fd34a07fd3d21fbce074f84f612060e7174")` — every API-generated DOCX (`POST /api/v1/reports/docx`) omits `checksum`, so the report prints `SHA-256 HMAC Checksum: 3a0e5fd3… | Verified Tamper-Evident`. The constant is not an HMAC of any content, is 40 hex chars (SHA-1 length, not SHA-256's 64), and `ProjectIntegrityEngine` (proper keyed HMAC-SHA256, fail-closed) exists but is not wired into report generation. Docstring claims "Cryptographic HMAC-SHA256 digital integrity checksum seal". |
| Independent evidence | API call site passes only `optimization_result`; default argument in renderer; `integrity.py` requires `AEGISLPS_INTEGRITY_KEY` and is never called from the report path. |
| Effect | Every DOCX report carries a fabricated "Verified Tamper-Evident" seal. |
| Disposition | Compute the real keyed HMAC over the serialized report inputs at generation time (or omit the seal when the key is unavailable — fail closed); remove the constant default; fix tests that enshrine the constant. |
| Status | RESOLVED — docx_renderer fake default digest removed (checksum None → NOT COMPUTED); API docx endpoint seals with real keyed HMAC (fails closed 503 without key); seal reworded (integrity check, not signature). |

---

## D-015 — Report metadata missing: source SHA, input/profile hashes, reproduction instructions, edition-level standards identification

| Field | Value |
|---|---|
| Severity | S2 (Phase 6.9 report requirements) |
| State | RESOLVED (2026-12-12 Phase 6) |
| Files | `packages/reporting/aegislps_reporting/report_renderer.py`, `docx_renderer.py` |
| Finding | Neither renderer includes: software/source commit SHA, standards-profile hash, input-data hash, reproduction instructions, or edition-level identification beyond "IEC 62305:2024 Suite" / "IEC 62305-3:2024". No `NOT APPLICABLE`/`OUT OF SCOPE`/`INSUFFICIENT INPUT` result states (PDF has PASS/FAIL/WARNING only). PDF report still labels all standards parameters "unverified prototype baseline values" (stale vs actual verification state). DOCX versions are hardcoded strings (`v1.0.0-alpha.1`, `Rev 01 (Draft)`). |
| Disposition | Add version/SHA/hashes/reproduction block and full status vocabulary in Phase 6 reporting work. |
| Status | RESOLVED — Prototype disclaimers → scope notice (verification ≠ certification); provenance section (input SHA-256 fingerprint, caller provenance, reproduction); API _report_provenance() fills source revision + repository editions; PDF status vocabulary maps NOT_CALCULATED/FAILED/UNVERIFIED explicitly. |

---

## D-016 — GUI presents fabricated/misleading values and unscoped compliance badges

| Field | Value |
|---|---|
| Severity | S1 (fabricated numbers displayed as results) / S2 (badge wording) |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `apps/web/src/App.tsx` |
| Commit | `120f205f20729a2044e1038442e371f184c5d75d` |
| Findings | (a) Report snapshot shows `SHA-256 HMAC Checksum: 3a0e5fd34a07fd3d21fbce074f84f612060e7174` — a constant presented as the project checksum (same fake as D-014). (b) `Separation Clearance: PASSED (+0.35m margin)` — margin value hardcoded regardless of actual result. (c) `Protection Level: Class {lpsClass} (ki=0.08, Sphere Radius R=20m)` — ki/R shown as Class I values for every class. (d) `Earthing Resistance: 1.83 ohm (Type B Ring)` placeholder shown as fact when uncomputed; `(Compliant < 10 ohm)` unscoped compliance claim. (e) Badge `COMPLIANT (PASS)`/`VIOLATION DETECTED` derived from `pass_compliance`, which is `false`-ish for non-determinable results — warnings/status not surfaced. (f) UQ tab labels P95 as "95% Confidence" (perpetuates D-011). |
| Disposition | Replace all hardcoded values with computed/placeholder states; reword badges to scoped comparison results with full status vocabulary; wire real checksum or omit. |
| Status | RESOLVED — (a) fake SHA-256 line removed (now states the server-side keyed-HMAC requirement); (b) report snapshot uses the real `safety_margin_m` from `calcResult`; (c) ki derived per class from IEC 62305-3:2024 Table 11 (0.08/0.06/0.04) with the Table 2 sphere radius already in the model; (d) earthing line shows the measured value with the no-universal-limit disclosure (placeholder "1.83 ohm (Type B Ring)" removed); (e) badge vocabulary changed to scoped SEPARATION: PASS/FAIL/REVIEW REQUIRED (WARNING) and the separation tab prints the engine status string; (f) UQ labels changed to "P95/P99 (percentile of the simulated distribution)". Additionally: silent console-only catches for UQ, DOCX and PDF now surface visible errors (with HTTP status checks on report downloads), and a new "Calculations (API)" tab exposes 18 previously unsurfaced endpoints via apps/web/src/calculationPresets.json — every preset is POSTed to the real API by tests/test_gui_calc_presets.py (HTTP 200 required). tsc, vitest (5/5) and vite build green. |

## D-017 — Earth-rod/pit status wording and unsourced sizing rules

| Field | Value |
|---|---|
| Severity | S3 |
| State | RESOLVED (2026-12-12 Phase 6) |
| Files | `earth_rod_sizing.py`, `earth_pit.py` |
| Findings | `status="SIZED_AND_COMPLIANT"` is compliance against a user-supplied target (default recommended 10 Ω), not a standard; `min_coating_um` (250/50 µm) asserted without the "IEC 62561-2 not verified" flag applied to diameters; inter-rod spacing rule `s ≥ 2L` unsourced; pit dimensions (320/300/250 mm) labelled "per IEC 62561-5" though not sourced from any bundled text; rod length assumed equal to treatment depth (undisclosed); corrosion/driveability claims (pH 3–10 etc.) unsourced vendor-style text. |
| Disposition | Source or reword per Phase 3 research; align status vocabulary with the brief's allowed states. |
| Status | RESOLVED for the generic source-coverage and wording defects; product/installation verification remains outside the code's evidence. Rod diameters are sourced from IEC 62305-3:2024 Table 8; IEC 62561-2:2025 HTML (main source commit `2d0454e`) supplies the applicable 70 µm radial copper-coated-steel and 50 µm hot-dip-galvanized solid-round coating criteria, reported as criteria only and not measured/certified for a selected product. IEC 62561-5:2023 HTML supplies H/M/L use classes and 30/15/4 kN type-test loads; the result suggests a class and explicitly requires manufacturer's declared rating/test evidence. EN 124 equivalence is removed. Pit dimensions remain indicative, backfill resistivity/density are product inputs with no invented material defaults, s=2L remains a modelling choice, and rod resistance status remains scoped to caller target. Remaining product/site evidence is not a defect in standards-source coverage and continues to limit engineering reliance. |

## D-018 — PV module prescriptive recommendations unsourced

| Field | Value |
|---|---|
| Severity | S3 |
| State | RESOLVED (2026-12-12 Phase 6) |
| File | `services/calculation-engine/aegislps_engine/pv_module.py` |
| Findings | Recommendations "bond … with 6 mm² Cu", "16 mm² Cu conductor", "Type 1 (Class I) DC SPDs" are hardcoded engineering prescriptions with no in-module clause citation (likely Table 5 / 62305-4 material but unproven at review time). Also "Isolated LPS achieved: No direct lightning current will enter PV framework" over-claims from a distance comparison. |
| Disposition | Verify against Table 5 / 62305-4 during Phase 3; cite or reword. |
| Status | RESOLVED — pv_module recommendations cite Table 10 (frame→bonding bar Cu ≥6 mm²) and Table 9 (bonding bar→earth Cu ≥16 mm²); isolation over-claim → scoped separation-satisfied statement; "Type 1 (Class I) DC SPD" → Class I (10/350 µs) SPD with IEC 62305-4/61643 basis + no-certification note. |

---

## D-019 — Table C.2 loss cells were misassigned from OCR; checked against supplied 2024 copy

| Field | Value |
|---|---|
| Severity | S2 |
| State | RESOLVED (2026-12-12; source verification record: `TABLE_C2_SOURCE_VERIFICATION.md`) |
| File | `services/calculation-engine/aegislps_engine/risk_factors.py`; risk outputs in `risk.py` and `comprehensive_risk.py` |
| Findings | The earlier OCR-based repinning assigned values to the wrong category rows, overlooked row-spanning cells, and misread the row/column assignments. The user-provided IEC 62305-2:2024 Table C.2 page was inspected by visual row/column position. All category values are now pinned; the shared high/normal `L_T`/`L_D` cells are used for both categories, while very-high `L_T` is 10⁻² and very-high `L_D` uses the merged upper default 10⁻¹; low `L_T` and `L_D` both use the range upper default 2×10⁻². |
| Policy | For range-valued populated cells, the implementation uses the table's recommended highest-value default. This is labeled as a default policy, not an obligatory site value. |
| Disposition | Replaced the prior OCR mapping with the visually checked row/column mapping and applied the recommended upper-bound default to ranges. All four categories have populated `L_T` and `L_D` values, including merged row-spanning cells. Regression expectations independently pin every category/factor, and engine tests confirm `R_A` is calculated and included for all four categories. The verification record stores source identity/hash and method but does not reproduce the copyrighted table. |
| Status | RESOLVED for Table C.2 transcription and code mapping. Overall risk assessment remains incomplete/indeterminate; this does not close other release blockers. **2026-12-23:** the low-row L_T/L_D reading was wrong; see D-033. |

---

## D-020 — GUI solver payloads rejected by the API (422/500), discovered by Phase 9 e2e

| Field | Value |
|---|---|
| Severity | S1 (Compute All Solvers silently produced no results for nodal/earthing/UQ) |
| State | RESOLVED (2026-12-12 Phase 9) |
| File | `apps/web/src/App.tsx` |
| Commit | found after `b5e47c9` |
| Findings | Real-browser e2e (`tests/e2e/gui_e2e.mjs`) against the live API exposed five GUI/API contract defects that the old console-only catches had hidden: (1) UQ payload missing required `ring_radius_m` → HTTP 422 every run; (2) nodal payload missing per-node `node_type` → 422; (3) nodal payload missing required `total_injection_current_a` → 422; (4) nodal segments missing required `cross_section_mm2`/`resistivity_ohm_m` → 422; (5) even with all fields, the GUI's two unconnected down-conductor branches form a singular admittance matrix → solver NaN → HTTP 500 "Out of range float values are not JSON compliant". Earthing payload also missing required `conductor_diameter_m` → 422. Additionally, the single shared error state meant a later successful call cleared an earlier failure, so errors could still vanish from the UI. |
| Disposition | Fix every payload to satisfy the API models; interconnect the nodal network (roof conductor + earth ring segments, Cu 50 mm² per IEC 62305-3:2024 Table 7); per-solver error states so one success cannot clear another solver's failure; visible banner under the header; e2e asserts zero solver-error banners and a CONVERGED nodal result. |
| Status | RESOLVED — UQ `ring_radius_m` derived from footprint; nodal nodes typed (`conductor`/`earth_point`), `total_injection_current_a` = Table 3 first-positive peak (200/150/100 kA by class), segments given Cu 50 mm² / 1.78e-8 Ω·m plus roof+earth interconnects (solver now CONVERGED, residual 2.7e-15 A); earthing given `conductor_diameter_m=0.01` and footprint-derived ring radius; `sepError`/`nodalError`/`earthError` states + header banner; all payload fixes validated by the 22-check real-browser e2e run (ALL PASSED) and HTTP-422 detection is asserted by check "no solver error banner". |


## D-021 — Simple risk engine omitted N_G-to-N_SG conversion in N_D

| Field | Value |
|---|---|
| Severity | S1 (non-conservative event-frequency input to a risk calculation) |
| State | FIXED in current working tree (2026-12-12); full release verification pending |
| File | `services/calculation-engine/aegislps_engine/risk.py` |
| Finding | `RiskManagementEngine` computed `N_D = N_G·A_D·C_D·10⁻⁶`, while IEC 62305-2:2024 Eq. (A.5) uses strike-point density `N_SG`. Annex A.1 derives `N_SG=k·N_G`; where the location-system factor is unavailable, the bundled extract states `k=2` can be assumed. The comprehensive engine already supported this conversion, but defaulted simple-engine results were half the comparable 2024 event frequency. |
| Independent reproduction | For `L=30 m`, `W=20 m`, `H=15 m`, `N_G=2.5 km⁻²·yr⁻¹`, `C_D=1`, `A_D=11,461.725 m²`; using default `k=2`, `N_D=5·11,461.725·10⁻⁶=0.0573086256 yr⁻¹`. The previous simple path returned 0.0286543128 yr⁻¹. |
| Disposition | Added validated `ng_to_nsg_factor` (default 2.0, explicit override for provider-supplied k), computes `N_SG=k·N_G`, and uses `N_SG` in Eq. (A.5). Independent unit and API assertions cover the default and explicit-factor cases; cross-engine default consistency is tested. |
| Limit | This fixes the event-frequency inconsistency only. The simple risk engine remains partial / indeterminate, and the D-019 correction does not verify its other factors or make the assessment complete. |
| Status | FIXED in current working tree; targeted tests pass. Full release remains NOT VERIFIED. |

## D-022 — IFC upload had no byte or entity-complexity bound

| Field | Value |
|---|---|
| Severity | S2 (unbounded user payload could consume disk, memory, and parser time) |
| State | FIXED AND CI-VERIFIED on `a6290b26aea16707e6c256e931d4fa34398dc834` (2026-12-12) |
| File | `services/api/aegislps_api/main.py`, `services/calculation-engine/aegislps_engine/ifc_importer.py` |
| Finding | `/api/v1/imports/ifc` previously read the entire uploaded file into memory and parsed an unbounded number of `IFCCARTESIANPOINT` entities. |
| Disposition | Limit the route's read to 10 MiB plus one detection byte and return HTTP 413 above the bound. Limit parser complexity to 100,000 Cartesian-point entities; raise a typed exception mapped by the API to HTTP 413 before allocating the point-match list. Both are documented as operational resource bounds, not engineering assumptions. |
| Verification | `tests/test_ifc_upload_limits.py` checks oversized upload → 413, point-count over limit while under byte limit → 413, and valid within-limit round-trip. Focused suite: 35 passed; full Python suite: 1475 passed, 2 skipped, 1 xfailed. Full CI including GUI e2e passed on exact commit `a6290b26aea16707e6c256e931d4fa34398dc834`, run [#50795836308](https://github.com/hajianamir/Lightnin/actions/runs/50795836308). |
| Limit | Multipart decoding occurs in the framework before endpoint execution; these checks bound application-side file reading and IFC parser work, not an upstream proxy's raw request-body/spool storage. Internet-facing deployments still require an upstream request-body cap. |

---

## D-023 — Annex H k_c ignored an explicitly declared structure shield

| Field | Value |
|---|---|
| Severity | S2 (U_i1 overstated, 33× in the audit case) |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/calculation-engine/aegislps_engine/induced_voltage.py` |
| Finding | `k_c` was selected from the legacy `shield_type` before `structure_shield_type` was resolved. `structure_shield_type="mesh"`, w = 0.5 m, n = 1 gave k_c = 1.0. |
| Evidence | IEC 62305-4:2024 Table H.2: shielded structure k_c = K_S1/2 = 0.12 × 0.5 / 2 = 0.03. |
| Disposition | Resolve both shield roles first and select k_c from the structure role. |
| Verification | `test_kc_follows_the_resolved_structure_shield`. |

---

## D-024 — n_shields product applied to k_S1

| Field | Value |
|---|---|
| Severity | S3 (U_i2/U_i3 understated for n_shields ≥ 2) |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/calculation-engine/aegislps_engine/induced_voltage.py` |
| Finding | The `n_shields` exponent was applied to k_S1 and k_S2. |
| Evidence | IEC 62305-4:2024 Table H.3 NOTE defines the multi-shield product for k_S2 only. |
| Disposition | k_S1 always uses one shield; `n_shields` affects k_S2 and is disclosed in the notes. |
| Verification | `test_n_shields_multiplies_k_s2_only` (U_i2, U_i3 change by k, not k²). |

---

## D-025 — Fastener pitch raised to 0.2 m when the holder needs less

| Field | Value |
|---|---|
| Severity | S2 (16× overload in the audit case) |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/calculation-engine/aegislps_engine/peec_thermal.py` |
| Finding | `max(0.2, capacity / (F/L))` turned an upper bound into a larger one: Class I, d = 0.05 m, 500 N holder returned 0.20 m, i.e. 8 000 N per holder. Rounding to 0.01 m could also round up. |
| Evidence | Hand calculation: 2×10⁻⁷ × (10⁵ A)² / 0.05 m = 40 000 N/m; 500 / 40 000 = 0.0125 m. |
| Disposition | Floor removed; result truncated to 0.1 mm, never rounded up; the 1.0 m ceiling is unchanged. The insight text says when the force governs. The stale statement that IEC 62561-4 is unavailable was corrected. |
| Verification | `test_fastener_pitch_never_exceeds_holder_capacity`: pitch × F/L ≤ capacity over 20 spacing/capacity cases. |

---

## D-026 — Benchmark exited 1 on an oracle the engine had withdrawn

| Field | Value |
|---|---|
| Severity | S3 |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `benchmarks/bench_core.py` |
| Finding | `risk_r1_finite` required a finite R1 although the fast path returns `None` by design (D-002/C-16). |
| Evidence | Audit run and reproduction on `b286c34`: exit 1, `r1: null`. |
| Disposition | Replaced by a hand-calculated R_B with an assertion that total R1 stays withheld, and by the Annex F house result (Table F.8). |
| Verification | Exit 0. `test_benchmark_oracles_stay_in_step_with_the_engines` runs the script inside pytest so it cannot go stale unnoticed. |

---

## D-027 — Heidler parameters attributed to Table A.1

| Field | Value |
|---|---|
| Severity | S3 (traceability; values were correct) |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/calculation-engine/aegislps_engine/lemp_engine.py`, `tests/test_lemp_engine.py`, `tests/test_lemp_heidler_physics.py` |
| Finding | IEC 62305-1:2024 Table A.1 holds the CIGRE statistical parameters. |
| Evidence | IEC 62305-1:2024 Annex B Table B.1 (Eq. (B.1): k, τ₁, τ₂, n = 10). |
| Disposition | Citations corrected. The C3 row in `docs/KNOWN_ISSUES.md` keeps its original text with a correction note. |
| Verification | Values unchanged; existing Heidler tests. |

---

## D-028 — Thin-rod formula returned a negative resistance

| Field | Value |
|---|---|
| Severity | S3 |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/calculation-engine/aegislps_engine/earthing.py` |
| Finding | `single_vertical_rod_resistance` returned −5.88 Ω for L = 0.005 m, a = 0.01 m, and implausibly low positive values just above L/a = e/4. |
| Evidence | The formula is Dwight's asymptote for L ≫ a. A rod lies inside the hemisphere of radius √(L² + a²), so R ≥ ρ / (2π√(L² + a²)). |
| Disposition | `ValueError` (API 422) whenever the formula falls below that bound (L/a below about 1.6), which also covers the negative range. Rod arrays inherit the guard. |
| Verification | `test_single_rod_formula_rejects_inputs_outside_the_thin_rod_domain`, `test_single_rod_resistance_is_never_below_the_enclosing_hemisphere`. |

---

## D-029 — P_S credited together with an LPS

| Field | Value |
|---|---|
| Severity | S2 (R_B understated 2× for concrete/metal-frame structures with an LPS) |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/calculation-engine/aegislps_engine/risk_factors.py` (`p_b`) |
| Finding | P_B multiplied the Table B.4 value P_S = 0.5 by P_LPS. Not in the 2026-12-23 audit report; found while matching Annex F. |
| Evidence | IEC 62305-2:2024 Table B.4 NOTE 1: with an LPS installed P_S = 1. Annex F: adding a class II LPS to the concrete office changes R_B from 5,770 to 0,577 (Tables F.21/F.23), a factor 0,1 = 0,05/0,5. |
| Disposition | `p_b` uses P_S = 1 when an LPS class is declared. Affects both existing risk endpoints. |
| Verification | `test_equation_b4_pb_product_all_combinations` (original oracle was `p_s(structure_type) * P_LPS * r_p * r_f` for every class); Annex F tests. |

---

## D-030 — Surface factor r_t dropped for structures without an LPS

| Field | Value |
|---|---|
| Severity | S3 (R_AT overstated 10²–10⁵ times) |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/calculation-engine/aegislps_engine/risk_factors.py` (`p_at_touch_step`) |
| Finding | B.2 NOTE 2 was applied to r_t as well as to P_am. NOTE 2 concerns protection measures; r_t describes the existing surface. |
| Evidence | Annex F, no LPS: R_AT = 0,036×10⁻⁵ on concrete (Table F.35 Z1), 0,002×10⁻⁵ on marble (F.21 Z1), ≈ 0 in the masonry house on linoleum (F.8). Without r_t the house would give about 10×10⁻⁵. |
| Disposition | r_t always applies; Table B.1 measures and TWS stay gated. |
| Verification | `test_annex_b2_note2_prevents_credit_without_lps_or_natural_lps` (original expectation 1.0, now 1e-5), `test_tws_credit_requires_applicability_actions_and_sufficient_lead_time` (original 1.0, now 1e-2), `test_unprotected_structure_r_at_matches_annex_f_table_f35`. |

---

## D-031 — P_AD credited measures without an LPS

| Field | Value |
|---|---|
| Severity | S2 (R_AD understated up to 10× with a warning notice) |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/calculation-engine/aegislps_engine/risk_factors.py` (`p_ad_direct_exposure`) |
| Finding | Table B.1 and TWS reductions were applied to R_AD for unprotected structures. |
| Evidence | IEC 62305-2:2024 Table 2 footnote h: for source S1, protection measures count only with an LPS or a natural LPS framework. |
| Disposition | Same gate as P_AT. |
| Verification | `test_p_ad_measures_need_an_lps_or_natural_lps`. |

---

## D-032 — K_S3 scaled twice by circuit length

| Field | Value |
|---|---|
| Severity | S3 (P_MS understated up to 4× at 50 m; helper was not yet used by an endpoint) |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/calculation-engine/aegislps_engine/risk_factors.py` (`k_s3_from_internal_wiring`) |
| Finding | With `loop_area_m2`, S/50 was multiplied again by l/100. Circuits longer than 100 m were not scaled up. |
| Evidence | IEC 62305-2:2024 B.6 NOTE 4: K_S3 = S/50 with S = w × l; Table B.10 footnote a refers to 100 m circuits. |
| Disposition | No second scaling; tabulated values scale with l/100 in both directions, capped at 1. |
| Verification | `test_k_s3_loop_area_already_contains_the_circuit_length`. |

---

## D-033 — Table C.2 low-loss L_T and L_D were the L_F range

| Field | Value |
|---|---|
| Severity | S2 (R_AD understated 5×, R_AT overstated 2× for low-loss zones) |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/calculation-engine/aegislps_engine/risk_factors.py` (`loss`) |
| Finding | The low row had L_T = L_D = 2×10⁻², the upper value of the neighbouring L_F1/L_F2 cells. This contradicts the D-019 record, which reported the low cells as separately populated ranges. |
| Evidence | (1) In `docs/IEC_62305-2-2024.html` the L_T and L_D cells carry `rowspan="4"` and so cover the low row. (2) Annex F labels zones "Low loss zone" with L_T = 10⁻² (Tables F.7, F.16, F.17, F.30, F.31) and L_D = 10⁻¹ (F.17, F.31). (3) Table F.21 R_AD = 2,259×10⁻⁵ is reproduced only with 10⁻¹. |
| Disposition | Low row set to L_T = 10⁻², L_D = 10⁻¹. The PDF page used for D-019 is not in the repository, so its visual reading could not be repeated. **Owner confirmed the corrected reading against printed p. 73 on 2026-12-23.** |
| Verification | `test_table_c2_populated_cells_match_provided_primary_copy` (original low-row expectation (2e-2, 2e-2)); Annex F tests. |

---

## D-034 — PEEC endpoint did not expose its optional limits

| Field | Value |
|---|---|
| Severity | S4 |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `services/api/aegislps_api/main.py` |
| Finding | `max_permitted_temperature_c` and `fastener_holder_capacity_n` existed in the engine but could not be sent through the API, so the API never returned a thermal verdict or a pitch. |
| Evidence | Audit finding 8. |
| Disposition | Both fields added as optional, validated (no booleans or strings; capacity > 0) and passed on. Included in the GUI preset as null. |
| Verification | `test_api_exposes_temperature_limit_and_holder_capacity`. |

---

## D-035 — GUI had no Class IV and showed WARNING as PASS

| Field | Value |
|---|---|
| Severity | S3 |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §17 |
| File | `apps/web/src/App.tsx`, `ProjectWizard.tsx`, `utils/lpsDisplay.ts` |
| Finding | Class IV was merged into III (R = 45 m). Opening a saved Class IV project displayed Class I values (k_i 0.08, R 20 m). The Separation tab and the report preview showed a WARNING result as PASS/PASSED. |
| Evidence | IEC 62305-3:2024 Table 2 (R = 60 m) and Table 11 (k_i = 0.04). |
| Disposition | One class table and one verdict helper feed every panel. WARNING is never a plain PASS; a shortfall with warnings reads "FAIL, REVIEW WARNINGS" (the sidebar previously hid it). Unknown classes in project files are rejected. |
| Verification | `lpsDisplay.test.ts`; browser checks for tab/badge agreement and Class IV in `tests/e2e/gui_e2e.mjs`. |

---

## D-036 — GUI results can belong to earlier inputs

| Field | Value |
|---|---|
| Severity | S3 |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §18 |
| File | `apps/web/src/App.tsx`, `utils/solverInputs.ts` |
| Finding | Finishing the project wizard calls `runAllCalculations()` before React applies the new state, so the solvers run with the previous project's inputs. Editing an input also leaves the old results on screen without marking them stale. |
| Evidence | Code reading: the callback closes over the previous render's state. |
| Disposition | `runAllCalculations` now takes an explicit `SolverInputs` object; the wizard passes its collected values directly instead of reading stale state. Every run records the inputs it used (`lastRunInputs`); when the displayed inputs no longer match, a `role="status"` banner and a `— STALE (inputs changed)` marker on the separation badge/tab tell the user to recompute. A run-sequence guard drops responses from superseded runs, and a thrown run does not claim its inputs as the results' input set. |
| Verification | `solverInputs.test.ts` (key changes on every field); browser checks in `tests/e2e/gui_e2e.mjs`: the wizard's automatic run must show required + margin = 1.5 m (the wizard clearance, not the 1.1 m default), editing a class must raise the stale banner, and a recompute must clear it. Reverting only `App.tsx` makes those browser checks fail. |

---

## D-037 — SPD decoupling check over-claimed pair energy coordination; no inductor/manufacturer path

| Field | Value |
|---|---|
| Severity | S3 (false assurance that a cascaded SPD pair is energy-coordinated) |
| State | FIXED (2026-12-23), local gates in RELEASE_REPORT §19 |
| File | `services/calculation-engine/aegislps_engine/spd_coordination.py` |
| Finding | Check 2 reported "satisfies energy coordination criteria" for any cable length ≥ 10 m and for *every* non-spark-gap Type 1 SPD regardless of length, and offered no way to represent the standard decoupling alternatives (decoupling inductor, manufacturer-tested coordinated pair): a spark-gap Type 1 with an inductor but < 10 m cable was still failed. |
| Evidence | Web research 2026-12-23 (RESEARCH_BIBLIOGRAPHY W4): IEC 61643-12's normative requirement is energy coordination of the specific device pair (its Annex F gives ~10 m of cable, ~1 µH/m, as informative decoupling guidance); ≥ 10 m alone does not verify coordination, and < 10 m with an inductor or a combined/coordinated pair can be compliant. Primary IEC 61643-12 text is not bundled in this repository, so this remains a screening rule, not a clause-verified claim. |
| Disposition | Two strict-boolean caller attestations (`decoupling_inductor_installed`, `manufacturer_energy_coordination_documented`) now satisfy the screen; the ≥ 10 m branch reports a met screening distance without claiming pair verification; non-spark-gap Type 1 entries state coordination is not verified by this screen. The < 10 m warning now lists the alternatives. |
| Verification | `test_spd_coordination_annex_c.py` §2 (6 tests incl. strict-bool rejection); reverting `spd_coordination.py` alone fails them. |

---

## D-038 … D-043 — Independent audit of 2026-12-26 (target `b286c34`) reviewed finding-by-finding

The external audit report (10 findings F-01…F-10) was re-verified against the bundled primary
sources (`docs/IEC_62305-*.html`, `docs/IEEE_80-2013.html`) and the live tree at `c8c2cf3`.
Each finding was independently recomputed before any code changed. Dispositions:

| Finding | Verdict on re-verification | Disposition |
|---|---|---|
| F-01 touch/step alias | **Confirmed** — `prospective_touch` and `prospective_step` were the identical expression; GPR unanchored input | **D-038 FIXED** (below) |
| F-02 Table C.2 | **Refuted** — rowspan parse of the bundled Table C.2 (two `rowspan="4"` cells) matches all 24 engine upper bounds; the audit shifted columns | No engine change. D-019/D-033 records stand |
| F-03 A.4 NOTE 3 ×10 | **Not sustained** — literal `0.6·√(ρ·L)` reading breaks continuity at ρ=400 (`12L` both sides) and NOTE 3 monotonicity; engines' `0.6·√ρ·L` is the continuous reading; C_I applied once | No engine change; ambiguity documented in §20 |
| F-04 steel Table D.3 | **Refuted by recomputation** — Eq. (D.7) with Table D.2 steel constants gives 211.2/911.7/1114.2 K, exactly the printed rows the engine reproduces; the audit's 56 K is copper's row. Only the copper row was test-pinned | Steel oracle rows added to tests (D-043) |
| F-05 mesh coverage | **Factually correct, was disclosed in code** (`coverage_certified=False`, face-count method) but the GUI-visible percentage is biased low on coarse meshes | **D-040 FIXED** (area-weighted sampled fraction added) |
| F-06 UQ inversion | **Refuted** — samples are required separations; `samples_s > d_target` ≡ actual < required, identical to `separation.py` semantics | No change |
| F-07 nodal earth V=0 | **Confirmed** — earth nodes pinned to 0 V, no per-branch grounding input | **D-039 FIXED** (below) |
| F-08 Cs Eq. (27) cap | **Mostly disclosed** (`cs_clamp_note`, docstrings) but the field itself conflated capped vs computed values | **D-042 FIXED** (`cs_eq27_applicable`) |
| F-09 Annex H l_eq | **Confirmed in part** — H.4 prints `l_eq = l_p + l_o` while its symbol list still defines `l_o′`; engine used H.2's `l_p + l′` for U_i3. The audit's "h ≈ 30 kV/m" note could not be located in the bundled text | **D-041 FIXED** (per-clause lengths, both exposed) |
| F-10 docs accuracy | (1) profiles "enforced" claim false — no caller; (2) docstring digit 4.0917→4.0918; (3) steel SF row mutation-blind in the heidler file (suite-level pin existed in induction tests — mutation-verified); (4) `_clamp_cs` floor claim wrong | **D-042/D-043 FIXED** |

- **D-038 — touch/step prospective model** (`touch_step.py`): touch and step are now computed
  from their own declared endpoints (`touch_stand_distance_m`, default 1.0 m;
  `step_stride_start_m`, default 0.0). GPR may be derived as `I * R_earth`
  (`fault_current_a` × `earth_resistance_ohm`); a declared GPR still wins with the I·R value
  disclosed as a cross-check. With both default conventions the intervals coincide on the
  hemisphere and the trace says so explicitly instead of aliasing silently. The IEEE 80
  AC-screen scope label is unchanged; no lightning-safety claim is made.
- **D-039 — nodal earth boundary** (`nodal.py`): `NodeIn.grounding_impedance_ohm` (optional,
  > 0) connects an earth node to remote earth through that impedance (floating potential,
  physical GPR) instead of the legacy 0 V Dirichlet pin. The boundary mode per earth node is
  reported (`earth_boundary_modes`, `earth_node_potentials_v`); Dirichlet use carries an
  explicit "not a physical ground-potential rise" warning.
- **D-040 — mesh coverage measure** (`mesh_rolling_sphere.py`): per-face `face_area_m2` and
  `sampled_protected_fraction` added; result gains `sampled_area_coverage_fraction` /
  `sampled_area_exposed_fraction` (area-weighted). The legacy face-count
  `coverage_percentage` is retained and labelled; `coverage_certified` stays `False`.
- **D-041 — Annex H H.4 length** (`induced_voltage.py`): U_i3 uses H.4's printed
  `l_eq = l_p + l_o` (`l_eq_s3_m`); U_i1 keeps H.2's `l_p + l′`. The printed inconsistency is
  disclosed in result notes when the lengths differ. One test oracle moved (S3 now dominates
  the BASE geometry max); the original H.2 expectations are preserved in the H.1 test.
- **D-042 — Cs applicability + clamp docstring** (`touch_step.py`): `cs_eq27_applicable`
  distinguishes an Eq. (27) evaluation from the conservative 1.0 cap when ρ_s < ρ (IEEE 80
  Cl. 7.4 declares Eq. (27) inapplicable there); `_clamp_cs` floor claim corrected (infimum 0
  as h → 0).
- **D-043 — docs/test pins**: README profiles claim corrected (registry data, not runtime
  enforcement); `rolling_sphere` reference digit fixed (4.0918); Table D.3 steel rows pinned
  against Eq. (D.7) in `test_peec_and_mesh_rolling_sphere.py`; Table A.4 steel SF pinned
  closed-form in `test_lemp_induction_physics.py` (mutation 18e-6→1.8e-6 verified caught).

- **D-044 — thermal Eq. (D.7) overflow + audit O-1/O-2** (`peec_thermal.py`,
  `lemp_engine.py`, `spd_coordination.py`; `INDEPENDENT_AUDIT_2026-12-23.md`):
  A-01: cross-sections far below Table A.4 minima overflowed `exp()` to
  `inf`; `ConductorStressResult` now carries `allow_inf_nan=False`, the engine
  raises a domain `ValueError` naming Table A.4 (finite-but-large results such
  as steel 16 mm² Class I remain calculable), and the API returns a clean 422.
  O-1: Heidler subsequent-stroke peak slope (~279 kA/µs at 50 kA vs Table 3's
  200 kA/µs statistical maximum) disclosed in the `evaluate_heidler_current`
  docstring and pinned by test. O-2: `calculate_required_upf_c1` clamps to 0.0
  when U_i >= U_w (never negative kV); the Annex H oracle that pinned the raw
  -202.14 kV value is preserved in the updated test. **FIXED** with regression
  tests in `test_peec_and_mesh_rolling_sphere.py`, `test_api_error_mapping.py`,
  `test_spd_coordination_annex_c.py`, `test_lemp_induction_physics.py`,
  `test_annex_h_induced_voltage.py`.

### Previously excluded scope, now remediated (owner instruction 2026-12-26: "do not exclude any scope")

- **Annex E surroundings** (`zoned_risk.py`): `SurroundingsInput` (Table E.2 environment →
  P_PE Eq. E.3; Table E.3/E.4 scenarios or detailed-investigation overrides) evaluates the
  Table E.1 components from the governing zone's probability products (disclosed envelope);
  footnote a/b components are zero unless justified; Table E.3 footnote g TWS factor applied
  inside the fence. With the declaration supplied the assessment completes and the verdict
  folds in R_1E/R_2E vs R_T; without it, the legacy honest INCOMPLETE path is preserved.
- **TWS credit in the zoned engine**: per-zone Annex B.1 declaration wired into P_AT (Eq. B.2)
  and P_AD (Eq. B.3) with B.2 NOTE 2 LPS gating via `risk_factors.p_tws`.
- **Zoned DOCX/PDF reporting**: `Project.zoned_risk_input` (optional mapping) is validated by
  the API (422 on invalid input, never a silently omitted section) and rendered as an appendix
  in both report formats. No GUI zoned panel exists, so GUI downloads simply omit it.

---

## Log of new findings

_(append chronologically; each entry gets a D-xxx ID above)_

- 2026-12-12 Phase 2: D-001 was initially misdiagnosed as touch 1.5→5.1 (corrected by the 2026-12-12 independent audit); D-002 (risk multipliers), D-003 (L_T), D-004 (strip model).
- 2026-12-12 Phase 2: D-005 (Annex H k_c = K_S1/2), D-006 (q=0 list), D-007 (k_s1/k_s2 conflation).
- 2026-12-12 Phase 2: D-008 (Table D.2 constants + max_temp provenance), D-009 (fastener/status wording), D-010 (global RNG seed), D-011 (UQ disclosures).
- 2026-12-12 Phase 2: D-012 (BOM fabricated citations §E.7.2/§E.7.3, invented frequencies, 0.8 m pitch, scope of 0.2 Ω, hardcoded SPD examples, rod count).
- 2026-12-12 Phase 2: D-013 (mesh method partial compliance, clause 5.2.3→5.2.2.4, +25 % rule, fixture criteria).
- 2026-12-12 Phase 2: D-014 (fake DOCX HMAC seal), D-015 (report metadata gaps).
- 2026-12-12 Phase 2: D-016 (GUI fabricated values/badges), D-017 (rod/pit status wording + unsourced rules), D-018 (PV prescriptions).
- **Phase 2 line-by-line review COMPLETE** for all first-party Python/TS sources (188-file baseline); ledger at `docs/vv/SOURCE_REVIEW_LEDGER.md`.
- Research queue: IEC 62305-4 Table A.4 steel-column layout (1 MHz vs 25 kHz) for subsequent+steel; IEC 61643-12 10 m decoupling rule provenance (no bundled copy); provenance of `max_temp` limits (300/200/400/500 °C); provenance of 500 N fastener force.
- 2026-12-12 Phase 6 (historical): D-002, D-003, D-004 (disposition), D-005, D-006, D-007, D-008, D-009, D-010, D-011, D-012, D-013, D-014, D-015, D-017, D-018 were marked RESOLVED; D-016 was later closed; D-019 was initially partly BLOCKED. D-001 was also marked RESOLVED at that time, but the 5.1 coefficient conclusion was incorrect and has been superseded by the independent follow-up recorded above.
- 2026-12-12 Phase 6: touch_step docstring re-scoped — IEEE 80 Eqs (30)/(31) shock-duration form explicitly NOT the AC 50/60 Hz equations (standards-separation rule).
- 2026-12-12 Phase 6: characterization snapshots for touch_step / comprehensive_risk / peec_thermal / mesh_method / design_optimization / risk outputs known stale — regenerate via `tests/characterization/generate_baseline.py` at end of remediation (never hand-edit).
- 2026-12-12 Phase 6 (historical): D-019 was filed PARTIALLY RESOLVED from the bundled OCR; the row/cell interpretation was later found to be incorrect and is superseded by the supplied-copy verification recorded below.
- 2026-12-12 Phase 6: **D-016 RESOLVED** — all six GUI hardcode defects removed (fake checksum, hardcoded margin, fixed ki/R, earthing placeholder + unscoped compliance, badge vocabulary, P95 "Confidence" wording); silent UQ/report catches now user-visible with HTTP status checks; new "Calculations (API)" tab exposes 18 previously unsurfaced endpoints whose default payloads are validated against the live API by tests/test_gui_calc_presets.py (HTTP 200 required).
- 2026-12-12 Phase 9: **D-020 filed and RESOLVED** — real-browser GUI e2e found six API-contract breaks in the GUI solver payloads (UQ ring_radius_m, nodal node_type/total_injection_current_a/segment properties, singular nodal network, earthing conductor_diameter_m) plus a shared-error-state race; all fixed and re-proven by `node tests/e2e/gui_e2e.mjs` → ALL 22 CHECKS PASSED.

- 2026-12-12 independent audit of merged revision `a43b289`: D-001 corrected (5.1→1.5) and D-021 filed/fixed (N_G→N_SG conversion); see `INDEPENDENT_AUDIT_2026-12-12.md`.
- 2026-12-12: **D-019 RESOLVED** against the user-provided IEC 62305-2:2024 Table C.2 copy. Corrected the merged high/normal cells, restored populated very-high and low L_T/L_D values, and verified every category/factor mapping. Evidence: `TABLE_C2_SOURCE_VERIFICATION.md`; no standard table reproduced.

- 2026-12-12 follow-up: IEEE Std 80-2013 HTML source on main (commit `2d0454e`) resolves the lightning-surge scope question: Scope 1.1 excludes quantitative lightning surge analysis. The touch/step API response now enforces visible AC-only scope and disclaims lightning-surge support; no IEEE80 lightning-impulse claim is made.
- 2026-12-12 follow-up: IEC 62561-2:2025 and IEC 62561-5:2023 source tables now populate generic coating criteria and load-class test forces; physical product suitability/certification and IEC 62561-7 compound values remain product-specific.
- 2026-12-12 continuation: D-022 filed and verified on `a6290b26aea16707e6c256e931d4fa34398dc834`; added 10 MiB upload and 100,000-point parser bounds with API 413 round-trip tests. Full CI, including GUI e2e, passed in run [#50795836308](https://github.com/hajianamir/Lightnin/actions/runs/50795836308).
- 2026-12-23: D-023…D-028, D-034 and D-035 filed from the independent audit's eight findings and fixed. D-029…D-033 were found while matching the IEC 62305-2 Annex F case studies and fixed. D-036 filed, OPEN.
- 2026-12-23: **D-036 FIXED** — wizard runs use explicit inputs, results carry their input set and show a stale banner/marker after any edit; browser checks added and shown to fail without the fix.
- 2026-12-23: **D-033 owner-confirmed** — the corrected low-row L_T = 10⁻² / L_D = 10⁻¹ reading was confirmed against printed p. 73.
- 2026-12-23: **D-037 filed and FIXED** — SPD decoupling screen no longer claims device-pair energy coordination from cable length alone; inductor/manufacturer attestations added (RELEASE_REPORT §19).
- 2026-12-23: **D-012 follow-up** — BOM no longer emits invented SPD placeholder line items; excluded and disclosed instead (RELEASE_REPORT §19).
- 2026-12-23: **RELEASE_REPORT §5 backlog items 5–10 reconciled** — steel Table A.4 implemented+tested, decoupling provenance researched (D-037), max_temp provenance resolved from IEC 62305-1 Table D.2 (no limit column exists), IFC upload limits already enforced, UQ offload not required at measured latencies, e2e wizard/download coverage already present (RELEASE_REPORT §19). Remote CI on the merged change set (`508a607`) verified green.
- 2026-12-23: **D-002** — every Table 3 component (L1 and L2) and Table 4 frequency is now calculated by `zoned_risk.py` from explicit inputs and matches the Annex F house, office and hospital tables. The two older endpoints stay partial and still withhold total R1.
- 2026-12-23: **D-019** low-loss L_T/L_D superseded by D-033; the other Table C.2 cells were re-checked against the HTML and are unchanged.
- 2026-12-26: **D-038…D-043 filed from the 2026-12-26 independent audit and FIXED** — F-02/F-06 refuted on re-verification, F-03 not sustained (ambiguity documented), F-04 refuted by recomputation with steel test pins added; F-01/F-07/F-09 remediated in code, F-05/F-08/F-10 remediated in measures/fields/docs. Previously excluded Annex E surroundings, zoned TWS credit and zoned DOCX/PDF reporting implemented (RELEASE_REPORT §20).
- 2026-12-23: **D-044 filed and FIXED** — 2026-12-23 independent performance audit (A-01 thermal Eq. (D.7) overflow to `inf`/invalid JSON; O-1 Heidler slope disclosure; O-2 Eq. (C.1) negative-kV clamp). Report: `INDEPENDENT_AUDIT_2026-12-23.md`.
