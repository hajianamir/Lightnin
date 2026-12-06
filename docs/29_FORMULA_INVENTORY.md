# Formula Inventory

- **Document ID**: DOC-FORM-001
- **Version**: 1.0.0-prototype
- **Status**: Implemented Engineering Prototype
- **Product Name**: AegisLPS (Provisional Working Title)

## 1. Separation Distance Equation
Governing Equation:
$$s = k_i \cdot \frac{k_c}{k_m} \cdot l$$

Where:
- $s$: Required separation distance [m]
- $k_i$: LPS Class coefficient ($0.08, 0.06, 0.04$)
- $k_c$: Current sharing factor per IEC 62305-3:2024 **Table 13** — approximated from the number `n` of down conductors: `n = 1` (isolated LPS only) `1.0`, `n = 2` `0.66`, `n >= 3` `0.44`; `k_c = 1.0` if the earth resistances of the individual earth electrodes differ by more than a factor of 2
- $k_m$: Insulating material factor ($1.0$ for air, $0.5$ for concrete/brick/wood, $0.7$ for an FRP/PE/PVC insulating stand-off of minimum length 0,5 m)
- $l$: Spatial route length along conductor to nearest earth or equipotential bonding point [m]

> **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the stale H1 description above this block no longer matches the code. `separation.py` resolves `k_c` in `_resolve_kc()` (module L69-L106) from `project.down_conductor_count` and `project.earth_resistances_within_factor_2` via the standards repository keys `kc_n_1_isolated` (1.0), `kc_n_2` (0.66), `kc_n_3_or_more` (0.44) and `kc_earth_resistance_fallback` (1.0) — i.e. IEC 62305-3:2024 Table 13 (docs/62305-3-2024.md L1889-L1891, fallback rule L1894-L1895). `len(project.segments)` is no longer read anywhere in the module. `l` is `SeparationPoint.route_length_to_bonding_m` when supplied; the `node.z` shortcut survives only as an explicitly warned approximation for a straight vertical down conductor (module L108-L151, trace source `node.z vertical approximation`, `CalculationStatus.WARNING`). Verified by `tests/test_separation_distance.py` (31 tests, incl. `test_segment_list_does_not_change_kc`, `test_table_13_n1_isolated_lps_warns_and_uses_kc_1`, `test_calculated_formula_trace_contains_6_3_2_eq_6_table_13_and_l_source`). Residual open item (H2, scope not defect): the multi-segment Eq. (5) form `s(P) = (k_i/k_m) * Σ k_cj·l_j` is not implemented; only the simplified Eq. (6) is.

## 2. Nodal Current Admittance System
$$\mathbf{Y} \cdot \mathbf{V} = \mathbf{I}$$

Where $\mathbf{Y}$ is the sparse nodal conductance matrix, $\mathbf{I}$ is the lightning impulse current injection vector, and $\mathbf{V}$ is the solved node potential vector.
