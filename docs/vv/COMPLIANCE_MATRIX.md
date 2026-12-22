# Compliance Matrix (Deliverable 13)

**Status:** NOT VERIFIED for engineering reliance. IEEE 80 is explicitly scoped to an AC grounding-fault screen; its lightning-surge use is excluded. Partial IEC risk scope and other unverified engineering models remain. See `RELEASE_REPORT.md` and `INDEPENDENT_AUDIT_2026-12-12.md`.
**Recorded:** 2026-12-12

Frameworks are listed **strictly separately**. No row combines IEC, IEEE, NFPA or EN into one "compliant" verdict. States: `VERIFIED`, `FAILED`, `BLOCKED`, `NOT APPLICABLE`, `OUT OF SCOPE`.

## A. IEC 62305:2024 (Parts 1–4) — bundled oracles

| Clause / table | Requirement area | Software state | Notes |
|---|---|---|---|
| 62305-1 Table 3 | Class peak currents | VERIFIED | Used by risk + GUI injections |
| 62305-1 Table C.1 | W/R energy classes | VERIFIED | Values asserted where consumed |
| 62305-1 Table D.2 | Material constants | VERIFIED | Exact Al/steel/Cu/SS constants |
| 62305-1 Table D.7 / 62305-3 §D.7.2.2 | Inspection periods | VERIFIED | 1 yr visual / 3 yr complete |
| 62305-2 Table C.1 / Annex B | Risk parameter tables and fire-risk factors | VERIFIED (limited to implemented factors) | Table B.6 input validation is enforced; this is not complete component coverage |
| 62305-2 Table 3 / Annexes A–C | Total R1 across applicable risk components and zones | BLOCKED | Limited R_AD and R_C1 terms now require explicit person/equipment exposure hours and R_C1 also requires Table B.9 C_LD, but R_M/R_U/R_V/R_W/R_Z, zone losses/exposure, and line topology remain incomplete; API total and R_T comparison remain null rather than using a partial sum (D-002/C-16/C-17) |
| 62305-2 Table C.2 | Typical mean loss factors | VERIFIED (limited) | All category/factor cells and merged high/normal mapping checked against supplied copy; recommended upper-range default policy recorded in `TABLE_C2_SOURCE_VERIFICATION.md` (D-019). This does not verify overall risk assessment completeness. |
| 62305-3 §5.2.2.1–§5.2.2.4 | Angle / sphere / mesh methods | VERIFIED | incl. Table 2 +25 % rule |
| 62305-3 §6.3, Tables 11–13 | Separation distance | VERIFIED | k_i/k_c/k_m single-sourced |
| 62305-3 §5.4.2.2 | Earth ≤10 Ω (Fig-5 scope) | VERIFIED | Scope-limited, never a universal claim |
| 62305-3 Tables 5/7/8/9/10 | Spacing, cross-sections, rod minima, bonding | VERIFIED | D-012/D-017/D-018 |
| 62305-3 §D.5.3.5.2.2 | 0,2 Ω four-lead test (~10 A) | VERIFIED | Scope-limited |
| 62305-4 Annex H Eqs H.1–H.3 | Induced voltage, k_c = K_S1/2 | VERIFIED | 52 annex tests |
| 62305-4 §9.3.2.2, C.2.6 | SPD coordination / multi-service | VERIFIED | Cascade + topology tests |
| 62305-4 Annex E | LEMP context | VERIFIED | Where consumed |
| IEC 62561-2:2025 / -4:2017 / -5:2023 / -7:2018 | Electrode/coating criteria, fastener and housing tests, enhancement compounds | PARTIALLY VERIFIED | HTML sources on main (commit `2d0454e`) consulted. Generic rod coating criteria and housing type-test loads incorporated. IEC 62561-4 type-test forces do not establish installed fastener capacity; actual product certification, housing dimensions, compound resistivity/density and site performance remain product-specific. |

## B. IEEE (separate framework)

| Standard | Clause | Requirement area | Software state | Notes |
|---|---|---|---|---|
| IEEE 80-2013 | Scope 1.1, Eqs (30)/(31) | AC substation grounding-fault touch/step screen | VERIFIED (restricted scope) | IEEE 80 HTML source on main (commit `2d0454e`) states lightning-surge effects are beyond scope. API now reports AC-only screen and never reports `COMPLIANT`; lightning-surge assessment explicitly unsupported (D-001). |
| IEEE 80-2013 | Cl. 16.5.2 | Prospective step for AC grounding-fault screen | VERIFIED (restricted scope) | Arithmetic fixture retained; API response explicitly excludes lightning-surge use. |
| IEEE 80-2013 | Eq (27)/(B.5) | Ground potential rise context | VERIFIED | Where consumed |
| IEEE 142-2007 | Rod formula | Earth-rod resistance context | VERIFIED | Dwight self-test |
| IEEE 142-2007 | Table 4-5 strip formulas | Flat-strip electrode resistance | NOT CALCULABLE | Image-only source; incompatible literature variants; returns "not calculable" (D-004) |
| IEEE 81-2025 | Testing objectives | Grounding test context | NOT APPLICABLE | Reference only, no formulas implemented |

## C. NFPA (separate framework)

| Standard | Requirement area | Software state | Notes |
|---|---|---|---|
| NFPA 780 | LPS (NFPA framework) | OUT OF SCOPE | Profile registered for separation only; no bundled text; no calculations sourced; never blended with IEC results |

## D. EN (separate framework)

| Standard | Requirement area | Software state | Notes |
|---|---|---|---|
| EN 124 | Traffic loading (earth pits) | NOT APPLICABLE | Context only where user supplies traffic class; no EN-sourced numeric claim |

## E. Cross-cutting claims control

| Control | State |
|---|---|
| No "compliant"/"certified"/"safe" badge without exact scope + evidence (D-016) | VERIFIED (e2e forbidden-string sweep) |
| Status vocabulary enforced (`NOT_CALCULATED → NOT EVALUATED`, etc., D-015) | VERIFIED |
| Reports carry SCOPE NOTICE + provenance (D-015) | VERIFIED (test + e2e) |
| Keyed HMAC seal described as integrity check, not signature (D-014) | VERIFIED |
| Unsupported cases return "not calculable" (D-004/D-009/D-012) | VERIFIED |
| Verification ≠ legal certification statements in every report | VERIFIED |
