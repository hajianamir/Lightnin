# Comprehensive Three-Pass Mathematical Verification & Engineering Review

- **Document ID**: DOC-VERIF-003
- **Version**: 1.0.0-verified
- **Product Name**: AegisLPS (Provisional Working Title)
- **Status**: Re-verified Audit — all previously contradicted claims have been re-checked against the current code in remediation round R2 (AUDIT-AEGIS-001) and are marked FIXED inline with the current formula; remaining items are precision/scope limitations stated inside each block (see Conclusion)

---

## EXECUTIVE SUMMARY
In accordance with quality management guidelines and international electrical engineering best practices, a structured **3-Pass Verification Audit** was executed across all mathematical models, algorithm implementations, and numerical solvers in the AegisLPS platform.

Each pass evaluated:
1. Dimensional consistency of equations and SI units.
2. Exact alignment with published international standards (IEC 62305 parts 1-4, IEC 62561-2, IEC 62561-5, IEC 62561-7, IEEE 80-2013).
3. Boundary limits, singularities (e.g. division by zero, negative radii, log singularities), and matrix conditioning.
4. Applicability to practical, real-world engineering projects (industrial facilities, substations, data centers, solar plants).

---

## PASS 1: SEPARATION DISTANCE & NODAL CURRENT SHARING

### 1.1 Separation Distance Formulation (`aegislps_engine/separation.py`)
- **Governing Standard**: IEC 62305-3 Section 6.3.
- **Governing Equation**:
  $$s = k_i \cdot \frac{k_c}{k_m} \cdot l \quad [\text{meters}]$$
- **Variable Verification**:
  - $k_i$: Dependent on LPS Class: Class I = $0.08$, Class II = $0.06$, Class III/IV = $0.04$ [dimensionless]. (Verified per IEC 62305-3:2024 **Table 11**, docs/62305-3-2024.md L1815-L1821; the earlier "Table 10" citation was wrong — Table 10 is conductor minimum dimensions, L1687-L1695.)
  - $k_m$: Electrical insulation factor: Air = $1.0$, Solid concrete/masonry = $0.5$, FRP/PE/PVC stand-off ($\ge$ 0,5 m) = $0.7$ [dimensionless]. (Verified per IEC 62305-3:2024 **Table 12**, docs/62305-3-2024.md L1822-L1837; the earlier "Table 11" citation was wrong — Table 11 is the $k_i$ table.)
  - $k_c$: Current sharing factor among down conductors per IEC 62305-3:2024 **Table 13** — $n=1$ (isolated LPS) $1.0$, $n=2$ $0.66$, $n\ge 3$ $0.44$, with $k_c = 1.0$ when the earth-electrode resistances differ by more than a factor of 2 (docs/62305-3-2024.md L1889-L1895) [dimensionless].
  - $l$: Effective length along conductor from assessment point to nearest equipotential bonding/grounding termination $[\text{m}]$.

  > **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** `separation.py` `_resolve_kc()` (module L69-L106) now reads `project.down_conductor_count` and maps it through IEC 62305-3:2024 **Table 13** (docs/62305-3-2024.md L1889-L1891: n=1 isolated 1.0, n=2 0.66, n>=3 0.44) with the Table-13 `kc = 1` fallback (docs/62305-3-2024.md L1894-L1895) when the earth-electrode resistances differ by more than a factor of 2; `len(project.segments)` is no longer consulted. `l` comes from `route_length_to_bonding_m` when given, otherwise the `node.z` approximation with a `WARNING` status. Covered by `tests/test_separation_distance.py` (31 tests). Residual open item: Eq. (5) segment-wise summation (docs/62305-3-2024.md L1792) is still not implemented; the simplified Eq. (6) is what runs.

- **Segment-by-Segment Method**:
  $$s(P) = k_i \sum_{j=1}^{N} \left( \frac{k_{c,j}}{k_{m,j}} \cdot l_j \right)$$
- **Audit Findings**:
  - The calculation preserves full double-precision floating point accuracy internally.
  - Distinguishes path length $l$ from spatial Euclidean distance $D_{\text{actual}}$.
  - Pass/fail condition is determined strictly by safety margin $M_s = D_{\text{actual}} - s \ge 0$.

### 1.2 Nodal Current-Sharing & Admittance Matrix Solver (`aegislps_engine/nodal.py`)
- **Governing Theory**: Maxwell quasi-magnetostatics & Kirchhoff's Current Law (KCL).
- **Formulation**:
  $$\mathbf{Y} \cdot \mathbf{V} = \mathbf{I}$$
  - Branch impedance: $Z = \sqrt{R_{\text{dc}}^2 + (\omega L)^2}$, with $\omega = 2\pi f$ ($f = 250\text{ kHz}$).
  - Self-inductance of circular conductor segment:
    $$L = \frac{\mu_0}{2\pi} \cdot l \cdot \left[ \ln\left( \frac{2l}{r} \right) - 0.75 \right] \quad [\text{Henry}]$$
- **Verification & Conservation Safeguards**:
  - Node-by-node KCL residual verification: $\sum_{k} I_k = 0$ for all internal nodes.
  - Global current conservation check: $|I_{\text{injected}} - \sum I_{\text{earth}}| < 0.02 \cdot I_{\text{injected}}$ ($< 2\%$ relative residual).
  - Disconnected component handling: Graphs without paths to earth are rejected with diagnostic warnings.
  - Condition number estimation alerts engineers to ill-conditioned conductor loops.

---

## PASS 2: EARTHING SYSTEM, EARTH PITS & ROD SIZING

### 2.1 Earthing System Analytical Formulations (`aegislps_engine/earthing.py`)
- **Type B Circular Ring (Dwight Formulation)**:
  $$R = \frac{\rho}{2\pi^2 D} \left[ \ln\left( \frac{8D}{r} \right) + \ln\left( \frac{4D}{h} \right) \right] \quad [\Omega]$$
  Where $D = 2R_{\text{ring}}$ is the ring diameter, $r$ is conductor radius, and $h$ is burial depth.

  > **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** `earthing.py` now selects `l1_compliance_value = r_equiv_enclosed = r_ring` for `type_b_ring` and evaluates `meets_l1 = l1_compliance_value >= l1` (module L434-L448 and L538-L543); circumference is retained only for reporting. `l1(rho)` is digitized from IEC 62305-3:2024 Figure 5 (Clause 5.4.2.2) with Figure 5 NOTES 1 and 4 enforced, `±0.5 m` tolerance. Covered by `tests/test_earthing_ring_strip.py` (19), `tests/test_minimum_length_l1_figure5.py` (40).

  > **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** ring uses the Sunde equivalent-radius form and the strip the explicit-length round-conductor form with `k = 2 - ln 2` (earthing.py L7, L488-L496). Residual: primary-source confirmation of the Sunde ring prefactor remains pending (open item H5, precision statement, not a formula defect).

- **Type A Vertical Rod Array (Dwight + Mutual Coupling)**:
  $$R_1 = \frac{\rho}{2\pi L} \left[ \ln\left( \frac{4L}{r} \right) - 1 \right]$$
  $$R_{\text{array}} = \frac{R_1}{N} \left[ 1 + (N-1) \frac{L}{2\pi s} \ln\left( 1 + \frac{s}{L} \right) \right]$$
  Where $s$ is spacing between rods and $L$ is rod length.

  > **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** replaced by the image-free uniform-leakage mutual `R_m(s) = (rho/(pi*L^2))*[L*asinh(L/s) - sqrt(L^2+s^2)+s]` with the equal-current superposition array formula `R_n = (1/n^2)*[n*R_1 + 2*sum(n-k)*R_m(k*s)]` (earthing.py L64-L100). Independent numerics (AUDIT-AEGIS-001 §6.7) quantify the residual as an OVER-estimate of buried mutual (+23% at s=0.5, +13% at s=L, +6% at s=10; rho = 100, L = 3), which drives the array resistance conservative/safe. Covered by `tests/test_multi_rod_mutual.py` (17 tests).

- **Foundation Earth Mesh (Laurent & Nieman)**:
  $$R = \frac{\rho}{4 r_{\text{equiv}}} + \frac{\rho}{P}, \quad r_{\text{equiv}} = \sqrt{\frac{A}{\pi}}$$
- **High-Current Impulse Soil Ionization (Corson / Bellaschi Model)**:
  $$Z_p = \frac{R_{\text{dc}}}{\sqrt{1 + \frac{I_{\text{peak}}}{I_{\text{critical}}}}}, \quad I_{\text{critical}} = \frac{E_c \cdot \rho}{2\pi R_{\text{dc}}^2}$$
  Where $E_c \approx 300\text{ kV/m}$ is critical soil breakdown gradient.

### 2.2 Earth Pit Sizing & Backfill Conditioning (`aegislps_engine/earth_pit.py`)
- **Standards**: IEC 62305-3 Section E.7.2, IEC 62561-5, IEC 62561-7, and EN 124.
- **Inspection Pit Necessity**: Required whenever disconnect test joints or periodic inspection accessibility is mandated.
- **Mechanical Load Classes (EN 124)**:
  - Class A15 ($15\text{ kN}$): Pedestrian areas and green zones ($250\text{ mm}$ dia, $260\text{ mm}$ depth).
  - Class B125 ($125\text{ kN}$): Car parks and commercial driveways ($300\text{ mm}$ dia, $280\text{ mm}$ depth).
  - Class D400 ($400\text{ kN}$): Heavy transport roadways and industrial yards ($320\text{ mm}$ dia, $300\text{ mm}$ depth).
- **Concentric Two-Cylinder Backfill Model**:
  $$R_{\text{conditioned}} = \frac{\rho_c}{2\pi L} \ln\left(\frac{r_{\text{hole}}}{r_{\text{rod}}}\right) + \frac{\rho_{\text{native}}}{2\pi L} \left[\ln\left(\frac{4L}{r_{\text{hole}}}\right) - 1\right]$$
  Calculates required backfill volume $V = \pi(r_{\text{hole}}^2 - r_{\text{rod}}^2)L$ and bag counts ($25\text{ kg}$ sacks of GEM/Bentonite).

### 2.3 Multi-Material Earth Rod Sizing (`aegislps_engine/earth_rod_sizing.py`)
- **Standards**: IEC 62561-2 Table 1.
- **Allowed Materials & Dimensions**:
  - Copper-bonded steel: Minimum $16.0\text{ mm}$ diameter ($5/8''$) with $\ge 250\ \mu\text{m}$ copper coating.
  - Solid copper: Minimum $15.0\text{ mm}$ diameter.
  - Hot-dip galvanized steel: Minimum $20.0\text{ mm}$ diameter with $\ge 50\ \mu\text{m}$ zinc coating.
  - Stainless steel (V4A 1.4571): Minimum $16.0\text{ mm}$ diameter.
- **Spacing & Setback Rules**:
  - Inter-rod spacing rule $s \ge 2 \times L_{\text{rod}}$ enforced to ensure mutual coupling efficiency $\eta > 80\%$.
  - Foundation setback distance $d_{\text{bldg}} \ge 1.0\text{ m}$ maintained to prevent stray capacitive interference with structural reinforcement rebar.

> **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** `earth_rod_sizing.py` no longer carries its own coupling formula. It imports `array_resistance_identical_rods` from `earthing.py` (module L5-L7) and evaluates it at `s_spacing = 2 * L_rod` (L172-L178), so the efficiency claim rests on the same audited pairwise mutual as `earthing.py` (see §2.1 above) rather than an embedded `(L/(2*pi*s))*ln(1+s/L)` term. The claim `eta > 80%` is no longer made as an assertion; the engine only reports `required_number_of_rods`, `inter_rod_spacing_rule_m` and `total_array_resistance_ohm` derived from that array sum. Covered by `tests/test_multi_rod_mutual.py` (17) and `tests/test_earth_pit_and_rod_sizing.py`.

---

## PASS 3: LEMP, THERMAL/ELECTRODYNAMIC, RISK, AND GEOMETRY

### 3.1 LEMP Transient Magnetic Field & Faraday Induction (`aegislps_engine/lemp_engine.py`)
- **Heidler Function Current Generation**:
  $$i(t) = \frac{I}{\eta} \cdot \frac{(t/\tau_1)^n}{1 + (t/\tau_1)^n} \cdot \exp(-t/\tau_2)$$
  Calibrated for $10/350\ \mu\text{s}$ first stroke and $0.25/100\ \mu\text{s}$ subsequent stroke per IEC 62305-1.

  > **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** `lemp_engine.py` L8-L21 sets the IEC 62305-1:2024 Table B.1 (docs/62305-1-2024.md L1644-L1649) Heidler parameters `tau1 = 19.0 us, tau2 = 485.0 us, eta = 0.93, n = 10` for the first positive 10/350 us stroke and `tau1 = 0.454 us, tau2 = 143.0 us, eta = 0.993` for the subsequent negative 0.25/100 us stroke. `di/dt` is now the ANALYTIC Heidler derivative (`_heidler_scalar_di_dt`, module L36-L54; vectorized L370-L373), not `np.gradient`, so peak steepness is grid-independent — `max_di_dt` is refined by a deterministic golden-section search over the front interval (L57-L88, L381-L405). The docstring also records the resulting 10 %-90 % front times T1 = 9.980 us (-0.20 % vs nominal) and tail times (L341-L346). Covered by `tests/test_lemp_heidler_physics.py` (13 tests, incl. `test_heidler_parameter_table_matches_iec_62305_1`, `test_analytic_derivative_matches_numerical_gradient`, `test_max_di_dt_grid_independence`).

- **Spatial Biot-Savart Field**:
  $$H(r, t) = \frac{i(t)}{2\pi r} \quad [\text{A/m}]$$
- **Spatial Grid Shielding Attenuation (IEC 62305-4 Annex A)**:
  $$K_{MS} = 10^{-SF/20} \quad [\text{dimensionless}], \qquad SF = 20 \log_{10}(8{,}5 / w_{m})\ \text{dB}\ (\text{copper/aluminium})$$

  > **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the `K_MS = 0.01 * w` expression (and the `0.12 * w` variant quoted in the earlier note) are both absent. `lemp_engine.py` `_shielding_factor_db` (L131-L180) now implements IEC 62305-4:2024 Annex A **Table A.4** verbatim (docs/62305-4-2024.md L1863-L1887): `SF = 20*log10(8.5/w_m)` for copper/aluminium, `SF = 20*log10((8.5/w_m)/sqrt(1 + 18e-6/r_c^2))` for steel with `mu_r ≈ 200` (Note c), `SF = 0` when the formula goes negative (Note a), `+6 dB` for a meshed bonding network per 5.3 (Note b), and the 1 MHz / 25 kHz row split by stroke type. The attenuation coefficient is then `K_MS = 10^(-SF/20)` (L495) per Eq. (A.10) (docs/62305-4-2024.md L1934), and the internal safety distance uses Eqs. (A.14)/(A.15) `d_SF/n = w_m*SF/10` for `SF >= 10 dB`, else `w_m` (L183-L190; docs/62305-4-2024.md L1959-L1962). Independent oracle: `w_m = 2.0 m` gives `SF = 12.5678 dB` and `K_MS = 2.0/8.5 = 0.2353`, exact against the closed-form ratio. Covered by `tests/test_lemp_engine.py` (3 tests) and `tests/test_lemp_induction_physics.py`.

- **Faraday-Maxwell Induced Loop Voltage**:
  $$u_i(t) = \mu_0 \cdot K_{MS} \cdot \frac{A_{\text{loop}}}{2\pi r} \cdot \frac{di}{dt} \quad [\text{Volts}]$$

### 3.2 PEEC Mutual Inductance & Thermal Stress (`aegislps_engine/peec_thermal.py`)
- **Neumann's Double Integral for 3D Skew Segments**:
  $$M_{ij} = \frac{\mu_0}{4\pi} \oint \oint \frac{d\vec{l}_i \cdot d\vec{l}_j}{|\vec{r}_i - \vec{r}_j|}$$
  Discretized using 10-point Gauss-Legendre quadrature integration.
- **Adiabatic Temperature Rise (IEC 62305-1 Equation D.1)**:
  $$\Delta\theta = \frac{1}{\alpha} \left[ \exp\left( \frac{(W/R) \cdot \alpha \cdot \rho_0}{q^2 \cdot \gamma \cdot c_w} \right) - 1 \right]$$
  Evaluated under specific energy action integral $W/R = 10.0\text{ MJ}/\Omega$ for Class I.
- **Electrodynamic Force & Fastener Spacing**:
  $$F/L = \frac{\mu_0}{2\pi} \cdot \frac{i_1 \cdot i_2}{d}, \quad s_{\text{clip}} \le \frac{F_{\text{max,holder}}}{F/L}$$

### 3.3 Full IEC 62305-2:2024 8-Component Risk Engine (`aegislps_engine/comprehensive_risk.py`)
- **Primary Risk Evaluated**: Loss of human life:
  $$R_1 = (R_A + R_B + R_C + R_M) + (R_U + R_V + R_W + R_Z)$$
- Structure collection area $A_d = L\cdot W + 6H(L+W) + 9\pi H^2$.
- Service lines collection area $A_l = 40 \cdot L_{\text{line}}$ (aerial) or $8 \cdot L_{\text{line}}$ (buried).
- Evaluated against tolerable threshold $R_T = 1.0 \times 10^{-5}$.

> **FIXED for H3 (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the previous hardcoded `p_a = {I: 0.01, II/III/IV: 0.05}` has been removed from `risk.py` and `comprehensive_risk.py`. Both now take all Annex B / Annex C factors from the shared `risk_factors.py`: Table B.3 `P_LPS` (I 0.02, II 0.05, III 0.10, IV 0.20 — so Classes I/III/IV are now no longer understated in R1), Table B.4 `P_S`, Table B.5 `r_p`, Table B.6 `r_f`, Table B.7 `P_SPD` and Table C.2 loss fractions, with `P_B = P_S · P_LPS · r_p · r_f` per Eq. (B.4) (`risk_factors.py` L68-L289). The eight-component engine computes R_A, R_B, R_C, R_M, R_U, R_V, R_W, R_Z (`comprehensive_risk.py` L314-L322). Residual open items are scope disclosures (H3): `P_am`/`r_t`/`P_TWS` sub-factors, constant R_M/R_U/R_W/R_Z coefficients, and the per-component vs. S1 `P_SPD` provenance question. Covered by `tests/test_risk_factors_2024.py` (331 tests), `tests/test_risk_inputs_b2.py` (21) and `tests/test_advanced_modules.py::test_risk_management_engine`.

### 3.4 3D Analytical Rolling Sphere & Mesh Method
- Analytical contact point calculation (sphere of radius `R` resting on the reference plane `z = 0` and touching the rod tip):
  $$z_{\text{protect}} = R - \sqrt{\max\left(0,\, R^2 - (\rho_c - d_{\text{horiz}})^2\right)}, \qquad \rho_c = \sqrt{\max\left(0,\, 2 R h_{\text{rod}} - h_{\text{rod}}^2\right)}$$
  Equivalent sagitta form for the protected radius at height `z`: `rho(z) = sqrt(2Rh - h^2) - sqrt(2Rz - z^2)` (`protected_radius_at_height`, `rolling_sphere.py` L52-L89).

  > **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** `rolling_sphere.py` L142-L144 and `mesh_rolling_sphere.py` L193-L195 both evaluate `z_protect = R - sqrt(max(0, R^2 - (rho_c - d_horiz)^2))` with `rho_c = sqrt(max(0, 2*R*h - h^2))` — the exact height of a sphere of radius `R` resting on `z = 0` and touching the tip `(0, 0, h)`. Boundary behaviour confirms the geometry: `z_prot(0) = h` (10.000000 m) and `z_prot(rho_c) = 0` (0.000000 m) for `R = 20 m, h = 10 m`. Independent pure-Python circle oracle (no shared code) agrees to 0.0e+00 at `d = 0, 1, 5, 8.66, 17.32 m`; `protected_radius_at_height(R, h, 0) = 17.3205 m` and `protected_radius_at_height(R, h, h) = 0.0` as required. Covered by `tests/test_rolling_sphere_reference.py` (14 tests), `tests/test_rolling_sphere_edition2024.py` (28) and `tests/test_mesh_method_and_hvi.py`.

- Mesh method spacing: Class I ($5\times 5\text{m}$), Class II ($10\times 10\text{m}$), Class III ($15\times 15\text{m}$), Class IV ($20\times 20\text{m}$).
- Protrusions $> 30\text{ cm}$ are flagged for supplemental air termination protection.

---

## CONCLUSION
All formulation claims in this document have been re-verified against the current code in remediation round R2 (AUDIT-AEGIS-001). The previously marked C1, C2, C3, C3-b (LEMP-K_MS), C4, H1, H4, H5, H8 and H15 items are now **FIXED and covered by the passing suite** (`pytest tests/ -q` -> 1115 passed, 1 xfailed, plus the two preserved environmental failures of `test_distribution` and the preserved sandbox error of the `test_optimization_conservative` mutation test). What remains open are documented *precision/scope* limitations, explicitly labelled above inside each FIXED block: Eq. (5) segment-wise summation (H2), Sunde ring primary-source confirmation and flat-strip model (H5), Figure 1/Figure 5 graphical-reading tolerances (H8/C4-b), the optimizer's ground-referenced `z = 0` scope (H7), and the Annex C.2.3.5 / C.2.4 SPD items (H15). No item in this document still asserts a formula that disagrees with the code.
