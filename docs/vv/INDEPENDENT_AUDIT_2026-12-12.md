# Independent Audit Follow-up — AegisLPS / Lightnin

**Audited revision:** `a43b2890595b470b9b399112ebde0a230b34dd83`  
**Working branch:** `arena/515810d5-lightnin`  
**Audit date:** 2026-12-12 (UTC)  
**Purpose:** Verify the material findings in the supplied independent audit, correct confirmed defects, and record the local verification performed after remediation.

> **FINAL VERDICT: NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**
>
> These changes correct two confirmed calculation defects. They do not constitute standards certification, installation approval, or proof of engineering safety. The blocked items below remain release-blocking.

## 1. Scope and provenance

The checkout was initially clean at the audited merge `a43b289`. The supplied audit report was treated as a set of claims to check, not as a test oracle. The follow-up inspected the active implementation, associated tests, and the bundled standards extracts, then derived independent numerical checks before changing implementation expectations.

No licensed IEEE Std 80-2013 or IEC 62305-2:2024 original was available for this follow-up. The local IEEE 80 extract is visibly OCR-corrupted around the tolerable-touch equation. Therefore the derivation below distinguishes (a) corrected equation arithmetic from (b) standards-scope and primary-source verification, which remains blocked. The bundled IEC extract was used only as a local secondary clause oracle; it is not represented here as licensed primary evidence.

## 2. Confirmed findings and remediation

### A-001 / D-001 — IEEE 80 touch coefficient

**Confirmed in the audited source:** `touch_step.py` used `(1000 + 5.1*C_s*rho_s)*k_t`; the regression tests and the previous D-001 entry also declared 5.1 correct. This was a false resolution based on the garbled OCR extract. The extract contains a distinct 5.1 Thevenin touch-circuit term; that value is not interchangeable with the tolerable-touch surface term.

**Independent derivation:** the two foot resistances in the touch circuit are each `3*C_s*rho_s`; their parallel equivalent is `1.5*C_s*rho_s`. Thus the touch limit equation uses 1.5, while the step limit retains 6.0. This circuit derivation and the expected values are retained in the test comments; no expected value was chosen from engine output.

**Independent worked check:** for `rho=100 Ω·m`, `rho_s=3000 Ω·m`, `h_s=0.1 m`, `t_s=0.5 s`, and a 50 kg body, the surface factor evaluates to `C_s=0.7`; the corrected touch threshold is `680.80 V`. For the audited hemispherical screening inputs `GPR=5000 V` and `r_e=2 m`, prospective touch is `1666.67 V`, so the touch condition is not controlled. The audited 5.1 implementation returned `1921.0 V` for the threshold and incorrectly set the control boolean true.

**Remediation:** restored 1.5 in the calculation and trace, corrected independent analytical oracles, and added a regression that checks the hazardous decision as well as the voltage. The previous false D-001 resolution is explicitly retained as historical evidence in `DEFECT_REGISTER.md`.

**Scope blocker:** this fixes the IEEE 80 grounding-fault equation coefficient only. The code still labels `peak_impulse_current_ka` as unused and applies a shock-duration IEEE 80 model in a lightning-protection product. Its use as a lightning-impulse safety limit is **BLOCKED / NOT VERIFIED**; the software must not represent the result as proof of lightning-impulse touch/step safety.

### A-002 / D-021 — N_G to N_SG conversion in simple risk path

**Confirmed in the audited source:** `RiskManagementEngine` multiplied `N_G` directly by the collection area, whereas the bundled IEC 62305-2:2024 extract identifies `N_SG` in Eq. (A.5) and describes deriving it from `N_G` using factor `k` (Annex A.1; `k=2` may be assumed if no provider value is available). `ComprehensiveRisk2024Engine` already accepted this factor, exposing a default-path inconsistency.

**Independent arithmetic:** for `L=30 m`, `W=20 m`, `H=15 m`, `A_D = 11,461.725 m²`. With `N_G=2.5 km⁻²·yr⁻¹`, `C_D=1`, and default `k=2`, `N_SG=5` and `N_D=5*11,461.725*10⁻⁶=0.0573086256 yr⁻¹`. The old source expression without the conversion evaluates to `0.0286543128 yr⁻¹`.

**Remediation:** `RiskAssessmentInput` now has a validated `ng_to_nsg_factor` defaulting to 2.0, with explicit override support; the simple path computes `N_SG=k*N_G` before Eq. (A.5). Independent unit/API checks cover the default, an explicit factor of 1.0, invalid factors, and default cross-engine consistency. The simple engine continues to report its partial R1 assessment as indeterminate; this change does not make its other risk factors complete or verified.

### A-003 / D-001 audit-trail correction

The prior defect register had treated OCR text as proof and claimed the erroneous 5.1 change was resolved. That statement is corrected in place with the history preserved. The calculation register, compliance matrix, numerical report, research bibliography, source-review ledger, and release report now distinguish equation-level verification from the unresolved lightning-impulse applicability question.

## 3. Local verification after remediation

Environment: Python 3.11.2 was available, while project package metadata requests Python >=3.12. For local testing, dependencies were installed in a disposable ignored `.venv`; editable installs used `--ignore-requires-python`. This is a local compatibility accommodation, not a claim that the CI Python 3.12 environment was reproduced.

| Gate | Result |
|---|---|
| Focused touch/risk regression suites | **434 passed** |
| Full Python suite, `pytest tests/ -q` | **1466 passed, 2 skipped, 1 xfailed** |
| Characterization baselines | 20 baseline files regenerated with the repository generator; full suite passes. Snapshots remain regression evidence only. |
| `ruff check .` | Pass |
| `ruff format --check .` | Pass (109 files) |
| `mypy --config-file mypy.toml` | Pass |
| Frontend Vitest | **5 passed** |
| TypeScript check and Vite production build | Pass |
| `npm audit --audit-level=moderate` | 0 vulnerabilities at audit time |
| `benchmarks/bench_core.py --iterations 200` | Exit 0; corrected touch-equation-only oracle `213.3 V` matched; separation and finite-risk oracles matched |
| Playwright GUI end-to-end | **NOT RUN in this follow-up** |
| GitHub Actions / remote CI result | **NOT CHECKED in this follow-up** |

The repository remains on the active session branch. No commit or push is represented by this report. The current working tree contains the remediation and documentation changes.

## 4. Residual blockers and limits

1. **D-019 / C-18 / T-16:** Resolved in the follow-up on 2026-12-12 using the user-provided IEC 62305-2:2024 copy; see `TABLE_C2_SOURCE_VERIFICATION.md`. This verifies table-cell mapping only, not overall risk-model completeness.
2. **D-001 / C-06 / C-07 / T-20 / T-21:** the IEEE 80 coefficient correction is verified by equivalent-circuit derivation and arithmetic, but IEEE 80 grounding-fault equations are not established as lightning-impulse safety criteria for this product. Licensed primary-text review and a justified application scope are required. Do not use the output as a lightning-impulse safety determination.
3. Other areas called out in the supplied audit—API/report mappings, LEMP, PEEC, nodal transients, SPD coordination, earthing models, optimization, uncertainty quantification, GUI behavior, and remaining standards tables—were not independently re-audited here. Earlier suite results are not substitutes for independent solver or standards oracles.
4. The GitHub Actions e2e job was not rerun or inspected in this follow-up. Local Python and frontend checks do not establish current CI status.

## 5. Release conclusion

The two reported numerical defects were confirmed and fixed in the current working tree. This does **not** overturn the release verdict. D-019 Table C.2 mapping has since been checked against the supplied copy, but IEEE 80 touch/step applicability to lightning-impulse use remains unverified and the risk engines remain partial. Therefore the only supported conclusion is:

**NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**
