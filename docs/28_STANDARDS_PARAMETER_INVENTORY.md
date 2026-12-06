# Standards Parameter Inventory

- **Document ID**: DOC-PAR-001
- **Version**: 1.0.0-prototype
- **Status**: Implemented Engineering Prototype
- **Product Name**: AegisLPS (Provisional Working Title)

## IEC 62305-3:2024 Baseline Parameters

> **FIXED (AUDIT-AEGIS-001 / remediation round R2, verified by pytest 1115 passed / 1 xfailed):** the previous revision of this table cited the wrong clauses (**Table 10** instead of **Table 11** for `k_i`, **Table 11** instead of **Table 12** for `k_m`) and marked every row "Unverified prototype baseline". IEC 62305-3:2024 Table 10 is "Minimum dimensions of conductors connecting internal metal installations to the bonding bar" (docs/62305-3-2024.md L1687-L1695, cross-sections only — it contains no `k_i`/`k_m` values), whereas the separation-distance coefficients are defined in **Clause 6.3**: `k_i` in **Table 11** (L1815-L1821), `k_m` in **Table 12** (L1822-L1837), and `k_c` in **Table 13** (L1885-L1895). All rows below were re-read from those lines and are carried in `packages/standards-data/aegislps_standards/repository.py` (L28-L116) with `verification_status="verified"`.

| Parameter ID | Symbol | Description | Value | Unit | Source Clause | Verification Status |
|---|---|---|---|---|---|---|
| `ki_class_I` | $k_i$ | LPS Class I coefficient | 0.08 | dimensionless | IEC 62305-3:2024 Table 11 (L1819) | Verified against source text |
| `ki_class_II` | $k_i$ | LPS Class II coefficient | 0.06 | dimensionless | IEC 62305-3:2024 Table 11 (L1820) | Verified against source text |
| `ki_class_III_IV` | $k_i$ | LPS Class III/IV coefficient | 0.04 | dimensionless | IEC 62305-3:2024 Table 11 (L1821) | Verified against source text |
| `km_air` | $k_m$ | Air insulating medium factor | 1.0 | dimensionless | IEC 62305-3:2024 Table 12 (L1826) | Verified against source text |
| `km_solid` | $k_m$ | Concrete/brick/wood insulating medium factor | 0.5 | dimensionless | IEC 62305-3:2024 Table 12 (L1827) | Verified against source text |
| `km_insulating_standoff` | $k_m$ | FRP/PE/PVC insulating stand-off, minimum length 0,5 m | 0.7 | dimensionless | IEC 62305-3:2024 Table 12 NOTE 1 (L1828-L1834) | Verified against source text |
| `kc_n_1_isolated` | $k_c$ | Approximated `k_c` for 1 down conductor (isolated LPS only) | 1.0 | dimensionless | IEC 62305-3:2024 Table 13 (L1889) | Verified against source text |
| `kc_n_2` | $k_c$ | Approximated `k_c` for 2 down conductors | 0.66 | dimensionless | IEC 62305-3:2024 Table 13 (L1890) | Verified against source text |
| `kc_n_3_or_more` | $k_c$ | Approximated `k_c` for 3 and more down conductors | 0.44 | dimensionless | IEC 62305-3:2024 Table 13 (L1891) | Verified against source text |
| `kc_earth_resistance_fallback` | $k_c$ | Assumed `k_c` when single earth-electrode resistances differ by more than a factor of 2 | 1.0 | dimensionless | IEC 62305-3:2024 Table 13 (L1892-L1895) | Verified against source text |

### Consumption of these parameters

- `separation.py` reads `ki_class_I` / `ki_class_II` / `ki_class_III_IV` in `_get_ki()` (module L39-L52), `km_air` / `km_solid` / `km_insulating_standoff` in `_get_km()` (L54-L67), and `kc_n_1_isolated` / `kc_n_2` / `kc_n_3_or_more` / `kc_earth_resistance_fallback` in `_resolve_kc()` (L69-L106). A missing parameter raises `ValueError` rather than silently defaulting (L31-L37).
- The `k_i`/`k_m` values above are the inputs to IEC 62305-3:2024 Clause 6.3.2 Eq. (6) `s = (k_i/k_m) * k_c * l` (docs/62305-3-2024.md L1865).
- Verified by `tests/test_separation_distance.py` (31 tests, incl. `test_standards_repository_clause_6_3_parameters_and_no_silent_fallback`, `test_table_12_note_1_insulating_standoff_km_07`).

> **Scope note (unchanged):** this inventory lists only the separation-distance parameters held in the standards repository. Parameters consumed by other engines (rolling-sphere radii from Table 2, Heidler waveform constants from IEC 62305-1 Table B.1, SPD coefficients from IEC 62305-4 Annex C) are documented in their own module headers and in `docs/29_FORMULA_INVENTORY.md` / `docs/35_THREE_PASS_MATHEMATICAL_VERIFICATION_AUDIT.md`, not here.
