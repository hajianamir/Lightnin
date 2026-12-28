# Release Report (Deliverable 15)

**Historical release-candidate record:** 2026-12-12 · **Historical branch:** `arena/bbc0e4ed-lightnin` · **Historical baseline:** `120f205f20729a2044e1038442e371f184c5d75d`

> **Follow-up audit notice (2026-12-12):** this report records the historical release-candidate run only. The independent audit of merge `a43b2890595b470b9b399112ebde0a230b34dd83` found and corrected D-001 and D-021. Those corrections, current gate results, and remaining scope blockers are tracked in [`INDEPENDENT_AUDIT_2026-12-12.md`](INDEPENDENT_AUDIT_2026-12-12.md). The verdict remains **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.
**Release-candidate commit:** `91dde94bdd06ef5ee5c728e474a469f54c17e416` (deliverables; preceded by remediation commits `b5e47c9`, `23beafe`; baseline `120f205f20729a2044e1038442e371f184c5d75d`).

---

# FINAL VERDICT: NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE

---

## 1. Why the verdict is NOT VERIFIED

The standing rule for this engagement: **any required item that is `FAILED` or `BLOCKED` forces the overall verdict to `NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE`.**

The current blockers are not the former IEEE 80 lightning-surge scope question, which is now explicitly excluded from supported use, nor the Table C.2 transcription, which was checked against the supplied copy. Current outstanding issues include:

- **Partial IEC 62305-2 risk assessment (C-16/T-15 scope).** The engines do not implement all required risk components and remain indeterminate; checked Table C.2 data does not make the overall risk assessment complete.
- **Other unverified engineering models and product/site evidence.** Generic source criteria have been incorporated where supported, but model applicability and actual selected-product/site performance are not established by standards-source updates or software tests.
- **Incomplete release gates.** Local Python, static, and frontend gates passed in the current follow-up; browser e2e could not launch due missing `libnspr4.so`, and remote CI was not checked.

The supplied historical automated-gate results did not detect D-001 or D-021. Those defects were corrected in later follow-ups; D-019 was resolved against the supplied copy. The incomplete IEC risk calculation and other unverified models continue to preclude an engineering-reliance verdict.

## 2. What IS verified (state summary)

| Area | State |
|---|---|
| Source baseline frozen + recorded (`BASELINE.md`) | VERIFIED |
| Line-by-line source review (all first-party code, ledger) | VERIFIED (Phase 2 COMPLETE) |
| Deep research per subject before changes (bibliography §A oracles) | VERIFIED |
| Standards-profile separation (IEC/IEEE/NFPA/EN, single-owner rule) | VERIFIED |
| Calculation register (28 rows) | Current: C-16/C-17 BLOCKED for partial IEC 62305-2 risk; C-06/C-07 limited to the disclosed AC screen with lightning use excluded; C-18 verified; C-25 NOT CALCULABLE |
| Traceability matrix (28 requirements) | Current: T-15 partial-risk BLOCKED; T-20/T-21 verified for restricted AC screen with lightning use OUT OF SCOPE; T-16 verified; T-23 NOT CALCULABLE; T-24 partly verified with product/site data limitations; T-25 OUT OF SCOPE |
| Correct/complete implementation of remediated defects | Historical statement; follow-up D-001 and D-021 code fixes passed local checks, but full engineering scope is not verified |
| Independent verification loop | Historical statement; follow-up audit limited to D-001/D-021 and did not independently re-audit all models |
| GUI on the same verified core | Historical claim; follow-up GUI e2e not run |
| GUI e2e via GitHub Actions | Historical 22/22 result; not rerun/checked during follow-up |
| CI release gates | Historical workflow wiring; remote Actions result not checked during follow-up |
| Benchmarks | Follow-up local benchmark passed corrected touch equation-only oracle; not a release qualification |
| Defect register at historical RC | Historical defect states were superseded by follow-up D-001/D-019/D-021 verification; see current entries in `DEFECT_REGISTER.md` |
| Documentation package | Historical package updated with follow-up audit; residual claims remain scoped in current addendum |

## 3. Historical gate results (release candidate; see follow-up addendum for current gates)

- `pytest tests/ -q` → **1464 passed, 2 skipped, 1 xfailed**
- `ruff check .` / `ruff format --check .` → pass (105 files)
- `mypy --config-file mypy.toml` → pass
- `vitest run` → 5 passed; `tsc --noEmit` → pass; `vite build` → pass
- `npm audit --audit-level=moderate` → 0 vulnerabilities (at install time of release candidate)
- GUI e2e `node tests/e2e/gui_e2e.mjs` → **ALL 22 CHECKS PASSED**
- GUI preset contract `pytest tests/test_gui_calc_presets.py` → 19 passed
- Benchmarks `benchmarks/bench_core.py --iterations 200` → exit 0 (3/3 oracles matched)

## 4. Defect register outcome

| ID | Subject | State |
|---|---|---|
| D-001 | Touch coefficient correction plus application-scope handling | RESOLVED for restricted AC grounding-fault screen; lightning-surge use explicitly excluded |
| D-002..D-015, D-017, D-018 | Other registered defects at historical RC | HISTORICAL RESOLVED claims; not re-audited here |
| D-016 | GUI fabricated values / badge wording / silent catches | HISTORICAL RESOLVED; not re-audited here |
| D-019 | Table C.2 category/factor mapping | RESOLVED against supplied IEC 62305-2:2024 copy (limited) |
| D-020 | GUI/API payload contract breaks (found by e2e) | HISTORICAL RESOLVED |
| D-021 | Simple risk engine omitted N_G→N_SG conversion | FIXED in follow-up working tree; full-gate verification pending |

## 5. Outstanding upgrades (Phase 11 backlog, in priority order)

1. **Risk engine completion / verification:** implement and independently verify the remaining required risk components and zone-specific loss-factor selection. The supplied Annex B equations and API input gaps are documented in `IEC_62305-2_COMPONENT_FEASIBILITY.md`; no missing values may be defaulted merely to complete the output. D-019 closes only the Table C.2 populated-cell transcription.
2. Keep IEEE 80 strictly limited to the AC grounding-fault screen. Scope 1.1 source review excludes quantitative lightning-surge assessment; the API further discloses that its prospective-voltage model is simplified and not a full IEEE 80 grounding-grid design.
3. IEEE 142 Table 4-5 strip formulas: obtain a non-image source (licensed text or an authoritative digitization) to lift the D-004 `not calculable` disposition.
4. IEC 62561 generic source coverage: HTML files on main at source commit `2d0454e` have now been inspected for -2 coating criteria, -4 fastener test methods, -5 housing classes/load tests, and -7 compound qualification/resistivity measurement. This removes source-availability as the blocker for those generic criteria; product-specific fastener capacity, selected housing evidence/dimensions, and backfill properties/performance remain caller/product evidence, not verified by this software.
5. IEC 62305-4 Table A.4 steel-column layout (1 MHz vs 25 kHz) for subsequent+steel cases (research queue).
6. IEC 61643-12 10 m decoupling-rule provenance (research queue).
7. Provenance of `max_temp` limits (300/200/400/500 °C) remains open. The old 500 N holder default is removed; IEC 62561-4 generic 200 N lateral and 50 N axial tests are not the same as an installed fastener capacity rating, which remains caller-supplied.
8. S4 hardening: IFC upload is unbounded (`main.py`) — add size/complexity limits before any internet-facing deployment.
9. Performance: optional worker-thread offload for large UQ runs; not required at current latencies (see `BENCHMARKS.md`).
10. Expand e2e to project-wizard flows and report download round-trips (DOCX/PDF byte-level assertions in CI artifacts).
## 6. Required remediation to reach `VERIFIED FOR THE EXPLICITLY DEFINED SCOPE`

1. Complete independent standards and solver verification for all required calculation families, including remaining IEC 62305-2 risk components.
2. Keep IEEE 80 limited to its AC grounding-fault scope; no lightning-surge use is supported.
3. Re-run the complete verification set on the resulting revision and confirm remote CI.
4. Obtain source coverage for the IEEE 142 strip model if it is required; otherwise retain it as not calculable/out of scope.
5. Update registers and this report only when supporting evidence is available.

Until then: **DO NOT RELEASE FOR ENGINEERING RELIANCE.**

## Follow-up verification — IEC Table C.2 correction (2026-12-12)

**Active branch:** `arena/1dbf55f4-lightnin` (based on merge `c2cce86accdb8d11d675869581b38e3bec8374bf`).

After visually checking the supplied IEC 62305-2:2024 copy, the Table C.2 implementation, independent regression expectations, and V&V records were updated. The old OCR-derived disposition is superseded. Regression baselines were regenerated after a risk-result schema change; they remain characterization snapshots, not numerical oracles.

- Focused risk-factor/API checks: **363 passed**.
- Full Python suite: **1464 passed, 2 skipped, 1 xfailed**.
- Ruff lint and format checks: **passed** (109 files); mypy: **passed** (7 source files).
- `git diff --check`: **passed**.
- Frontend tests/build, GUI e2e, benchmarks, and remote CI were **not rerun** in this follow-up.
- Overall verdict remains **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE** because unrelated application-scope and incomplete-risk blockers remain.

## 7. Statement of limits

This report covers software verification of the AegisLPS codebase within the explicitly defined scope of the 17-section brief. It is not legal certification, not approval of any installation, not a standards-conformance certificate, and not a substitute for licensed standards text or a licensed engineer's review.

## 8. Current working-tree follow-up — standards source updates (2026-12-12)

**Branch:** `arena/1dbf55f4-lightnin` · **Source documents:** HTML files on `main`, source commit `2d0454e`; they were inspected as provenance and were not copied/reproduced here.

### Scope changes supported by source evidence

- **IEEE Std 80:** Scope 1.1 source evidence confirms AC grounding-fault/substation scope and explicitly excludes quantitative lightning-surge analysis. Touch/step outputs now identify as AC-only, have non-compliance-claiming screen statuses, and set `lightning_surge_assessment_supported=false`. Lightning-surge use is **OUT OF SCOPE**, not an unresolved intended feature. This does not validate any particular installation or convert IEEE results into an IEC claim.
- **IEC 62561:** Generic rod coating criteria and inspection-housing H/M/L type-test loads are sourced and represented as criteria, not product measurements/certification. IEC 62561-4 generic fastener test forces do not prove installed holder capacity; IEC 62561-7 provides a resistivity test method, not one universal resistivity/density per marketing category. Unsupported backfill defaults were removed; product values are caller-supplied and the corresponding outputs are `null` / `NOT CALCULABLE` when absent. Housing dimensions remain indicative.
- **Remaining release blockers:** IEC 62305-2 total risk assessment remains incomplete (`C-16` / `T-15`); checked Table C.2 mapping does not complete Annex B risk components. Product/site-specific data and other unverified calculations remain outside this follow-up. The verdict is unchanged: **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.

### Local verification on this working tree

- Focused standards/API regressions: **58 passed**; additional touch/API/UI preset suites: **90 passed**.
- Full Python suite, `pytest tests/ -q`: **1472 passed, 2 skipped, 1 xfailed**.
- `ruff check .`: passed; `ruff format --check .`: passed (109 files); mypy: passed (7 source files).
- Frontend Vitest: **5 passed**; TypeScript + Vite production build: passed.
- `npm ci`: completed; **0 vulnerabilities** reported at install time.
- `git diff --check`: passed.
- Characterization snapshots regenerated with the repository script after the API/output corrections. Only earth-pit, rod-sizing, and touch-step snapshots changed; they remain behavior snapshots, not numerical oracles. Independent assertions for the changed criteria and calculations are in the test suite.
- GUI e2e: **NOT PASSED / INCOMPLETE**. The script started the API and Vite successfully, but Chromium could not launch because the sandbox lacks `libnspr4.so`; no browser assertions were completed. This is an environment limitation, not a passing e2e result.
- `benchmarks/bench_core.py --iterations 200`: exit 0; the equation-only IEEE 80 touch oracle (213.3 V), separation margin, and finite-risk oracles matched. This is performance/regression evidence, not engineering qualification.
- Remote GitHub CI was **not checked**.

No commit or push is represented by this report. The changes and gate results above apply to the current working tree only.

## 9. Current follow-up — IEC feasibility and IEEE scope clarification (2026-12-12)

This follow-up records the source review and changes in the current working tree; it does not replace the historical gate records above.

- Reviewed IEC 62305-2:2024 Annex B clauses B.6–B.10, Tables B.7–B.13, Table 3, and Annex C against the supplied source text. `docs/vv/IEC_62305-2_COMPONENT_FEASIBILITY.md` records per-component equations, current input coverage, and why the remaining R_M/R_U/R_V/R_W/R_Z terms cannot be calculated without adding site-, zone-, line-, and equipment-specific inputs.
- Corrected the API's NOT CALCULABLE component explanations to name the Table 3 dependencies; no missing factor was defaulted. The partial sum stays explicitly indeterminate and is not compared as an acceptance verdict.
- Reviewed IEEE 80-2013 Scope 1.1 in the supplied HTML source at `origin/main` commit `2d0454e`. It excludes quantitative lightning-surge analysis. The API now additionally states that only the tolerable limits are from IEEE 80; its prospective voltage is a simplified hemispherical GPR/equivalent-radius estimate, not a full grid/mesh analysis or compliance verdict.
- Python tests: **1472 passed, 2 skipped, 1 xfailed** (`.venv/bin/python -m pytest tests/ -q`). Focused IEC risk/IEEE touch tests: **376 passed**.
- Repository-wide `ruff check .`, `ruff format --check .` (109 files), and `git diff --check`: **passed**.
- Characterization snapshots were regenerated only through `tests/characterization/generate_baseline.py` after response-text changes; they remain behavior snapshots, not numerical oracles.
- Targeted mypy invocation: **failed with 19 diagnostics** across `risk_frequencies.py`, `risk_factors.py`, and `comprehensive_risk.py` (including existing Ellipsis tuple annotations and nullable-factor typing); no claim of a passing type gate is made.
- GUI e2e, frontend gates, benchmarks, and remote CI were not run in this follow-up. Historical browser limitations remain; no browser assertions are claimed as passed.

The verdict remains **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**. IEC 62305-2 total risk is still partial; this source review established input insufficiency rather than completion. IEEE 80 is limited to the disclosed AC screen, with lightning-surge assessment OUT OF SCOPE.

## 10. Latest local gate rerun — typed-risk fixes (2026-12-12)

**Source revision:** base commit `280f9ecf9590c3ac04f9072551e8af8925569ab6` on `arena/1dbf55f4-lightnin`, with uncommitted working-tree changes to four source files. The SHA identifies the base only; it does not identify this dirty-tree patch. Results below are local, provisional evidence and must not be reported as checks of the base commit alone.

- Fixed mypy diagnostics without suppressions: tuple annotations and optional TWS narrowing in `risk_factors.py`, `math.pow` typing in `risk_frequencies.py`, optional fire-risk narrowing in `comprehensive_risk.py`, and NumPy `NDArray` annotations/import ordering in `mesh_rolling_sphere.py`.
- `.venv/bin/mypy --config-file mypy.toml`: **passed** (7 source files).
- `.venv/bin/pytest tests/ -q`: **1472 passed, 2 skipped, 1 xfailed**.
- `.venv/bin/ruff check .` and `.venv/bin/ruff format --check .`: **passed** (109 files); `git diff --check`: **passed**.
- `npm ci`: completed; **0 vulnerabilities** reported by the install command. `npm test`: **5 passed**. `npm run build --workspace=apps/web`: **passed**.
- `.venv/bin/python benchmarks/bench_core.py --iterations 200`: **passed**, including the limited touch-equation, separation-margin, and finite-risk benchmark oracles. This is not independent verification of all models.
- `node tests/e2e/gui_e2e.mjs`: **not passed**. First attempt failed to detect the Vite server; after clearing the local dev-server process, the retry started both API and Vite, then Chromium launch failed because `libnspr4.so` is absent. `E2E_FORCE_SPARTICUZ=1` reproduced the missing-library failure. No browser assertions completed.
- Documented dependency setup attempted: `npx playwright install --with-deps chromium`. It failed before installing system packages because `deb.debian.org` and `deb.debian.org/debian-security` were unreachable from this sandbox; `apt` then could not locate `libnspr4`, `libnss3`, and other Playwright dependencies. No test skip or script workaround was added.
- GitHub Actions were checked after the local run: PR #34 reports successful `python-tests`, `frontend-build`, `gui-e2e`, and `release-gate` checks on remote head `6419f84e010aeb2313a7b34b070f646b7846b4b0`. That remote SHA differs from the local base `280f9ecf9590c3ac04f9072551e8af8925569ab6` and does **not** include this dirty working-tree patch; it is not evidence for this patch.
- The full suite exercises existing API/report tests, but this work added no wizard-flow or DOCX/PDF byte-assertion artifact tests and provides no new end-to-end risk/report propagation evidence. IEC 62305-2 component completeness remains blocked; the numeric partial sum and null/indeterminate semantics remain as documented in the feasibility report.

These reruns only resolve the local mypy finding. They do not close D-002/C-16/C-17/T-15, do not constitute an independent audit of other engineering models, and do not change the release decision: **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.

## 11. Priority 0 — browser gate verified via CI on exact pushed revision

The documented local dependency setup could not install Chromium's system libraries because the sandbox cannot reach Debian package hosts. Per the CI fallback, the typed-risk patch was committed and pushed to the existing working branch (not `main`), then the full CI workflow including `gui-e2e` was dispatched on the exact commit below.

- Local setup attempt: `npx playwright install --with-deps chromium` — failed because `deb.debian.org` and `deb.debian.org/debian-security` were unreachable; `libnspr4`, `libnss3`, and other packages were unavailable from `apt`.
- CI dispatch: `gh workflow run .github/workflows/ci.yml --ref arena/1dbf55f4-lightnin`.
- Initial tested code head: `6095feaf47f4df5f1dfaa4c002f59e602553a1ba`. After recording the result, the report-only commit was also tested so the latest branch head has exact-revision evidence: `ccd0e3d033743fd24e54929ac7c88beab27d0fea`.
- Latest run: [AegisLPS Continuous Integration #50795104993](https://github.com/hajianamir/Lightnin/actions/runs/50795104993) — **success** on exact head `ccd0e3d033743fd24e54929ac7c88beab27d0fea`. `python-tests`, `frontend-build`, `gui-e2e`, and `release-gate` all completed successfully. The `gui-e2e` job installed Playwright Chromium and the `Run GUI end-to-end verification` step succeeded. The preceding code-head run [#50794639725](https://github.com/hajianamir/Lightnin/actions/runs/50794639725) also passed.
- E2E command in CI: `node tests/e2e/gui_e2e.mjs`. It contains **22 checks**; the script returns success only if every check ran and no failures accumulated, so CI step success establishes **22/22 passed**. Checks cover API and Vite availability; page title/header; separation badge; no solver-error banner; nodal/earthing status; report disclosure and no fabricated values; UQ percentile wording and error state; live API preset response; forbidden-string sweep; and no uncaught page errors.
- The raw GitHub job log download was not available to this sandbox (`gh run view ... --log` ended with an EOF while accessing GitHub's log-storage endpoint). Therefore this report records the exact run/job result and the script's assertion set, but does not reproduce the per-assertion stdout lines or attach raw stdout/stderr artifacts.

This closes the Priority 0 browser gate **for commit `6095feaf47f4df5f1dfaa4c002f59e602553a1ba` only**. It does not verify any subsequent source changes. Priority 1 component completeness, Priority 2 wizard/report-artifact/IFC coverage, and Priority 3 independent model/provenance work remain open; the release verdict remains **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.

## 12. IFC request resource bounds — current patch verification

- D-022 records the previously unbounded IFC payload path. `main.py` now caps application-side reads at 10 MiB and returns HTTP 413 when exceeded. `IFCImporter` stops at 100,000 `IFCCARTESIANPOINT` entities and the endpoint maps that complexity violation to HTTP 413. The constants are operational resource limits, not engineering inputs.
- Added `tests/test_ifc_upload_limits.py`: byte-limit rejection, entity-complexity rejection while the payload remains under the byte cap, and valid API round-trip. Focused importer/API suite: **35 passed**. Full Python suite: **1475 passed, 2 skipped, 1 xfailed**; configured mypy passed (7 files); repository Ruff passed (110 files); 200-iteration benchmark oracles passed.
- Limitation: multipart parsing precedes endpoint execution; this bounds endpoint-side reads and geometry parsing, not raw request-body/spool usage. Internet-facing deployment still requires an upstream request-body limit.
- Exact-head CI outcome is recorded in §13 below. D-002/C-16/C-17/T-15 remain blocked.

## 13. Full CI after IFC bounds — exact patch head

- Commit/head: `a6290b26aea16707e6c256e931d4fa34398dc834` on `arena/1dbf55f4-lightnin`.
- Dispatch command: `gh workflow run .github/workflows/ci.yml --ref arena/1dbf55f4-lightnin`.
- Result: [full workflow run #50795836308](https://github.com/hajianamir/Lightnin/actions/runs/50795836308) **success** on that exact head. All four jobs (`python-tests`, `frontend-build`, `gui-e2e`, `release-gate`) succeeded. `gui-e2e` installed Playwright Chromium and its verification step succeeded.
- E2E assertion status: **22/22 passed**, derived from successful exit of `node tests/e2e/gui_e2e.mjs`; the runner sets a nonzero exit code if any `check()` fails. Checks (all PASS): API healthy; Vite serves app; page title; header brand; scoped separation badge; no solver error banner; nodal CONVERGED; earthing computed status; report HMAC disclosure; no fabricated checksum; no hardcoded separation margin; no earthing placeholder; `ki` by class/clause; scoped earthing value; UQ tab present; P95 percentile label; no UQ error banner; no “95% Confidence”; calculations endpoint runner; live API preset JSON; forbidden-string sweep; no uncaught page errors. The raw log retrieval limitation described in §11 still applies; GitHub's run/job status is available, while per-assertion stdout lines were not retrievable from this sandbox.
- This exact-head CI closes the browser gate and verifies D-022 on `a6290b26aea16707e6c256e931d4fa34398dc834`. It does not complete IEC Annex B or broader independent verification. Subsequent wizard/report test changes are recorded in §14 and require their own exact-head CI run. Release verdict remains **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.

## 14. Wizard flow and report-byte coverage — verified on exact head

- Extended `tests/e2e/gui_e2e.mjs` to exercise the five-step wizard, configure project/class/building/site values, initialize, confirm the shared workspace inputs, export a `.lps` project and assert its JSON values, run real API-backed solvers, and verify results/no error banners. Added byte signatures/EOF assertions for DOCX/PDF downloads through the actual browser UI and saves all three downloaded files as CI artifacts.
- Added API report-download byte checks: DOCX ZIP/OOXML package entries and CRC; PDF header/EOF framing. The Python workflow writes valid API report bytes as artifacts. GitHub workflow uploads API and browser report/project artifacts.
- Local Python suite: **1477 passed, 2 skipped, 1 xfailed**; frontend tests/build passed; Ruff (111 files), configured mypy (7 files), and `node --check tests/e2e/gui_e2e.mjs` passed. The API report test writes DOCX/PDF to `AEGISLPS_REPORT_TEST_ARTIFACT_DIR`; local sample files were emitted under `/tmp/aegislps-report-artifacts`.
- Two earlier exact-head attempts failed at the air-termination wizard assertion (`f4c11fd` and `2a80d5e`). The latter exposed an overly strict string comparison for a numeric field. The test now compares numeric value and includes actual field values in failure details.
- Final exact-head verification: commit `ed7ee147bc0141bc83672e47fc682fc0bb86bcd0`, run [#50798591817](https://github.com/hajianamir/Lightnin/actions/runs/50798591817) — **success**. All four jobs (`python-tests`, `frontend-build`, `gui-e2e`, `release-gate`) succeeded on this exact SHA. The browser job installed Chromium and `Run GUI end-to-end verification` passed. This includes wizard flow, real API-backed solver/result checks, `.lps` export, DOCX/PDF browser byte assertions, and no-error-banner assertions. The script executes 37 checks and exits nonzero on any failure, so the successful CI step verifies all 37.
- API report DOCX/PDF bytes and browser DOCX/PDF/project download artifacts were uploaded successfully by this exact run. The raw log and artifact payload downloads are not accessible from this sandbox because GitHub's Actions storage endpoints return EOF; artifact upload step success and run metadata are confirmed.
- Diagnostic changes tee the complete e2e stdout/stderr to the browser artifact, emit GitHub check annotations for failed assertions/fatal errors, and write an assertion table to the GitHub step summary.
- This closes the Priority 2 wizard/browser/report-byte gate for `ed7ee147bc0141bc83672e47fc682fc0bb86bcd0` only. The release warning remains unchanged because IEC Annex B completeness, Priority 1–2 engineering blockers, and Priority 3 independent verification/provenance remain unresolved.

## 15. Priority 1 started — prevent partial values from masquerading as total R1

**Verification scope:** uncommitted working-tree changes based on `c2cce86accdb8d11d675869581b38e3bec8374bf`; this base SHA does not identify the complete dirty-tree patch. Do not treat these local results as remote CI evidence or as verification of a clean commit.

- Both `/api/v1/calculations/risk` and `/api/v1/calculations/comprehensive-risk-2024` return JSON `null` for total R1 while required Table 3 components are missing. They keep the R_T comparison indeterminate; unknown components are not treated as zero.
- Added the Table 3 `R_AD` component (Annex B Eq. B.3) and a limited source-1 `R_C1` component to both engines. R_AD's P_AD factor uses `P_TWS × P_am × P_LPS` with exposed-person position factor P_O=1; Table C.1 maps `L_AD=L_D`; `P_P` is derived from explicit exposed-person hours. R_C1 derives P_e from explicit equipment exposure hours per Annex B Eq. B.15, uses structure occupancy for P_P, and now requires an explicit bounded `internal_system_c_ld` scalar for P_C = P_SPD × C_LD per Table B.9; the API does not yet verify that scalar against submitted line topology. Both exposure fields are optional but validated in [0, 8760]; omitted exposure leaves the corresponding component null with a missing-input reason. API and formula tests check both risk-engine outputs. For R_C1, exact Table 3 risk-zone applicability still needs standards validation.
- The legacy risk endpoint explicitly identifies omitted R_M/R_U/R_V/R_W/R_Z terms. The comprehensive endpoint retains component-specific blockers and adds the R_AD exposed-person-hours blocker when applicable.
- Added an API regression with caller-supplied high N_G where a calculable R_B component alone exceeds R_T; total R1 and acceptance remain null, preventing a partial-component threshold comparison.
- Local gates on this dirty working tree: `pytest tests/` **1480 passed, 2 skipped, 1 xfailed**; repository Ruff check/format passed (111 files); configured mypy passed (7 files); `git diff --check` passed. Characterization snapshots were regenerated through the repository generator. These results are local-only and have not been run on a committed SHA or in CI.
- This is an initial vertical slice, not Annex B completion. Other risk-zone losses/exposure, incoming-line topology/N_DJ, shielding/bonding/isolation, per-source/system SPD applicability, remaining Table 3 components, and independent oracles remain open. D-002/C-16/C-17 remain BLOCKED and the release verdict is unchanged: **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.


## 16. Annex B probability and Table 3 formula layer — incomplete

- Added shared pure helpers for Annex B probability products B.1–B.15 (including existing B.2–B.4 functions) and Tables B.9, B.11, B.12, and B.13: SPD failure combination, P_C/P_M/P_U/P_V/P_W/P_Z, P_TWS/P_P/P_e, K_S1/K_S2/K_S3, P_LD and P_EB. Table lookups reject unsupported U_w or shield-resistance ranges rather than interpolate or assume a row. Full source/system SPD applicability across Tables B.7/B.8 remains incomplete.
- Centralized Table 3 L1 component products for R_AT/R_AD/R_B1/R_C1/R_M1/R_U/R_V1/R_W1/R_Z1. Missing rate, probability, exposure, or loss inputs return `None`; independent formula oracles cover each product and null propagation. Both existing API engines now use the shared Table 3 calculator for their currently available direct-structure terms.
- Corrected the feasibility record's Table 3 formulas to distinguish P_P from P_e and R_V1 from R_V2. The fast and comprehensive APIs remain incomplete: no risk-zone aggregation; R_M/R_U/R_V/R_W/R_Z are not fully wired to Annex B; incoming-line adjacent structure rate/topology and SPD applicability remain unresolved; the C_LD API value has no provenance linkage; equipment withstand and shielding/wiring cascade still need explicit validated inputs. The line/source-specific P_SPD tables and complete B1..B15 API/report round-trip are not yet verified.
- Local evidence on the working tree: full Python suite **1483 passed, 2 skipped, 1 xfailed**; frontend tests (**5 passed**) and production build passed; Ruff check/format, configured mypy, and `git diff --check` passed. GUI e2e was attempted locally: API and Vite startup checks passed, but Chromium could not launch because `libnspr4.so` is absent in this sandbox. Exact-head CI then verified commit `09683dc4269753d80dd91a4335fd9fedc22c5079`: [workflow run #50997842293](https://github.com/hajianamir/Lightnin/actions/runs/50997842293) succeeded across Python, frontend, GUI e2e, and release-gate jobs.
- This is more Annex B infrastructure, not Annex B completion. D-002/C-16/C-17/T-15 remain BLOCKED and release decision remains **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.

## 17. Audit remediation and complete IEC 62305-2 risk calculation (2026-12-23)

**Base:** `b286c345d9f2844bc37b874e9ce6202f6dc4ab76`, branch `arena/df1925c2-lightnin`. The results below are local; remote CI has not run on this change set.

- **Audit findings 1–8 fixed:** D-023 to D-028, D-034 and D-035, each with a regression whose expected value comes from the standard or a hand calculation. Putting the original engine and API defects back made these tests fail.
- **C-16/C-17/T-15/D-002:** `zoned_risk.py` and `/api/v1/calculations/zoned-risk-2024` calculate all Table 3 components for L1 and L2, the Table 4 frequencies and the per-zone comparisons with R_T and F_T. Every published risk and frequency value of the Annex F house, office and hospital studies is reproduced to its printed precision plus 0.5 % for the rounded inputs Annex F uses.
- **Defects found by that comparison and fixed:** D-029 to D-033. D-029, D-031 and D-033 had understated risk in the existing endpoints. D-033 reverses part of the D-019 record; the owner should confirm printed p. 73.
- **Existing expectations changed:** three assertions and one parametrized oracle encoded the wrong readings. The original values are kept in the defect register and next to the assertions.
- **Local gates:** Ruff check and format, configured mypy; pytest 1571 passed, 2 skipped (packages need Python ≥ 3.12), 1 xfailed; Vitest 10 passed; web build; `bench_core.py --iterations 200` exit 0; GUI e2e 40 of 40 in a real Chromium.

**Still open**

- Risk: Annex E surroundings, TWS credit and DOCX/PDF reporting are not part of the zoned engine. Declared inputs are not verified.
- C-25/D-004 flat-strip resistance stays NOT CALCULABLE; IEEE 80 lightning-surge use stays OUT OF SCOPE.
- D-017 and similar product/sizing aspects need product data. No independent party has reviewed this change set.

The release decision is unchanged: **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.

## 18. D-036 stale GUI results fixed; D-033 low-row reading owner-confirmed (2026-12-23)

**Base:** `06478ce` on `arena/df1925c2-lightnin`. Local results only; remote CI has not run on this change set.

- **D-036 fixed.** `runAllCalculations` takes an explicit `SolverInputs` object; the project wizard passes its collected values directly instead of reading the previous render's state, so the automatic post-wizard run belongs to the project the user just created. Every completed run records its inputs; while the on-screen inputs differ, a `role="status"` banner and a `— STALE (inputs changed)` marker on the separation badge and tab tell the user to recompute. A run-sequence guard drops responses from superseded runs, and a run that throws does not claim its inputs as the results' input set.
- **Tests:** `apps/web/src/utils/solverInputs.test.ts` covers the input key. Browser checks in `tests/e2e/gui_e2e.mjs` assert (1) the wizard's automatic run shows required + margin = 1.5 m — the wizard clearance, not the previous 1.1 m default; (2) editing a class raises the stale banner while the verdict stays visible and marked STALE; (3) a recompute clears the banner.
- **D-033 owner confirmation:** the owner confirmed the corrected Table C.2 low-row reading (`L_T` = 10⁻², `L_D` = 10⁻¹) against printed p. 73 on 2026-12-23; recorded in `TABLE_C2_SOURCE_VERIFICATION.md` and D-033.
- **Local gates:** ruff check and format (114 files); configured mypy (7 files); pytest **1571 passed, 2 skipped, 1 xfailed**; Vitest **13 passed** (3 files); `tsc && vite build` succeeded; `bench_core.py --iterations 200` exit 0; GUI e2e **44 of 44 passed** in a real Chromium (`@sparticuz/chromium` fallback). Reverting only `App.tsx` to the pre-fix state made exactly the three D-036 browser checks fail (clearance sum 1.1 instead of 1.5; no stale banner; no STALE marker), then they passed again after restoring the fix.

The release decision is unchanged: **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.

## 19. Remaining open works remediated except the owner-excluded scope (2026-12-23)

**Base:** `508a607` (main; merge of PR #36 carrying §17/§18). Owner instruction for this pass: remediate every still-open item *except* (a) Annex E surroundings, TWS credit and DOCX/PDF reporting in the zoned engine, and (b) flat-strip earthing (NOT CALCULABLE), IEEE 80 lightning-surge use (OUT OF SCOPE), and product-specific ratings (manufacturer data). Those exclusions are unchanged, and they still preclude any VERIFIED verdict.

**Remote CI evidence (supersedes §18's "remote CI has not run"):** run `51652263660` on the §17/§18 PR branch and run `51652716463` on main (`508a607`) both completed **success** — jobs `gui-e2e`, `python-tests`, `frontend-build`, `release-gate` all success (checked via the GitHub API on 2026-12-23). CI for *this* §19 change set has not run yet.

### Code fixes

- **D-037 — SPD decoupling screen no longer over-claims pair coordination** (`spd_coordination.py`). Web research (RESEARCH_BIBLIOGRAPHY W4) shows IEC 61643-12's normative rule is energy coordination of the specific device pair, with ~10 m cable (~1 µH/m) as informative Annex F screening guidance. The engine now: accepts two strict-boolean caller attestations (`decoupling_inductor_installed`, `manufacturer_energy_coordination_documented`) as satisfying the screen; reports a met 10 m distance as a passed *screen* without claiming pair verification; states plainly for non-spark-gap Type 1 SPDs that coordination is not verified by this screen; and lists the alternatives in the < 10 m warning. Primary IEC 61643-12 text remains unbundled, so this stays a disclosed screen, not a clause-verified claim.
- **D-012 follow-up — invented BOM SPD quantities removed** (`bom_engine.py`). The takeoff emitted fixed counts (1× Type 1 "25 kA" + 2× Type 2 "40 kA") that cannot be derived from its inputs. SPD line items are now excluded entirely and the exclusion is disclosed in `assumptions_notes` ("do not procure from this BOM"); item count for a given project drops accordingly (9 → 7 in the pinned fixtures). Characterization baselines regenerated with the generator script (`bom_lifecycle.json`, `spd_coordination.json` only).

### §5 backlog items 5–10 — disposition

5. **IEC 62305-4 Table A.4 steel-column rows:** already implemented in `lemp_engine.py`; verified 2026-12-23 against the bundled IEC 62305-4:2024 HTML (Cu/Al and steel formulas for both frequency rows, Notes a–c) and corroborated by W5. Tests `test_05` (first-positive steel reduces SF) and `test_06` (subsequent-stroke steel SF = 12.56 dB at w = 2 m) pin both rows. **Closed — backlog was stale.**
6. **IEC 61643-12 10 m decoupling provenance:** researched (W4); implemented as the D-037 screen above. **Closed as a disclosed screen.**
7. **`max_temp` provenance:** IEC 62305-1:2024 Table D.2 extracted from the bundled HTML — it contains only ρ₀/α/γ/C_w, no maximum-temperature column (Table D.3 gives rises). No hardcoded 300/200/400/500 °C defaults remain anywhere in the engines (grep-verified); absolute limits are caller-supplied project criteria (D-008/D-025). **Closed.**
8. **IFC upload hardening:** already enforced — `MAX_IFC_UPLOAD_BYTES` (10 MiB, read-capped) plus importer complexity limits, covered by `tests/test_ifc_upload_limits.py`. **Closed — backlog was stale.**
9. **UQ worker-thread offload:** explicitly optional in §5; measured latencies are sub-millisecond at benchmark scale and the 1 500-sample GUI run completes inside the e2e budget (`BENCHMARKS.md`). **Deferred by design; not a correctness gap.**
10. **e2e expansion:** project-wizard flows and DOCX/PDF byte-signature assertions are already in `tests/e2e/gui_e2e.mjs` (44 checks, §18). **Closed.**

### Verified-in-place items (no further code change is possible or needed)

- **Declared inputs not verified:** the zoned result already carries `scope_note` ("Results follow from declared inputs that this software does not verify…") plus per-note disclosures, and the GUI preset renders the full JSON. Software cannot verify site-declared inputs; the disclosure is the remediation and it is present on every response.
- **Legacy risk endpoints (C-16/C-17):** partial by design and scoped OUT OF SCOPE for totals in the registers; the zoned endpoint supersedes them for complete Table 3/4 results. Unchanged.
- **Independent review:** W4–W6 web corroboration was added to the bibliography. That is research evidence, **not** an independent-party review, and none has taken place. This item remains open in the only honest sense: it cannot be closed from inside the project.

### Local gates for this change set

ruff check and format (114 files); configured mypy (7 source files); pytest **1580 passed, 2 skipped, 1 xfailed**; Vitest **13 passed** (3 files); `tsc && vite build` succeeded; `bench_core.py --iterations 200` exit 0; GUI e2e **44 of 44 passed**. Mutation check: reverting `spd_coordination.py` and `bom_engine.py` (each alone) makes the new D-037/BOM tests fail; restoring them passes.

The release decision is unchanged: **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.

## 20. Independent audit of 2026-12-26 reviewed; confirmed findings remediated; previously excluded scope implemented (2026-12-26)

**Base:** `c8c2cf3`. Owner instruction for this pass: review the external audit report (10 findings, target `b286c34`) against the latest tree, remediate every finding that verification confirms, leave refuted findings untouched, exclude no scope, and remediate previously untouched items where verification shows they need it. Every finding was re-derived from the bundled primary sources (`docs/IEC_62305-*.html`, `docs/IEEE_80-2013.html`) before any code changed (DEFECT_REGISTER D-038…D-043).

### Finding dispositions

- **F-01 (touch/step alias) — CONFIRMED, FIXED (D-038).** `touch_step.py` now computes touch and step from their own declared endpoints (`touch_stand_distance_m` default 1.0 m; `step_stride_start_m` default 0.0) and can derive GPR = I·R_earth from `fault_current_a` × `earth_resistance_ohm`. With both defaults the scenarios span the same V(0)−V(1) interval on the hemisphere; the trace discloses that coincidence explicitly instead of presenting one aliased number twice. A full IEEE 80 grid mesh/step design (Eqs. 85–99) was **not** added: the repository's inputs carry no grid geometry (D, h, d, L_C, L_R, n), and inventing defaults for them would be fabrication. The hemispherical screen with declared conventions and the existing AC-only scope label remain.
- **F-02 (Table C.2) — REFUTED, no change.** The bundled Table C.2 contains exactly two `rowspan="4"` cells (`L_T`, `L_D`) spanning all four category rows; folding the rowspans reproduces all 24 engine upper bounds. The audit read one column late. The D-019/D-033 source-verification record stands.
- **F-03 (A.4 NOTE 3) — NOT SUSTAINED, no engine change.** The bundled HTML's plain text and MathML annotation disagree on the radical's scope. The audit's literal `0.6·√(ρ·L)` reading drops A_L by ×10 exactly at ρ=400 (12√L vs the Table A.2 basis 40·0.3·L = 12L) and contradicts NOTE 3's own statement that higher ρ gives greater A_L; the implemented `0.6·√ρ·L` is continuous at ρ=400 and monotone. C_I is applied once (inside the 0.6·√ρ·L base; N_M/N_I paths carry their own factors separately). The ambiguity is recorded here rather than "fixed" toward the discontinuous reading.
- **F-04 (steel Table D.3) — REFUTED by recomputation; tests pinned (D-043).** Eq. (D.7) with Table D.2 steel constants (ρ₀=120 nΩ·m, α=6.5e-3, γ=7700, C_w=469) yields 211.2 K (25 mm², Class III), 911.7 K (25 mm², Class II) and 1114.2 K (16 mm², Class III) — the printed Table D.3 rows, and exactly what the engine returns. The audit's "56 K" is copper's value at 25 mm². The valid residual point (only the copper row was test-pinned) is closed by steel oracle tests.
- **F-05 (mesh coverage %) — CONFIRMED as a biased measure, FIXED (D-040).** `coverage_percentage` remains the face-count figure (labelled, `coverage_certified=False`); new `sampled_area_coverage_fraction`/`sampled_area_exposed_fraction` report the area-weighted sampled measure (audit geometry: ≈16% true area vs 2.8% face-count; the engine's sampled area fraction lands in that neighbourhood and far above the face count). The DOCX renderer already labels coverage SCREENING ONLY/NOT VERIFIED and the GUI does not display the percentage.
- **F-06 (UQ inversion) — REFUTED, no change.** UQ samples are required separations `s`; `samples_s > d_target` is exactly D_actual < s_required, matching `separation.py`'s pass test. 100% at d_target=0 is trivially correct.
- **F-07 (nodal 0 V earth) — CONFIRMED, FIXED (D-039).** Per-node `grounding_impedance_ohm` gives earth nodes a physical boundary (two-node oracle: V_inj = I·(Z_branch + Z_earth)); the legacy Dirichlet pin remains available but is reported per node with an explicit "not a physical GPR" warning.
- **F-08 (Cs cap) — MOSTLY DISCLOSED, residual FIXED (D-042).** New `cs_eq27_applicable` field + trace line distinguish a computed Eq. (27) value from the conservative 1.0 cap used where IEEE 80 Cl. 7.4 declares Eq. (27) inapplicable (ρ_s < ρ).
- **F-09 (Annex H) — CONFIRMED in part, FIXED (D-041).** H.4 prints `l_eq = l_p + l_o` while its symbol list still defines `l_o′`; U_i3 now uses H.4's printed length (`l_eq_s3_m`), U_i1 keeps H.2's `l_p + l′`, and the inconsistency is disclosed in result notes. The audit's "h ≈ 30 kV/m" note was not found in the bundled text (three kV/m occurrences, none of them that claim); `spd_coordination` already fails safe (ACTION_REQUIRED) when U_i ≥ U_w.
- **F-10 (docs accuracy) — FIXED (D-042/D-043).** README no longer claims profile enforcement (registry-by-construction is stated honestly); `rolling_sphere` reference digit corrected to 4.0918; `_clamp_cs` floor claim corrected; Table A.4 steel SF pinned closed-form (mutation-verified: 18e-6→1.8e-6 is caught by the induction test, though not by the heidler file).

### Previously excluded scope — now implemented

- **IEC 62305-2 Annex E surroundings** in the zoned engine: `SurroundingsInput` (Table E.2 environment → P_PE; Table E.3/E.4 scenarios or detailed-investigation overrides; footnote a/b justification flags) evaluates Table E.1 components from the governing zone's probability products (disclosed structure-level envelope) with Table E.3 footnote-g TWS reduction inside the fence. Supplied declaration ⇒ complete assessment with R_1E/R_2E folded into the protection verdict; declared endangerment without declaration ⇒ unchanged honest INCOMPLETE.
- **TWS credit** in the zoned engine: per-zone Annex B.1 data wired into P_AT/P_AD with B.2 NOTE 2 LPS gating (previously P_TWS = 1 unconditionally despite `risk_factors.p_tws` existing).
- **Zoned DOCX/PDF reporting**: optional `Project.zoned_risk_input` is validated by the API (invalid ⇒ 422) and rendered as an appendix in both formats, including Annex E results when present. No GUI zoned panel exists yet, so GUI downloads omit the appendix — stated here rather than hidden.

### Local gates for this change set

ruff check and format (114 files) clean; configured mypy clean; pytest **1598 passed, 2 skipped, 1 xfailed** (characterization baselines for mesh/nodal/touch_step regenerated with the sanctioned generator — additive fields and trace wording only, numerics unchanged); Vitest, web build, benchmark and GUI e2e results recorded in the commit/PR description. Mutation spot-checks: Table A.4 steel constant (caught), nodal grounding impedance (the F-07 oracle fails on the legacy boundary).

The release decision is unchanged: **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.
