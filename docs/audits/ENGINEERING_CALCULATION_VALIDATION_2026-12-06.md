# Engineering calculation source and regression review — 2026-12-06

## Scope and conclusion

This is a bounded source-to-test review of selected high-consequence calculations and gates in the current AegisLPS working tree. It is **not** a certification, independent professional engineering review, or verification of every equation, product assumption, installation, or report. No specialist engineering agents or external verifier were available, and none is claimed.

Selected calculation behavior is tied to source material and regression tests below. The project-wide Python suite, including the numerical reference/oracle tests, passed three consecutive times under CPython 3.12.12 after the HVI evidence and frontend warning fixes. That establishes repeatable software behavior against the encoded test oracles; it does not independently establish that every oracle is complete or that every design is safe or standards-compliant.

## Primary-source editions and scope checked

Official standards-catalog pages were consulted on 2026-12-06:

- [IEC 62305-1:2024](https://webstore.iec.ch/en/publication/27136) — general principles; current third edition replaces the 2010 second edition. Its listed technical changes include public-relevance loss and updated surge-current specifications.
- [IEC 62305-2:2024](https://webstore.iec.ch/en/publication/28137) — lightning risk management. IEC describes the third edition as introducing a combined risk concept and TWS-enabled temporary measures, among other changes. The catalog page identifies a corrected version dated 2026-10 and includes Corrigendum 1:2024.
- [IEC 62305-3:2024](https://webstore.iec.ch/en/publication/33680) — physical damage and life hazard, including touch/step protection. The catalog identifies this as the valid third edition replacing 2010 and notes revisions to separation-distance methods and air-termination positioning.
- [IEC 62305-4:2024](https://webstore.iec.ch/en/publication/29590) — surge protection measures for electrical/electronic systems; third edition replaces 2010.
- [IEC 62793:2020](https://webstore.iec.ch/en/publication/64935) — thunderstorm-warning-system characteristics for preventive measures; second edition replaces 2016.
- [IEEE Std 81-2025 approval listing](https://standards.ieee.org/about/sasb/sba/19jun2025/) — IEEE SA lists approval of the 2025 grounding-measurement guide. The repository's `docs/81-2025.md` contains the Annex G example data used by its exact two-layer Wenner tests.
- [IEEE Std 80 status page](https://standards.ieee.org/ieee/80/4089/) — the page lists IEEE Std 80-2013 as **Inactive-Reserved** (inactivated 2024-03-21); a successor project is in development. Some `touch_step.py` formula assumptions still cite 80-2013. Treat those results as an explicitly scoped legacy-method calculation, not as a claim of current IEEE-standard compliance.

The repository contains text copies at `docs/62305-1-2024.md`, `docs/62305-2-2024.md`, `docs/62305-3-2024.md`, `docs/62305-4-2024.md`, `docs/80-2013.md`, and `docs/81-2025.md`. Their licensing, source-file provenance, completeness, corrigendum incorporation, and exact correspondence to the currently sold texts were **not independently authenticated** in this review. In particular, compare the bundled 62305-2 text against IEC's 2026-10 corrected version before using it for a compliance claim.

## Source-to-test checks performed

| Subject | Authoritative basis consulted | Executed regression evidence | What this establishes / does not establish |
|---|---|---|---|
| IEC 62305-3 positioning and separation-distance factors | Bundled IEC 62305-3:2024 text, including Tables 11–13 and Clause 6.3 as cited in `docs/35_THREE_PASS_MATHEMATICAL_VERIFICATION_AUDIT.md`; official catalog confirms edition/scope | `tests/test_separation_distance.py`, `tests/test_separation_eq5_multisegment.py` | Tests pin the current implemented factor mapping and outputs. The repository's documented segment-wise Eq. (5) gap remains: simplified Eq. (6) is used; do not imply full general-method equivalence.
| Type-B ring L1 criterion | Bundled IEC 62305-3:2024 Clause 5.4.2.3 / Figure 5; `docs/35_THREE_PASS_MATHEMATICAL_VERIFICATION_AUDIT.md` records the equivalent enclosed-radius criterion and digitization tolerance | `tests/test_earthing_ring_strip.py`, `tests/test_minimum_length_l1_figure5.py` | Regression guards prevent circumference from substituting for enclosed equivalent radius and pin figure-derived values. Figure digitization remains approximate (documented ±0.5 m); it is not a certified tabulated interpretation.
| TWS credit in risk inputs | IEC 62305-2:2024 Annex B and Clause 7 source text in `docs/62305-2-2024.md`; IEC 62793:2020 catalog scope | `tests/test_risk_inputs_b2.py`, `tests/test_risk_factors_2024.py`, `tests/test_touch_step_probability_b2.py` | No credit by default; requires inputs/attestations and tests enforce the applicable gates. User attestations are not independently evidenced, nor does the software certify a TWS.
| IEC risk-factor tables | Bundled IEC 62305-2:2024 Tables B.3–B.7 | `tests/test_risk_factors_2024.py` | Code constants are regression-compared with values represented in the bundled text. It does not verify the bundled text's provenance or all risk equations, and 2026 corrigendum alignment remains a release check.
| Two-layer Wenner apparent resistivity | IEEE Std 81-2025 Annex G, Table G.1 (as represented in `docs/81-2025.md`); official IEEE SA approval listing | `tests/test_two_layer_wenner_exact.py` | Model reproduces the reference traverse cases and pins layer limits, uniform-soil identity, scale behavior, and numerical guards. This is the strongest external-data benchmark in this review; field interpretation and the separate grounding-resistance model remain outside that proof.
| Touch/step screening | IEEE Std 80-2013 legacy clauses as cited in source and the repository's prior audit | `tests/test_touch_step_physics.py`, `tests/test_touch_step_probability_b2.py` | Fix and tests pin the maximum perimeter step convention and numerical guards. IEEE 80's status means this is not evidence of compliance with a current active IEEE 80 edition.
| Rod-array mutual/resistance numerics | Closed-form/image-term analysis and independent numerical oracle documented in `docs/35_THREE_PASS_MATHEMATICAL_VERIFICATION_AUDIT.md` | `tests/test_multi_rod_mutual.py`, `tests/test_earthing_ring_oracle.py` | Regression and numerical-invariant evidence for implemented approximations; it does not replace a design-specific soil/electrode model or independent review.
| Sampled mesh rolling-sphere coverage | Finite-sample geometry invariant, not a claim of standard continuous proof | `tests/test_mesh_sampled_coverage_gate.py`, `tests/test_rolling_sphere_reference.py` | An exposed sample can disprove coverage; all-pass finite samples remain uncertified/indeterminate. No continuous face-coverage certificate is claimed.
| DOCX executive status disclosure | Status text must be derived only from supplied results; no generic resistance threshold or missing-data success claim | `tests/test_docx_result_status_disclosure.py`, `tests/test_api_error_mapping.py`, `tests/test_optimization_report_disclosure_h7.py` | Tests ensure missing domains are `NOT EVALUATED`, optimizer output is `SCREENING ONLY`, all separation outputs are aggregated, and numeric convergence/resistance is not misrepresented as compliance. This verifies report wording/logic, not the validity of the underlying calculation.
| HVI vendor-source example checks | Manufacturer-published DEHN HVI power 819160 and OBO isCon Pro 75 SW 5408008 product sheets and applicable OBO Table 8 | `tests/test_hvi_vendor_evidence.py` | Pins source-attributed equivalent separation, maximum route, and impulse-current values, then checks the current arithmetic. Unresolved configuration/bonding data yields `INDETERMINATE`; no product or installation is approved.

The focused engineering group (separation, sampled coverage, earthing, Wenner, touch/step, LEMP, and risk factors) had a separate earlier run of **531 passed**. The current three full-suite passes below include the Phase 2 report-disclosure and HVI source/rating changes and are the latest repeatability gate.

## Explicit limitations and release follow-ups

1. Do not use this report, a green test result, or an app result as approval for construction or as a PE/chartered-engineer sign-off. Site-specific soil, geometry, materials, equipment, hazards, installation, inspection, and jurisdictional requirements remain outside unit tests.
2. The IEC 62305-2 catalog now exposes a 2026-10 corrected copy. Confirm the repository copy and all risk equations/parameters against that version and maintain edition/corrigendum provenance in the standards data before making an IEC compliance claim.
3. IEEE Std 80-2013 is Inactive-Reserved. Keep touch/step outputs labeled as the method/version actually used; do not call them “IEEE 80 compliant” without a current applicable basis and expert disposition.
4. `docs/35_THREE_PASS_MATHEMATICAL_VERIFICATION_AUDIT.md` records remaining scope limits including the simplified separation-distance path, graph-digitized standards figures, approximations in electrode and grounding models, and calculation domains. Those limits remain active; this report does not close them.
5. Product-specific manufacturer sources now exist for two reference SKUs, documented in `docs/audits/HVI_PRODUCT_EVIDENCE_AND_REVIEW_2026-12-06.md`; this does not select a product for a project or validate the delivered product/configuration. HVI installation acceptance and independent approval remain unresolved; API results explicitly state `NOT_REVIEWED` / `NOT_APPROVED`. Site data, continuous coverage certification, and standards-copy provenance also remain open.
6. The codebase supports many other calculations (SPD coordination, lightning-current waveforms, induced voltage, thermal sizing, PV, optimizer, etc.). A test suite passing cannot be extrapolated into full standards accuracy for every branch or scenario.

## Three-pass software verification record

Each pass ran the integrated gates below on the same branch and workspace **after the Phase 2 report-status/HVI changes and the Three.js chunk/dependency fixes**. CPython was the locally built **3.12.12** runtime. Before the three passes, clean `npm ci` completed using **Node 22.22.3/npm 10.9.8** (192 packages audited, 0 vulnerabilities, no deprecation warning); `npm ls three-mesh-bvh` resolved `@react-three/drei@9.122.0 -> three-mesh-bvh@0.8.3` with the root override applied. The GitHub workflow specifies Node 24, so the CI runner remains a release verification step. Generated package `build/` copies were removed between Python tests and mypy, because wheel tests create duplicate source trees that otherwise invalidate module discovery.

Commands, in order for each pass:

```sh
LD_LIBRARY_PATH=/tmp/cpython312/opt/lib:/tmp/cpython312/opt/lib64 \
  /tmp/cpython312/venv/bin/python -m pytest -q tests/ --junitxml=/tmp/cpython312/three-warning-fix-pass-N.xml
rm -rf packages/domain-model/build packages/geometry/build packages/reporting/build packages/standards-data/build
LD_LIBRARY_PATH=/tmp/cpython312/opt/lib:/tmp/cpython312/opt/lib64 \
  /tmp/cpython312/venv/bin/python -m pip check
LD_LIBRARY_PATH=/tmp/cpython312/opt/lib:/tmp/cpython312/opt/lib64 \
  /tmp/cpython312/venv/bin/python -m ruff check .
LD_LIBRARY_PATH=/tmp/cpython312/opt/lib:/tmp/cpython312/opt/lib64 \
  /tmp/cpython312/venv/bin/python -m ruff format --check .
LD_LIBRARY_PATH=/tmp/cpython312/opt/lib:/tmp/cpython312/opt/lib64 \
  /tmp/cpython312/venv/bin/python -m mypy --config-file mypy.toml
npm test
npm audit --audit-level=moderate
npm run build --workspace=apps/web
git diff --check
```

| Pass | Python tests | Python/dependency quality gates | Frontend/security/build gates | Result |
|---|---|---|---|---|
| 1 | 1,407 passed, 1 xfailed (50.03 s) | pip check clean; Ruff check passed; 101 files formatted; mypy 6 source files passed | 5 Vitest passed; 0 audit vulnerabilities; production build passed with no chunk/cycle warning | Pass |
| 2 | 1,407 passed, 1 xfailed (48.99 s) | Same: all passed | Same: all passed | Pass |
| 3 | 1,407 passed, 1 xfailed (49.49 s) | Same: all passed | Same: all passed | Pass |

The production bundle now has neither a Vite **large-chunk-size** warning nor a Rollup **circular-chunk** warning. The Three.js dependency graph is split into `three-core` (319.57 kB minified; 87.80 kB gzip) and `three-renderers` (363.55 kB; 92.43 kB gzip). The chunk boundary places the renderer-coupled materials and loaders (`ShaderMaterial`, `RawShaderMaterial`, `Materials`, `PMREMGenerator`, `MaterialLoader`, and `ObjectLoader`) alongside renderers; this removes the back-edge instead of suppressing the warning or raising Vite's size limit. The root npm override moves Drei's transitive `three-mesh-bvh` from deprecated 0.7.8 to 0.8.3, whose peer range accepts Three >=0.159.0; clean install, dependency tree, frontend tests, and build all pass, with no deprecation warning. The 3D scene remains lazy-loaded. The Starlette/httpx TestClient fallback deprecation is also no longer reproduced: with `StarletteDeprecationWarning` treated as an error, `GET /health` returned 200 under the added `httpx2` dev dependency.

The GitHub Actions workflow itself was not triggered. Local gates are not a substitute for CI on the hosting runner or an independent engineering review.
