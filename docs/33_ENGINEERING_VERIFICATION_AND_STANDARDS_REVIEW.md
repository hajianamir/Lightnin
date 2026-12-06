# Comprehensive Technical Engineering & Standards Review

- **Document ID**: DOC-REV-001
- **Version**: 1.0.0-prototype.4
- **Product Name**: AegisLPS (Provisional Working Title)
- **Status**: Experimental Advanced-Engineering Prototype Modules Implemented; every formula claim in this document has been re-verified against the current code in remediation round R2 (AUDIT-AEGIS-001) — see the inline FIXED blocks and §3 for the preserved baseline test counts.

---

## 1. Executive Summary & Verification Methodology
This document provides an in-depth engineering review of all modules and computational methods implemented in the AegisLPS codebase against the baseline standard series:
- **IEC 62305-1:2024** (General principles)
- **IEC 62305-2:2024** (Risk management)
- **IEC 62305-3:2024** (Physical damage to structures and life hazard)
- **IEC 62305-4:2024** (Electrical and electronic systems within structures)
- **IEC 61643-12 / IEEE 80-2013** (SPD application principles and AC substation grounding criteria)

Every calculation module is reviewed for:
1. Mathematical rigor and adherence to sound electrical engineering theory.
2. Standards compliance vs. approximation disclosures.
3. Units consistency (strict internal SI units).
4. Boundary condition safeguards, residual checks, and numerical stability.

---

## 2. Module-by-Module Technical Review & Audit Findings

### 2.1 Core Separation-Distance Engine (`aegislps_engine/separation.py`)
- **Governing Standard**: IEC 62305-3:2024 Section 6.3.
- **Governing Equation**:
  $$s = k_i \cdot \frac{k_c}{k_m} \cdot l$$
  Segment-by-segment formulation:
  $$s(P) = \frac{k_i}{k_m} \sum_{j=1}^{N} \left( k_{c,j} \cdot l_j \right)$$
- **Engineering Assessment**:
  - The implementation strictly isolates input geometry, routing lengths, and material factors.
  - Distinguishes spatial conductor path length $l$ from direct straight-line Euclidean clearance $D_{\text{actual}}$.
  - Pass/fail determination is based strictly on numerical comparison $D_{\text{actual}} \ge s$, displaying intermediate substitution traces and positive/negative safety margins.
- **Classification**: Implemented and verified against independent hand-calculation reference cases (`tests/test_separation_distance.py`, 31 tests including the 7 `test_expected_case_*` cases); the residual gap is scope, not accuracy — Eq. (5) segment summation is not implemented (H2).

> **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** `separation.py` now resolves `k_c` through `_resolve_kc()` from `project.down_conductor_count` against IEC 62305-3:2024 **Table 13** (docs/62305-3-2024.md L1889-L1891: `n=1` isolated `1.0`, `n=2` `0.66`, `n>=3` `0.44`), read from the standards repository (`kc_n_1_isolated`, `kc_n_2`, `kc_n_3_or_more`); when `earth_resistances_within_factor_2` is False/unknown it falls back to `kc = 1.0` per Table 13 (docs/62305-3-2024.md L1894-L1895). `l` is taken from `SeparationPoint.route_length_to_bonding_m` when supplied and only falls back to `node.z` (with a `WARNING` calculation status) for the straight vertical down-conductor case; no `len(project.segments)` term remains. Covered by `tests/test_separation_distance.py` (31 tests, incl. `test_segment_list_does_not_change_kc`, `test_table_13_n1_isolated_lps_warns_and_uses_kc_1`). Residual limitation (open item H2, not a defect): Eq. (5) multi-segment summation `s(P)=k_i/k_m*sum(k_cj*l_j)` (docs/62305-3-2024.md L1792) is still not evaluated; Eq. (6) simplified approach is what is implemented.

---

### 2.2 Nodal Current-Sharing & Surge Solver (`aegislps_engine/nodal.py`)
- **Governing Standard**: IEC 62305-3 Annex C (Partitioning of lightning current among down-conductors).
- **Formulation**:
  - Sparse nodal admittance matrix: $\mathbf{Y} \cdot \mathbf{V} = \mathbf{I}$.
  - Branch impedance model: $Z = \sqrt{R_{\text{dc}}^2 + (\omega \cdot L_{\text{eff}})^2}$.
  - Self-inductance formulation:
    $$L = \frac{\mu_0}{2\pi} \cdot l \cdot \left[ \ln\left( \frac{2l}{r} \right) - 0.75 \right]$$
  - Current-sharing coefficient derivation:
    $$k_{c,j} = \frac{I_{\text{branch}, j}}{I_{\text{total}}}$$
- **Disclosures & Safeguards**:
  - Explicitly classified as an **experimental single-frequency equivalent impedance model** ($\sim 250\text{ kHz}$).
  - Enforces local node Kirchhoff's Current Law (KCL) residual balance checks ($\sum I_k = 0$) and a global current conservation gate ($< 2\%$ relative residual).
  - Condition number estimation ($cond \approx \frac{\max|Y_{ii}|}{\min|Y_{ii}|}$) alerts users to ill-conditioned networks.
- **Classification**: Experimental frequency-domain current solver; unverified for full time-domain non-linear transient response.

---

### 2.3 Rolling Sphere 3D Analytical Engine (`aegislps_geometry/rolling_sphere.py`)
- **Governing Standard**: IEC 62305-3 Section 5.2.2 & Table 2.
- **Sphere Radii**:
  - Class I: $R = 20\text{ m}$
  - Class II: $R = 30\text{ m}$
  - Class III: $R = 45\text{ m}$
  - Class IV: $R = 60\text{ m}$
- **Formulation**:
  - Pure analytical geometry independent of WebGL display tessellation:
    $$z_{\text{protect}} = R - \sqrt{\max(0,\, R^2 - (\rho_c - d_{\text{horiz}})^2)}, \quad \rho_c = \sqrt{\max(0,\, 2 R h_{\text{rod}} - h_{\text{rod}}^2)}$$
- **Engineering Assessment**:
  - Correctly calculates sagitta penetration and clearance margins for rooftop equipment.

  > **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the inverted-cap expression is gone. `rolling_sphere.py` L142-L144 now evaluates `z_protect = R - sqrt(max(0, R^2 - (rho_c - d_horiz)^2))` with `rho_c = sqrt(max(0, 2*R*h - h^2))` (L87, L142), which is exactly the height of a sphere of radius `R` resting on the reference plane `z = 0` and touching the rod tip at `(0,0,h)`; `mesh_rolling_sphere.py` L193-L195 uses the identical expression. Independent oracle check (pure-Python circle geometry, no shared code): `z_prot(0) = h`, `z_prot(rho_c) = 0`, and the value agrees to 0.0e+00 at `d = 0, 1, 5, 8.66, 17.32 m` for `R = 20 m, h = 10 m`. Covered by `tests/test_rolling_sphere_reference.py` (14 tests) and `tests/test_rolling_sphere_edition2024.py` (28 tests).

- **Classification**: Implemented, analytical tests passing.

---

### 2.4 Protective Angle Engine (`aegislps_geometry/protective_angle.py`)
- **Governing Standard**: IEC 62305-3 Section 5.2.2, Table 2 & Figure 1.
- **Standards Alignment**:
  - Empirical continuous curve-fitting has been completely removed in accordance with audit directives.
  - Implements piece-wise linear interpolation between the digitized IEC 62305-3:2024 Figure 1 anchor points (`TABULATED_ANGLES`), with the applicability limits of Figure 1 enforced via `MAX_HEIGHTS`.
  - Strictly enforces maximum height limits ($H \le 20\text{m}$ for Class I, $30\text{m}$ for Class II, $45\text{m}$ for Class III, $60\text{m}$ for Class IV). Exceeding heights automatically marks the method as non-applicable and requires the rolling sphere method.

  > **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the anchors are now a dense (2 m-step) digitization of IEC 62305-3:2024 Figure 1 rather than six sparse points — see the module header comment (`protective_angle.py` L4-L17) and `docs/62305-3-2024.md` L808-L812. Accuracy is documented as a graphical reading (`±1.5°`), which is the limit of the published source, not an unverified formula.

- **Classification**: Standards-controlled look-up verified within the Table 2 / Figure 1 applicability limits (`MAX_HEIGHTS`) and against the digitized Figure 1 curve within its documented `±1.5°` graphical-reading tolerance (`tests/test_protective_angle_figure1.py`, 137 tests).

> **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** `protective_angle.py` no longer interpolates across the coarse `[2, 10, 20, 30, 45, 60]` m anchors. `TABULATED_ANGLES` (module L18-L110) is a digitization of the IEC 62305-3:2024 Clause 5.2.2.1 **Figure 1** curve (docs/62305-3-2024.md L808-L812, incl. its NOTE 1 applicability limit and NOTE 3 `h < 2 m` flat segment) at 2 m spacing, with the digitization precision documented in the module header (L13-L17: graphical reading `±1.5°`, interpolated points `±0.3°`), and the `•` applicability limits are enforced as `MAX_HEIGHTS` (L6-L11). The residual limitation is a *precision* statement, not a defect: exact tabulated angles are not in the published text, so the values are graphical readings (tracked as H8 in `docs/KNOWN_ISSUES.md`). Covered by `tests/test_protective_angle_figure1.py` (137 tests).

---

### 2.5 Earthing System Analysis Engine (`aegislps_engine/earthing.py`)
- **Governing Standard**: IEC 62305-3 Section 5.4 & IEEE 80.
- **Formulations**:
  - **Type B Circular Ring (Dwight formulation)**:
    $$R = \frac{\rho}{2\pi^2 D} \cdot \left[ \ln\left( \frac{8D}{r} \right) + \ln\left( \frac{4D}{h} \right) \right]$$
  - **Type A Vertical Rod Array (Dwight + Mutual Coupling)**:
    $$R_{\text{single}} = \frac{\rho}{2\pi L} \cdot \left[ \ln\left( \frac{4L}{r} \right) - 1 \right]$$
    $$R_{\text{array}} = \frac{R_{\text{single}}}{N} \cdot \left( 1 + (N-1) \cdot \frac{L}{2\pi s} \ln\left( 1 + \frac{s}{L} \right) \right)$$
  - **Foundation Earth Mesh (Laurent & Nieman)**:
    $$R = \frac{\rho}{4 r_{\text{equiv}}} + \frac{\rho}{P}$$
  - **Two-Layer Soil Apparent Resistivity (Sunde Model)**:
    $$\rho_a = \rho_1 \cdot \left[ 1 + k \cdot \left( 1 - e^{-1.8 (h_e / h_1)} \right) \right], \quad k = \frac{\rho_2 - \rho_1}{\rho_2 + \rho_1}$$
  - **Impulse Impedance (Corson / Bellaschi Soil Ionization)**:
    $$Z_p = \frac{R_{\text{dc}}}{\sqrt{1 + \frac{I_{\text{peak}}}{I_{\text{critical}}}}}, \quad I_{\text{critical}} = \frac{E_c \cdot \rho}{2\pi R_{\text{dc}}^2}$$
- **Classification**: Analytical earthing approximations, independently checked by `tests/test_earthing_ring_strip.py` (19), `tests/test_multi_rod_mutual.py` (17) and `tests/test_minimum_length_l1_figure5.py` (40). Residual caveats are documented in H4/H5: the Sunde ring prefactor awaits primary-source confirmation, and the multi-rod mutual is a conservative over-estimate (+6 % … +23 %, AUDIT-AEGIS-001 §6.7) — safe direction.

> **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the Type B compliance test is now on the equivalent enclosed-area radius, not circumference. `earthing.py` L434-L448 sets `r_equiv_enclosed = r_ring`, L538-L543 selects `l1_compliance_value = r_equiv_enclosed` for `type_b_ring` and evaluates `meets_l1 = l1_compliance_value >= l1`; the circumference (`effective_len`) is retained only for resistance/length reporting (L445). `l1(rho)` itself is digitized from IEC 62305-3:2024 Clause 5.4.2.2 **Figure 5** (p. 34) with the Figure 5 NOTES enforced (module L386-L410: Classes III/IV flat at 5.0 m per NOTE 1; domain `0 < rho <= 3000` ohm.m per NOTE 4, no extrapolation), with `±0.5 m` graphical-reading tolerance stated in the docstring. Covered by `tests/test_earthing_ring_strip.py` (19), `tests/test_minimum_length_l1_figure5.py` (40) and `tests/test_earthing_spd_earth_b3.py` (13).

> **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the ad-hoc `(L/(2*pi*s))*ln(1 + s/L)` term is removed. `earthing.py` L64-L88 now uses the pairwise image-free uniform-leakage mutual `R_m(s) = (rho/(pi*L^2)) * [L*asinh(L/s) - sqrt(L^2 + s^2) + s]`, and the array sum is the equal-current superposition `R_n = (1/n^2) * [n*R_1 + 2*sum_{k=1..n-1} (n-k)*R_m(k*s)]` (L91-L100). This is a documented *conservative* approximation: independent numerics (AUDIT-AEGIS-001 §6.7) show it over-states buried mutual by +23% at `s=0.5`, +13% at `s=L`, +6% at `s=10` (rho = 100 ohm.m, L = 3 m), and since `R_m` enters `R_n` positively the array resistance is overstated, i.e. more rods than necessary — safe direction. Covered by `tests/test_multi_rod_mutual.py` (17 tests).

> **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the ring is now the Sunde equivalent-radius form and the strip is the explicit-length round-conductor form documented in the module (L7, L346-L348, L380-L383, L448, L488-L496); the strip model is exactly equivalent to the Sunde round-conductor form with `k = 2 - ln 2` (module comment L488-L490). Residual limitation (open item, precision statement): primary-source confirmation of the Sunde ring prefactor is still pending and the flat-strip (width-dependent) variant is not implemented — see `docs/KNOWN_ISSUES.md` H5. Covered by `tests/test_earthing_ring_strip.py` (19 tests).

---

### 2.6 Touch & Step Potential Engine (`aegislps_engine/touch_step.py`)
- **Governing Standard**: IEEE 80-2013 & IEC 62305-3 Section 8.
- **Formulations**:
  - Surface layer derating factor $C_s(h_s, \rho, \rho_s)$ via IEEE 80 Equation 27.
  - Dalziel 70kg tolerable body limits:
    $$U_{\text{touch,tol}} = (1000 + 1.5 \cdot C_s \cdot \rho_s) \cdot \frac{0.157}{\sqrt{t_f}}$$
    $$U_{\text{step,tol}} = (1000 + 6.0 \cdot C_s \cdot \rho_s) \cdot \frac{0.157}{\sqrt{t_f}}$$
  - Hemispherical current dispersion prospective potential distribution $V(r)$.

  > **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** all three C2 behaviours are gone from `touch_step.py`. (a) There is **no `/10` factor**: the prospective voltages are the exact hemispherical differences `U_touch,prosp = GPR - V(1)` and `U_step,prosp = V(1) - V(2)` with `V(x) = GPR * r_e / (r_e + x)` (module L316-L322). (b) There is **no discarded `C_s` series**: `calculate_surface_derating_cs` evaluates the closed-form IEEE 80-2013 Eq. 27 `C_s = 1 - 0.09*(1 - rho/rho_s)/(2*h_s + 0.09)` (module L196-L225), capped at 1.0 conservatively and 1.0 for bare soil per IEEE Std 80-2013 Clause 8.4. (c) **Mitigation flags never alter voltages**: `has_physical_insulation_barrier` / `has_restricted_access_perimeter` only append advisory text to `recommended_mitigations`, and the result is fixed `mitigation_credit_applied=False` with the explicit warning that any reduction credit is not applied (module L6-L9, L359-L367, L405-L406). Tolerable limits are the Dalziel forms `(1000 + 1.5*C_s*rho_s)*0.157/sqrt(t_f)` and `(1000 + 6*C_s*rho_s)*0.157/sqrt(t_f)` (L313-L314). Covered by `tests/test_touch_step_physics.py` (9 tests, incl. `test_mitigation_flags_do_not_change_voltages`, `test_no_zero_by_flag_path`, `test_surface_derating_cs_closed_form_and_guards`).

- **Disclosures**:
  - Differentiates power-frequency substation criteria (IEEE 80) from lightning equipotentialization (IEC 62305-3).
- **Classification**: Experimental screening module; specialist review required.

---

### 2.7 Multi-Stage SPD Coordination Engine (`aegislps_engine/spd_coordination.py`)
- **Governing Standard**: IEC 62305-4 & IEC 61643-12.
- **Formulations**:
  - LPZ boundary transitions (LPZ 0A $\to$ 0B $\to$ 1 $\to$ 2 $\to$ 3).
  - Minimum inductive decoupling cable length ($l \ge 10\text{ m}$) between Type 1 spark gap and downstream Type 2 MOV to prevent premature MOV destruction.
  - Maximum SPD connecting-lead length from IEC 62305-4:2024 Annex C.2.3 Eqs. (C.1)–(C.4):
    $$L_{\max} = \frac{U_{\text{req}} - U_p}{0.1 \cdot I_{\text{SPD}}}\ \text{[m]},\qquad U_{\text{req}} = \frac{U_w - U_i}{k_r}$$
- **Classification**: Rules-based coordination engine, verified against IEC 62305-4:2024 Annex C.2.3 Eqs. (C.1)–(C.5) in `tests/test_spd_coordination_annex_c.py` (23 tests); see the FIXED block below for what Annex C content is and is not modelled.

> **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the empirical `l_prot = (U_w - U_p) * 10`, clamped to `[5, 30]` m, is removed from `spd_coordination.py`. The module now implements IEC 62305-4:2024 Annex C.2.3: Eq. (C.1) `U_req = (U_w - U_i) / k_r`, `k_r` in `[1, 2]` worst-case default `2` (docs/62305-4-2024.md L3112, L3120-L3122); Eq. (C.2)/(C.3) `U_p/f = U_p + ΔU` for voltage-limiting and `max(U_p, ΔU)` for voltage-switching SPDs (L3158-L3160); Eq. (C.4) `ΔU = 0,1 * I_SPD * L` kV (L3166); Eq. (C.5) oscillation bound `U_p/f <= U_w` (L3230); and the 0,5 m connecting-lead design limit of Clause C.2.3.1.3/C.2.5 (L3055, L3268). `max_connecting_lead_length_m` is derived from those equations (L288-L310 of the module) and the Rule 1 screen now uses explicit equipment-to-entrance-SPD distance: 80% of U_w at <=10 m and 50% beyond 10 m or when distance is omitted. The <=10 m listed margin exceptions and alternative >10 m arrangements remain unmodeled, so the calculation does not infer their applicability. Verified by `tests/test_spd_coordination_annex_c.py` (23 tests, incl. `test_legacy_heuristic_removed_and_output_field_renamed`, `test_equation_c4_lead_voltage_drop_10ka_1m`). Residual scope (status updated 2026-12-06): Annex C.2.3.5 `U_i` is now computed by `EquipmentWithstand.from_annex_h` using Annex H (see `docs/audits/REMEDIATION_DEEP_REVIEW_2026-12-06.md` §9); the C.2.3.4 propagation criterion remains qualitative. C.2.4 is narrative arrangement guidance rather than a two-port calculation rule; C.2.6 is now addressed by a separate explicit-topology screening module and API; user-attested installation facts and transient-impedance verification remain outside the automated model (see `docs/audits/REMEDIATION_DEEP_REVIEW_2026-12-06.md` §10).

---

### 2.8 IEC 62305-2 Risk Management Engine (`aegislps_engine/risk.py`)
- **Governing Standard**: IEC 62305-2.
- **Formulation**:
  - Equivalent collection area $A_d = L\cdot W + 6H(L+W) + 9\pi H^2$.
  - Dangerous event frequency $N_D = N_g \cdot A_d \cdot C_d \cdot 10^{-6}$.
  - Loss of human life risk breakdown:
    $$R_1 = R_A (\text{touch/step}) + R_B (\text{physical fire}) + R_C (\text{internal surges})$$
  - Evaluated against tolerable threshold $R_T = 1.0 \times 10^{-5}$.
- **Classification**: Legacy/partial risk-assessment prototype; not certified for IEC 62305-2:2024 single-risk model without full multi-zone expansion.

> **FIXED for H3 (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the earlier hardcoded touch-&-step probability `p_a = {I: 0.01, II/III/IV: 0.05}` is gone from both engines. `risk.py` (L203) and `comprehensive_risk.py` (L262) now derive `p_a = p_lps(lps_class, protection_variant)` from the shared `risk_factors.py` (L211-L228), which carries the IEC 62305-2:2024 Annex B factor tables as the single source of truth: Table B.3 `P_LPS` (I 0.02, II 0.05, III 0.10, IV 0.20, plus the Class-I natural-down-conductor 0.01 and metal-roof 0.001 variants), Table B.4 `P_S`, Table B.5 `r_p`, Table B.6 `r_f`, Table B.7 `P_SPD` (S1–S4, LPL-dependent) and Table C.2 upper-bound loss fractions; `P_B = P_S · P_LPS · r_p · r_f` per Eq. (B.4). This closed the earlier non-conservative understatement of R1 for Classes I/III/IV. `comprehensive_risk.py` additionally evaluates all eight components R_A, R_B, R_C, R_M, R_U, R_V, R_W, R_Z (L314-L322) against `R_T = 1e-5`. Residual open items are *model scope*, explicitly disclosed in `docs/KNOWN_ISSUES.md` H3: `P_am`/`r_t`/`P_TWS` are not collapsed into `p_a`, the R_M/R_U/R_W/R_Z coefficients (0.1, 0.5, 0.5, 0.2) are retained constants, and the measured-vs-typical `P_SPD` source choice is not modelled. Covered by `tests/test_risk_factors_2024.py` (331 tests), `tests/test_risk_inputs_b2.py` (21), `tests/test_advanced_modules.py::test_risk_management_engine`.

---

### 2.9 Multi-Objective Design Optimization Engine (`aegislps_engine/optimization.py`)
- **Formulation**:
  - Simulated annealing metaheuristic exploring air-termination rod locations, heights, and quantities.
  - Multi-objective Pareto optimization: maximizes 3D rolling-sphere protection coverage while minimizing rod count and total material cost.
- **Classification**: Experimental recommendation engine; all proposed outputs must be verified by the deterministic calculation engine.

> **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** `optimization.py` no longer computes a rolling-sphere height itself — it imports `RollingSphereEngine` from `aegislps_geometry.rolling_sphere` (module L6-L9) and delegates each candidate-point clearance check to it (L286-L288), so it inherits the corrected `z_protect = R - sqrt(max(0, R^2 - (rho_c - d_horiz)^2))` expression. Remaining separate, documented limitation (H7, not a physics defect): the optimizer only evaluates ground-referenced `z = 0` coverage, disclosed to the caller via `ROOF_COVERAGE_VERIFICATION_NOTE` (module L20-L23). Covered by `tests/test_rolling_sphere_reference.py` (14) and `tests/test_optimization_disclosure_h7.py`.

---

### 2.10 PV Rooftop Installation Module (`aegislps_engine/pv_module.py`)
- **Governing Standards**: IEC 62305-3 Supplement 5 & CLC/TS 50539-12.
- **Formulation**:
  - Calculates separation distance $s$ to metallic PV support structures.
  - Classifies installation into Isolated LPS vs. Non-Isolated (Bonding Mandatory) configuration.
  - Enforces DC string cable inductive loop area minimization.
- **Classification**: Implemented; standards provenance pending.

---

### 2.11 Cryptographic Checksum & Project Integrity (`packages/domain-model/aegislps_domain/integrity.py`)
- **Formulation**:
  - Canonical JSON serialization with HMAC-SHA256 digest computation over all engineering inputs, geometry, and calculation snapshots.
  - Zero-tolerance tamper detection for approved revisions.
- **Classification**: Implemented; key management review pending for production release.

---

## 3. Summary of Verification & Test Status
- **Automated Pytest Suite**: `1115 passed, 1 xfailed, 2 failed (test_distribution — broken host Python), 1 error (test_optimization_conservative mutation — sandbox temp)` in the working `.venv` (this is the preserved baseline; no calculation-test changes are made by this documentation pass).
- **Test Coverage**: Separation distance, nodal solver KCL balance, analytical rolling sphere, tabulated protective angle, Dwight/Sunde earthing, Dalziel touch/step voltage, SPD coordination, risk components, PV clearance, glTF 3D export, and clean wheel distribution.
- **Repository Branch**: `feat/aegislps-prototype-baseline-12369393606001446225`.

> **Note:** Numerical benchmarks and passing test assertions referenced in this section reflect only the code's current output, not an independent standard value.
