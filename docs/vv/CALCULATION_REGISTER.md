# Calculation Register (Deliverable 5)

**Status:** NOT VERIFIED. C-06/C-07 application scope and C-16 partial-risk scope are BLOCKED; the flat-strip model is NOT CALCULABLE (D-004). Table C.2 row/column mapping is now verified against the supplied copy (D-019).
**Recorded:** 2026-12-12 · **Verification commit:** see `docs/vv/RELEASE_REPORT.md`

Every implemented formula, its clause source, its independent oracle, and its verification state. State vocabulary: `VERIFIED`, `FAILED` (none remaining), `BLOCKED`, `NOT APPLICABLE`, `OUT OF SCOPE`.

| # | Formula / calculation | Module | Clause source | Independent oracle | State |
|---|---|---|---|---|---|
| C-01 | Separation distance s = (k_i/k_m)·Σ(k_c·l_n), single-length form s = (k_i/k_m)·k_c·l | `separation.py` | IEC 62305-3:2024 Cl. 6.3 Eqs (5)/(6), Tables 11–13 | Hand-computed Class I air case s = 1.200 m (SystemDiagnostics self-test + suite) | VERIFIED |
| C-02 | Rolling-sphere protection (R = 20/30/45/60 m, Class I–IV) | `rolling_sphere.py` | IEC 62305-3:2024 §5.2.2.2, Table 2 | Geometric oracle: protected/unprotected points at exact sphere tangency; cross-engine radius agreement (mesh/optimiser) | VERIFIED |
| C-03 | Protective-angle cone check | `protective_angle.py` | IEC 62305-3:2024 §5.2.2.1 | Cone-geometry oracle (disclosed digitization of angle table) | VERIFIED |
| C-04 | Mesh method a–f criteria + Table 2 +25 % one-dimension rule | `mesh_method.py` | IEC 62305-3:2024 §5.2.2.4 a–f, Table 2, §D.5.2.6.1 | Perimeter-preserving rule proven analytically; fixture criteria from clause anchors | VERIFIED (D-013) |
| C-05 | Arbitrary-mesh rolling-sphere screening | `mesh_rolling_sphere.py` | IEC 62305-3:2024 §5.2.2.2 (honest-screening scope) | Triangle/sphere distance oracle (near/far fixtures) | VERIFIED |
| C-06 | IEEE 80 shock-duration touch limit: `(1000 + 1.5·C_s·ρ_s)·k_t`, k_t = 0.116/√t_f (50 kg) or 0.157/√t_f (70 kg) | `touch_step.py` | IEEE Std 80-2013 Eq. (30); scope is AC grounding-fault evaluation, not a lightning-impulse limit | Independent equivalent-circuit derivation (two 3·C_s·ρ_s foot resistances in parallel); ρ=200 Ω·m, t=0.5 s, 50 kg → **213.26 V**. OCR extract is garbled; primary licensed text/applicability not independently verified. | **BLOCKED for lightning-impulse use** (D-001) |
| C-07 | Step voltage tolerance `(1000 + 6·C_s·ρ_s)·k_t` + prospective step = max 1 m difference at perimeter in the hemispherical screen | `touch_step.py` | IEEE 80-2013 Eq. (31), Cl. 16.5.2 | Independent monotonic-decay proof and hand calculation; application to lightning impulse not established | **BLOCKED for lightning-impulse use** (model scope) |
| C-08 | Nodal current sharing (admittance solve, k_c per branch) | `nodal.py` | Engine scope; k_c semantics per IEC 62305-3 Cl. 6.3 | Singular-matrix fail-closed test; conservation residual < 1e-9 A; GUI e2e CONVERGED residual 2.7e-15 A | VERIFIED |
| C-09 | k_c = K_S1/2 (shielded), 1 / 0.66 / 0.44 (unshielded by down-conductor count) | `induced_voltage.py` | IEC 62305-4:2024 Annex H (L4456–4468), Table H.2 | Hand-computed `kc == ks1_single/2` oracle; u_i2 = 1500 kV no-LPS fixture | VERIFIED (D-005) |
| C-10 | Induced voltage u_i (Eqs H.1–H.3), q=0 list rebuild | `induced_voltage.py` | IEC 62305-4:2024 Annex H, Tables H.1–H.3 | Independent list reconstruction from four shielding conditions + same-cable; solid-circuit ×1e-4 oracle | VERIFIED (D-006/007) |
| C-11 | PEEC thermal: adiabatic temperature rise + electrodynamic stress | `peec_thermal.py` | IEC 62305-4 + Table D.2 material constants | Oracle 21.598 K (abs 0.05 K) from hand-computed adiabatic step; Table D.2 constants exact (Al/steel/Cu/SS) | VERIFIED (D-008) |
| C-12 | Fastener/holder spacing vs 500 N capacity | `peec_thermal.py` | IEC 62561-4 (unbundled) | Caller-supplied capacity required; without it → NOT CALCULABLE (no fabricated 500 N default) | VERIFIED (D-009) |
| C-13 | Design optimisation (rod placement vs sphere radius) | `optimization.py` | IEC 62305-3 Table 2 radii | Mutation anchors with local `RandomState` (MT19937 stream preserved); Table-2 radius derivation test | VERIFIED (D-010) |
| C-14 | UQ Monte Carlo + Sobol-style screening indices, km ~ U(0.85, 1.0) | `uq_engine.py` | km modelling assumption (disclosed), NOT an IEC criterion | Screening threshold labelled "NOT an IEC criterion"; P95 = aleatory quantile (not confidence bound); deterministic seed | VERIFIED (D-011) |
| C-15 | BOM inspection schedule 1 yr visual / 3 yr complete (all classes); 0,2 Ω four-lead test; <10 Ω Fig-5 exemption | `bom_engine.py` | IEC 62305-3:2024 §D.7.2.2, §D.5.3.5.2.2, §5.4.2.2 | Clause-anchor assertions; SPD rows are labelled placeholders; §E fabricated citations removed | VERIFIED (D-012) |
| C-16 | Partial direct-strike R1 components in fast path; N_D uses N_SG = k·N_G; risk remains indeterminate | `risk.py` | IEC 62305-2:2024 Annex A Eq. (A.5), Annex B/Table C.2 | N_D independent oracle for 30×20×15 m: 0.0573086256/yr at N_G=2.5, k=2; risk result remains partial and explicitly indeterminate | **BLOCKED** (partial engine; other components not implemented) |
| C-17 | Comprehensive risk 8 components R_A..R_H, not-calculable propagation | `comprehensive_risk.py` | IEC 62305-2:2024 | total_r1 = 3-sum of computable components; 5-entry `not_calculable_components`; disclosures "0.1/0.5/0.2 multipliers" + "NOT CALCULABLE" asserted | VERIFIED (D-002) |
| C-18 | Loss factors L_T, L_D, L_F1/F2, L_O1/O2 (upper-value defaults for ranges) | `risk_factors.py` | IEC 62305-2:2024 Table C.2, printed p. 73 | Every category/factor value visually checked; high/normal row-spanning L_T/L_D cells mapped to both categories; very-high and low L_T/L_D cells are populated and independently tested through both engines | VERIFIED (D-019; see `TABLE_C2_SOURCE_VERIFICATION.md`) |
| C-19 | Earth-rod array resistance (Dwight multi-rod), s = 2·L spacing | `earth_rod_sizing.py` | Dwight formula; IEC 62305-3 Table 8 rod minima; s = 2L labelled MODELLING CHOICE | Dwight hand-check in self-test (2.51 Ω); status = target-based, never "COMPLIANT" | VERIFIED (D-017) |
| C-20 | Earth pit & backfill indicative sizing | `earth_pit.py` | Indicative only (62561-5/7 tables unbundled) | Status `SIZED_INDICATIVE_NOT_VERIFIED`; coating thickness None (62561-2 unbundled) | VERIFIED (D-017) |
| C-21 | PV array separation + bonding-bar cross-sections | `pv_module.py` | IEC 62305-3:2024 Tables 9/10; 62305-4 SPD | ≥6 mm² frame→bonding bar, ≥16 mm² bonding bar→earth assertions; Class I (10/350 µs) SPD wording | VERIFIED (D-018) |
| C-22 | SPD coordination cascade (energy + voltage protection) | `spd_coordination.py` | IEC 62305-4 SPD coordination practice | Cascade fixtures (Type 1 + Type 2) with status vocabulary ACTION_REQUIRED etc. | VERIFIED |
| C-23 | Multi-service SPD/bonding topology screening | `spd_multiservice.py` | IEC 62305-4:2024 C.2.6 | Metallic-port earthing-point requirement enforced (422 without) | VERIFIED |
| C-24 | HVI conductor screening (separation/route/impulse ratings) | `hvi_conductor.py` | Vendor-data screening scope (no built-in catalogue claims) | Vendor-evidence tests; unknown model rejected | VERIFIED |
| C-25 | Flat strip earth-electrode resistance | `earth_rod_sizing.py` (strip branch) | IEEE 142 Table 4-5 strip formulas **image-only in bundled text** | None obtainable; many incompatible strip formulas exist in literature | **NOT CALCULABLE (D-004)** — returns "not calculable", never a plausible number |
| C-26 | Project HMAC integrity seal (FIPS 198-1 keyed HMAC) | `domain/integrity.py`, `docx_renderer.py` | Cryptographic integrity, **not** a digital signature | Fake-digest-removed test; API fails closed 503 without key; e2e asserts disclosure | VERIFIED (D-014) |
| C-27 | Report provenance (SHA-256 input fingerprint, git revision, loaded editions) | `report_renderer.py`, `main.py` | Reproducibility requirement | Test asserts fake digest absent, "SCOPE NOTICE" present, verbatim provenance | VERIFIED (D-015) |
| C-28 | N_D = N_SG·A_D·C_D·10⁻⁶, N_SG = k·N_G (default k=2 when provider value unavailable) | `risk.py`, `comprehensive_risk.py` | IEC 62305-2:2024 Annex A.1 and Eq. (A.5) | Hand oracle: A_D=11,461.725 m², N_G=2.5, k=2, C_D=1 → 0.0573086256/yr; API and cross-engine tests | VERIFIED (limited to bundled extract and tested case) |

## Summary

- VERIFIED: 24 rows (including C-18 and C-28, each scoped to its tested evidence)
- BLOCKED: 3 rows (C-06/C-07 lightning-impulse scope; C-16 partial risk engine)
- NOT CALCULABLE: 1 row (C-25, D-004 — by design and by standing constraint)
- FAILED: none
