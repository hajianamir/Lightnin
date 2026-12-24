# Traceability Matrix (Deliverable 6)

**Status:** NOT VERIFIED. The complete IEC 62305-2 Table 3 calculation is available as the zoned risk engine (T-15); the earlier feasibility review is recorded in `IEC_62305-2_COMPONENT_FEASIBILITY.md`. IEEE 80 lightning-surge use is explicitly excluded; prospective voltages are additionally disclosed as a simplified hemispherical screen, not a full IEEE 80 grid analysis. Table C.2 mapping is verified in `TABLE_C2_SOURCE_VERIFICATION.md`.
**Recorded:** 2026-12-12 · Oracle anchors: `docs/vv/RESEARCH_BIBLIOGRAPHY.md` §A and the Workspace anchor list.

State vocabulary: `VERIFIED`, `FAILED`, `BLOCKED`, `NOT APPLICABLE`, `OUT OF SCOPE`.

| Req ID | Clause (oracle anchor) | Requirement (paraphrased, no standards text reproduced) | Implementation | Verification (tests) | State |
|---|---|---|---|---|---|
| T-01 | IEC 62305-3:2024 §6.3, Tables 11–13 | Separation distance from k_i, k_c, k_m, route length | `separation.py`, `StandardsRepository` params | `tests/test_distribution.py`, separation suite, SystemDiagnostics self-test (1.200 m) | VERIFIED |
| T-02 | IEC 62305-3:2024 Table 2 | Sphere radii 20/30/45/60 m by class | `rolling_sphere.py`, `mesh_method.py`, `optimization.py` (shared constants) | Cross-engine agreement + mutation anchors | VERIFIED |
| T-03 | IEC 62305-3:2024 §5.2.2.1 | Protective angle method | `protective_angle.py` | Cone-geometry tests (disclosed digitization) | VERIFIED |
| T-04 | IEC 62305-3:2024 §5.2.2.4 a–f | Mesh-method conditions incl. Table 2 +25 % rule | `mesh_method.py` | `tests/test_mesh_method_and_hvi.py` (D-013 oracles) | VERIFIED |
| T-05 | IEC 62305-3:2024 §5.2.2.2 | Rolling-sphere protection zones | `rolling_sphere.py` | Tangency-point oracles | VERIFIED |
| T-06 | IEC 62305-3:2024 §5.4.2.2 (Fig-5), §D.5.3.5.2.2 | <10 Ω exemption scope; 0,2 Ω four-lead ~10 A test scope | `bom_engine.py`, `earth_rod_sizing.py` | Clause-scoped assertions (D-012/D-017) | VERIFIED |
| T-07 | IEC 62305-3:2024 Table 7 | Minimum cross-sections (Cu 50 mm² configurations) | `bom_engine.py`, GUI nodal segments | BOM tests + e2e nodal payload | VERIFIED |
| T-08 | IEC 62305-3:2024 Table 8 | Rod minimum diameters by material | `earth_rod_sizing.py` | `test_earth_pit_and_rod_sizing.py` (applied 16/15/20/16 mm pass) | VERIFIED |
| T-09 | IEC 62305-3:2024 Tables 9/10 | Bonding-bar cross-sections (16/6 mm²) | `pv_module.py` | `test_bom_pv_hvi_opt_peec_nodal_b6.py` (D-018) | VERIFIED |
| T-10 | IEC 62305-3:2024 §D.7.2.2 | Inspection: 1 yr visual / 3 yr complete; severe 6 mo / 1 yr | `bom_engine.py` | BOM schedule assertions | VERIFIED |
| T-11 | IEC 62305-3:2024 Table 11 | k_i = 0.08/0.06/0.04 by class | `StandardsRepository`, GUI `kiForClass` | Repository tests + e2e "Table 11" assertion | VERIFIED |
| T-12 | IEC 62305-1:2024 Table 3 | Class peak currents 200/150/100 kA (first positive) | `risk.py` defaults, GUI UQ/nodal injections | Risk tests; GUI nodal payload comment + e2e | VERIFIED |
| T-13 | IEC 62305-1:2024 Table D.2 | Material constants (ρ, α, c, density) for Al/steel/Cu/SS | `peec_thermal.py` | Exact-constant assertions +21.598 K oracle | VERIFIED |
| T-14 | IEC 62305-1:2024 Table C.1 | W/R energy class values (10/5, 6/2, 5 MJ/Ω) | risk/thermal references | Bibliography §A values asserted where consumed | VERIFIED |
| T-15 | IEC 62305-2:2024 Tables 3/4, Clauses 8–9, Annexes A/B/C | Component event rates, probabilities, exposure factors, zone losses, frequency of damage, comparison per zone | `zoned_risk.py` (`/api/v1/calculations/zoned-risk-2024`); partial components in `risk.py`, `comprehensive_risk.py` | `test_zoned_risk_annex_f.py` (all Annex F risk and frequency tables), `test_zoned_risk_engine.py` (hand calculations, rejected inputs, API round trip) | VERIFIED for declared inputs; Annex E and TWS credit OUT OF SCOPE; not included in DOCX/PDF reports |
| T-16 | IEC 62305-2:2024 Table C.2 | Typical mean loss factors and range upper-value default | `risk_factors.py` | All category/factor cells checked against supplied copy; high/normal merged cells and all-category engine propagation tested | VERIFIED (D-019, low row corrected by D-033; source record) |
| T-17 | IEC 62305-4:2024 Annex H Eqs (H.1)–(H.3), Tables H.1–H.3 | Induced voltage, k_c = K_S1/2 | `induced_voltage.py` | `test_annex_h_induced_voltage.py` (52 tests) | VERIFIED |
| T-18 | IEC 62305-4:2024 §9.3.2.2 / Annex E | LEMP SPD/coordination context | `spd_coordination.py`, `spd_multiservice.py` | Coordination cascade + C.2.6 topology tests | VERIFIED |
| T-19 | IEC 62305-4:2024 C.2.6 | Multi-service metallic-port screening | `spd_multiservice.py` | `test_spd_multiservice_c26.py` | VERIFIED |
| T-20 | IEEE Std 80-2013 Scope 1.1, Eqs (30)/(31) | AC substation grounding-fault tolerable touch/step limits; lightning surges out of scope | `touch_step.py` | Supplied HTML source on `origin/main` at `2d0454e` excludes quantitative lightning-surge analysis; output states only limits are from IEEE 80 and is not a design approval or compliance verdict | VERIFIED for equation-limited AC screen; not full grid design; lightning use excluded (D-001) |
| T-21 | IEEE Std 80-2013 Cl. 16.5.2 | Maximum 1 m step begins at the perimeter; engine's prospective value is an explicitly simplified hemispherical estimate | `touch_step.py` | Independent arithmetic oracle for the stated hemispherical formula; output explicitly says this is not IEEE 80 grid/mesh-voltage analysis or lightning-surge assessment | LIMITED screen behavior verified; NOT full IEEE 80 design; lightning use OUT OF SCOPE |
| T-22 | IEEE Std 142-2007 rod formula | Rod resistance context | `earth_rod_sizing.py` | Dwight self-test | VERIFIED |
| T-23 | IEEE Std 142-2007 Table 4-5 (strip) | Flat-strip earth resistance | — (explicit gap) | None possible (image-only) | NOT CALCULABLE (D-004) |
| T-24 | IEC 62561-2:2025 / -4:2017 / -5:2023 / -7:2018 | Electrode criteria, fastener tests, housing load classes, enhancement compounds | Rod/pit engines | HTML sources on main source commit `2d0454e`; verified general coating criteria and housing test loads; actual product certifications, fastener capacity, and compound properties remain caller/product data | PARTIALLY VERIFIED; product-specific items remain not calculable/indicative |
| T-25 | NFPA 780 | Lightning protection system (NFPA framework) | Profile registered only | No calculations sourced | OUT OF SCOPE |
| T-26 | IEC 62305-3:2024 Table 5 | Down-conductor spacing | spacing inputs in separation/BOM | Spacing tests | VERIFIED |
| T-27 | Report integrity/reproducibility | Keyed HMAC seal + provenance | `docx_renderer.py`, `main.py` | `test_docx_report.py` seal/provenance tests | VERIFIED |
| T-28 | IEC 62305-2:2024 Annex A.1 / Eq. (A.5) | Convert N_G to N_SG and use N_SG in N_D | `risk.py`, `comprehensive_risk.py` | Independent 30×20×15 m oracle and default-factor cross-engine/API tests | VERIFIED (limited) |

## Gaps register

| Gap | State | Effect |
|---|---|---|
| Table C.2 populated cells and range default policy (D-019) | VERIFIED (limited to the supplied copy and implemented default policy) | See `TABLE_C2_SOURCE_VERIFICATION.md`; total risk is established only by the zoned engine (T-15) |
| Flat-strip electrode formulas (D-004) | NOT CALCULABLE | Returns "not calculable" per standing constraint |
| IEC 62561-2/-4/-5/-7 source coverage | PARTIALLY VERIFIED from HTML available on main at source commit `2d0454e` | Generic rod coating criteria and housing type-test loads are integrated; IEC 62561-4 generic test forces are not product capacity ratings; selected-product conformity and IEC 62561-7 resistivity/density remain product-specific inputs. Pit dimensions remain indicative. |
| NFPA 780 calculations | OUT OF SCOPE | Profile separation only |
