# Standards Register (Deliverable 4)

**Status:** VERIFIED (register complete; framework separation enforced in code by `aegislps_standards.profiles.profile_for_engine`)
**Recorded:** 2026-12-12

Rule enforced throughout: **IEC, IEEE, NFPA and EN frameworks are never blended into a single "compliant" result.** IEEE Std 80 AC touch/step equations are never used as lightning-impulse safety calculations (the impulse adaptation is explicitly labelled and disclosed in `touch_step.py`).

## 1. Bundled clause-verification oracles (repo `docs/`, read-only)

| File | Standard | Role in this verification |
|---|---|---|
| `docs/62305-1-2024.md` | IEC 62305-1:2024 | Tables D.2 (material constants), D.7 (inspection), C.1 (peak currents, W/R energies), Table 3 (class currents) |
| `docs/62305-2-2024.md` | IEC 62305-2:2024 | Table C.1 (risk params), **Table C.2 (all category/factor cells checked against supplied copy; range defaults documented, see D-019)**, Table 3, Annex B (fire RF) |
| `docs/62305-3-2024.md` | IEC 62305-3:2024 | §5.2.2.1/§5.2.2.2 (angle/rolling sphere), §5.2.2.4 (mesh a–f), §5.4.2.2 (earth ≤10 Ω Fig-5), Tables 2/5/7/8/9/10/11/12/13, §D.5.3.5.2.2 (0,2 Ω), §D.7.2.2 (inspection), Annex D.5.2.6.1 |
| `docs/62305-4-2024.md` | IEC 62305-4:2024 | Annex H (Eqs H.1–H.3, Tables H.1–H.3, k_c = K_S1/2), §9.3.2.2, Annex E, SPD coordination C.2.6 |
| `docs/80-2013.md` | IEEE Std 80-2013 | Eqs (30)/(31) touch/step grounding-fault equations (D-001; 1.5 touch coefficient; impulse application BLOCKED), Eq (27)/(B.5) |
| `docs/81-2025.md` | IEEE Std 81-2025 | Grounding-system testing context (reference only; not an oracle for implemented formulas) |
| `docs/142-2007.md` | IEEE Std 142-2007 (Green Book) | Rod formula context; **strip formulas image-only → D-004 stays `not calculable`** |

No standards text from these files is copied into any deliverable; only clause identifiers, anchors, and independently computed values are cited. The bundled IEEE 80 OCR is visibly corrupted in the tolerable-touch equation and is not treated as the authority for the corrected coefficient.

## 2. Engineered profiles (`packages/standards-data/aegislps_standards/profiles.py`)

| profile_id | Framework | Status | Use |
|---|---|---|---|
| `iec-62305-1:2024` | IEC | VERIFIED | Material constants, peak currents, inspection periods |
| `iec-62305-2:2024` | IEC | Table C.2 verified against supplied copy (D-019); other parameters retain their individual states | Risk parameters, loss factors |
| `iec-62305-3:2024` | IEC | VERIFIED | Separation, geometry, earthing, cross-sections, rod minima |
| `iec-62305-4:2024` | IEC | VERIFIED | LEMP/induced voltage, SPD |
| `ieee-80-2013` | IEEE | VERIFIED | Touch/step tolerable voltages (impulse-labelled adaptation) |
| `ieee-142-2007` | IEEE | PARTIAL | Rod formula context; strip model NOT CALCULABLE (D-004) |
| `nfpa-780` | NFPA | OUT OF SCOPE | Profile registered for separation only; no bundled NFPA text, no calculations sourced |
| `en-124` | EN | NOT APPLICABLE | Traffic-loading context for earth-pit sizing only |

`profile_for_engine` enforces the single-owner rule: a calculation module may consume exactly one framework profile per computation.

## 3. Parameter repository (`StandardsRepository`)

| Parameter ids | Standard | Source clause | Status |
|---|---|---|---|
| `ki_class_I` / `ki_class_II` / `ki_class_III_IV` | IEC 62305-3:2024 | Table 11 | VERIFIED (single-sourced by D-011) |
| `kc_earth_resistance_fallback`, `kc_n_1_isolated`, `kc_n_2`, `kc_n_3_or_more` | IEC 62305-3:2024 | Clause 6.3 / Table 12 region | VERIFIED (consumed by separation) |
| `km_air` / `km_solid` / `km_liquid` (+ insulating variants) | IEC 62305-3:2024 | Table 12 | VERIFIED |
| Sphere radii 20/30/45/60 m (Class I–IV) | IEC 62305-3:2024 | Table 2 | VERIFIED (rolling sphere, mesh, optimiser agree — mutation anchor test) |
| Rod minimum diameters Cu 15 / Cu-coated 14 / HDG 14 / SS 15 mm | IEC 62305-3:2024 | Table 8 | VERIFIED (D-017) |
| Down-conductor cross-sections (e.g. Cu 50 mm²) | IEC 62305-3:2024 | Table 7 | VERIFIED (D-012/BOM, GUI nodal segments) |

`list_parts()` (D-015) reports only editions actually loaded (`IEC 62305-3:2024` parameters present); report provenance never claims editions that are not loaded.

## 4. Framework-separation guards (tests)

- `profile_for_engine` single-owner rule — enforced in `profiles.py`, exercised by the suite.
- Touch/step docstring + tests ban use of IEEE 80 AC equations as lightning-impulse calculations (D-001).
- Risk engines consume IEC profiles only; IEEE 142 content is never imported by IEC modules.
- No test or deliverable combines IEC + IEEE + NFPA results into one compliance claim.
