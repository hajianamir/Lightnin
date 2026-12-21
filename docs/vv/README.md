# V&V Deliverables Index

Verification package for AegisLPS. The historical release report is superseded by [`INDEPENDENT_AUDIT_2026-12-12.md`](INDEPENDENT_AUDIT_2026-12-12.md), which audits merge `a43b289` and records current follow-up fixes.
Final verdict: **`NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE`** (IEEE 80 lightning-impulse applicability and incomplete risk scope remain blocked; D-019 Table C.2 mapping is now verified against the supplied copy).

| # | Deliverable | File |
|---|---|---|
| 1 | Source baseline | `BASELINE.md` |
| 2 | Source review ledger | `SOURCE_REVIEW_LEDGER.md` |
| 3 | Research bibliography (oracle values §A) | `RESEARCH_BIBLIOGRAPHY.md` |
| 4 | Standards register | `STANDARDS_REGISTER.md` |
| 5 | Calculation register | `CALCULATION_REGISTER.md` |
| 6 | Traceability matrix | `TRACEABILITY_MATRIX.md` |
| 7 | Defect register (D-001..D-021) | `DEFECT_REGISTER.md` |
| 8 | Corrected code | repository (commits `b5e47c9`, `23beafe`, deliverables commit) |
| 9 | Benchmarks | `BENCHMARKS.md` + `benchmarks/bench_core.py` |
| 10 | CI workflows | `../.github/workflows/ci.yml` |
| 11 | Numerical verification report | `NUMERICAL_VERIFICATION_REPORT.md` |
| 12 | GUI verification report | `GUI_VERIFICATION_REPORT.md` |
| 13 | Compliance matrix | `COMPLIANCE_MATRIX.md` |
| 14 | Documentation package | `../docs/` (numbered specs) + this `vv/` set |
| 15 | Release report (historical release-candidate verdict) | `RELEASE_REPORT.md` |
| Follow-up | Independent audit and current correction results | `INDEPENDENT_AUDIT_2026-12-12.md` |
| Table C.2 source verification | IEC 62305-2:2024 Table C.2 mapping and evidence record | `TABLE_C2_SOURCE_VERIFICATION.md` |

Standing rules applied throughout: no unsupported claims; states limited to VERIFIED / FAILED / BLOCKED / NOT APPLICABLE / OUT OF SCOPE; no oracle was ever edited to match program output; IEC/IEEE/NFPA/EN never blended; no "compliant/certified/safe" claims without exact scope and evidence; software verification is never presented as legal certification.
