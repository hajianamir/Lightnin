# Fresh Three-Pass Remediation Verification and Calculation-Oracle Review

**Review date:** 2026-12-06  
**Repository:** `hajianamir/Lightnin`  
**Branch / revision:** `arena/b9d70064-lightnin` / `c0c1a7d734f369193e614b3ea701db6874515ca2`  
**Scope:** Fresh verification of the three remediation phases on this revision, plus a source-to-test/oracle review of the engineering-calculation test suite. This is a software verification and evidence-quality review, not engineering certification.

## Executive result

The three requested integrated verification passes completed successfully on the same checkout. Each pass ran the entire Python suite (including package distribution/wheel tests), Python dependency and configured static-quality gates, the frontend test suite, npm security audit, production frontend build, and `git diff --check`:

| Pass | Python suite | Python dependency/lint/format/type gates | Frontend/security/build gates | Outcome |
|---|---|---|---|---|
| 1 | 1,407 passed, 1 xfailed; 58.03 s | `pip check`, Ruff check, Ruff format check (101 files), configured mypy (6 source files): passed | 5 Vitest passed; npm audit: 0 vulnerabilities; TypeScript/Vite production build passed | Pass |
| 2 | 1,407 passed, 1 xfailed; 58.21 s | All passed | All passed | Pass |
| 3 | 1,407 passed, 1 xfailed; 57.59 s | All passed | All passed | Pass |

Each Python XML report records 1,408 collected tests, with one expected failure and no unexpected failures or collection errors. Wheel build/metadata and isolated-install smoke tests are included in the suite. `npm ci` completed before these passes (192 packages audited, no vulnerabilities), and `npm ls three-mesh-bvh` resolved the enforced 0.8.3 override. These are local results; GitHub Actions was not triggered.

The working tree had no tracked changes at the final check. Generated Python and frontend build outputs are ignored/untracked. Test logs and XML reports are in `/tmp/cpython312/fresh-three-phase-pass-{1,2,3}.{log,xml}` and are not repository deliverables.

## Remediation phases re-verified

The phase record in `docs/audits/PHASED_REMEDIATION_PLAN.md` was reviewed against this revision and the fresh runs above.

1. **Phase 1 — Engineering safety and validity:** the implemented gates remain explicit. Mesh rolling-sphere success is finite-sample screening, not a continuous coverage proof; TWS credit is not automatic and depends on complete inputs and user attestations. A passing suite cannot verify the asserted installation or field evidence.
2. **Phase 2 — Standards completeness and result disclosure:** missing/incomplete results remain indeterminate/not evaluated, optimizer output is screening-only, risk components retain provisional/unvalidated status, and HVI examples do not establish product or installation approval. The relevant current suite ran green; source evidence and project-specific inputs remain distinct from code tests.
3. **Phase 3 — Software integrity and modernization:** fresh Python lint/format/configured-mypy, frontend test, dependency audit, and production build gates all passed three times. Configured mypy covers six source files; it is not repository-wide type proof. The CI workflow was not run on GitHub's Node 24 runner.

One initial attempt to run the suite in the locally built CPython environment failed during collection because `_bz2` was absent. This was an environment setup issue, not a repository failure: the missing extension was compiled outside the repository against a local bzip2 library, then the complete suite passed. The locally built interpreter still lacks `_lzma`; the complete test suite did not require it. Consequently, report these as tests under a functional CPython 3.12.12 environment, not as validation of a complete CPython distribution build.

## Calculation review: what the green suite demonstrates

All 56 Python test modules and all 1,408 collected test cases ran in each full-suite pass. The focused numerical/source tests include (not exhaustive):

| Calculation family | Test coverage / evidence reviewed | Evidence class and remaining limit |
|---|---|---|
| Separation distance, route segments, IEC coefficients | `test_separation_distance.py`, `test_separation_eq5_multisegment.py` | Tests exercise factor mappings, validation, and implemented route logic. IEC 62305-3:2024 factors are compared to bundled text. The documented Eq. (5) versus simplified Eq. (6) scope distinction remains; tests do not certify every route/configuration against an authenticated standard copy. |
| Earthing L1, ring/strip, rods, pits, soil | `test_minimum_length_l1_figure5.py`, `test_earthing_ring_strip.py`, `test_earthing_ring_oracle.py`, `test_multi_rod_mutual.py`, `test_two_layer_wenner_exact.py`, related earth-pit and two-layer tests | Includes closed-form limits, numeric oracles, and some standards-/field-data-derived cases. Figure 5 values are digitized; rod mutual uses a stated uniform-leakage approximation; ring-model primary-source confirmation and site-specific soil/electrode model validity remain limitations. IEEE 81-2025 Annex G field traverses are the strongest external-data benchmark noted in the prior audit, but their bundled transcription and model-fit context are not independently authenticated here. |
| Touch/step and risk/TWS | `test_touch_step_physics.py`, `test_touch_step_probability_b2.py`, `test_risk_factors_2024.py`, `test_risk_inputs_b2.py` | Includes analytical equation/limit assertions and constants checked against bundled IEC/legacy IEEE text. IEEE Std 80-2013 is documented as Inactive-Reserved; those tests cannot be represented as compliance with a current active IEEE 80 edition. Risk-factor checks do not validate every Annex C component, input, or corrigendum interpretation. |
| Lightning current, LEMP, induced voltage | `test_lemp_heidler_physics.py`, `test_lemp_induction_physics.py`, `test_lemp_engine.py`, `test_annex_h_induced_voltage.py` | Analytic derivative/grid-independence tests, parameter checks, and closed-form attenuation/induction oracles provide useful numerical evidence. IEC parameters and clauses depend on bundled IEC 62305 text; shielding approximations and geometry/material assumptions still need engineering review. |
| Rolling sphere, protective angle, mesh screening | `test_rolling_sphere_reference.py`, `test_rolling_sphere_edition2024.py`, `test_protective_angle_figure1.py`, `test_mesh_sampled_coverage_gate.py` | Independent circle geometry and adversarial finite-sample cases test code behavior. A passing sample grid is intentionally indeterminate; figure-derived boundaries have reading tolerances. No continuous surface-coverage certificate is established. |
| Nodal current, PEEC, thermal/electrodynamic | `test_nodal_m1_verification.py`, `test_nodal_solver.py`, `test_peec_m2_verification.py`, `test_bom_pv_hvi_opt_peec_nodal_b6.py` | Conservation checks, hand-calculated/simple geometries, numerical comparisons, and regression cases test selected branches. They do not establish solver accuracy for every network topology, conditioning regime, transient, conductor arrangement, or thermal installation. |
| SPD coordination, earth bonding, services | `test_spd_coordination_annex_c.py`, `test_spd_multiservice_c26.py`, `test_earthing_spd_earth_b3.py`, `test_earthing_and_spd.py` | Exercises modeled coordination rules and scenarios. Standard table/protection-device selection provenance and exact equipment/site configuration remain evidence requirements; a test pass is not a coordination study approval. |
| Geometry, optimizer, PV, HVI and reports | `test_geometry_domain_b5.py`, `test_optimization_conservative.py`, `test_optimization_disclosure_h7.py`, `test_hvi_vendor_evidence.py`, `test_docx_result_status_disclosure.py` | Includes invariants, source-attributed product examples, mutation/screening limits, and assertions that missing data is not reported as success. It validates code and disclosed assumptions, not the supplied product, installation, optimality, certification, or report recipients' interpretation. |

The review also checked the previous detailed calculation audit, `docs/35_THREE_PASS_MATHEMATICAL_VERIFICATION_AUDIT.md`, which enumerates the formulas and its known H2/H5/H7/H8/H15 scope limitations. The current verification did not independently reproduce every formula in that document, and it does not upgrade the evidence status of those calculations.

## Oracle provenance and circularity assessment

A passing calculation test is meaningful only relative to its oracle. Current evidence falls into different categories, which should not be conflated:

- **Independent mathematical/numerical checks:** geometry derived independently for rolling-sphere cases; physical limits and conservation identities; analytic derivatives compared to numerical derivatives; closed-form special cases; selected quadrature or numerical comparisons. These can find implementation mistakes within their tested domains but are not exhaustive proofs.
- **Empirical/reference data:** IEEE 81-2025 Annex G Wenner traverse values are recorded in tests and compared with a two-layer model. The observations are field data as represented in the bundled document, not values generated by the implementation. The test nevertheless inherits the bundled transcription, fitting assumptions, measurement uncertainty, and stated tolerances; it validates selected measured traverses, not every soil structure.
- **Standards-derived constants and requirements:** several tests and implementation tables draw from `docs/62305-1-2024.md` through `docs/62305-4-2024.md`, `docs/80-2013.md`, and `docs/81-2025.md`. Comparing code to these files is not independent confirmation that the copies are complete, authentic, correctly transcribed, applicable, or current. The prior audit records official catalog/status checks, including a 2026-10 corrected IEC 62305-2 copy that still needs reconciliation with the bundled copy. Standards-derived tests can therefore share a common-mode source error with the implementation.
- **Self-consistency/regression checks:** some expected values are calculated from the same equation or constants as the implementation, or assert that output stays in an expected range. These prevent regressions and test edge behavior, but are weaker evidence of the equation's correctness than an independently sourced/derived oracle. Formula-to-test correspondence should be preserved when extending these tests.
- **Product-source checks:** two HVI examples cite manufacturer material, as detailed in `docs/audits/HVI_PRODUCT_EVIDENCE_AND_REVIEW_2026-12-06.md`. This verifies selected example ratings/arithmetic against the cited material, not supplied equipment, exact installation geometry/configuration, or suitability.

The relevant external standards/source set recorded by the existing audit includes IEC 62305 parts 1–4 (2024), IEC 62793 (2020), IEEE Std 81-2025, and the IEEE Std 80 status record. This review relied on the repository's prior documented catalog/source work plus source-to-test inspection; it did not obtain or authenticate licensed normative standards text, verify every clause against a controlled copy, resolve the IEC 62305-2 corrigendum, or commission independent calculations by a qualified power/lightning/earthing protection engineer. No specialist engineering agents or independent verifier were available or used.

## Disposition and required interpretation

- **Software repeatability:** PASS for three consecutive integrated local runs on this revision.
- **Test-oracle correctness:** mixed, domain- and oracle-dependent; selected strong independent checks exist, alongside bundled-source, fitted-data, and self-consistency tests.
- **Complete engineering correctness / standards compliance:** NOT ESTABLISHED by this review.
- **Engineering safety / construction approval:** NOT ESTABLISHED. Require current, controlled source editions/corrigenda, independently checked calculations, site-specific measurements and configuration evidence, and approval by a qualified responsible engineer before use in design or construction.

Do not infer that 1,407 passing tests mean 1,407 independent engineering requirements have been proven. Tests repeat code paths, can share the implementation's assumptions, and do not replace standards provenance or professional judgment.
