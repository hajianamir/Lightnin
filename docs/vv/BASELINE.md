# Source Baseline Freeze (Deliverable 1)

**Status:** VERIFIED (record complete)
**Recorded:** 2026-12-12 (UTC)

## 1. Frozen source baseline

| Field | Value |
|---|---|
| Repository | `https://github.com/hajianamir/Lightnin` |
| Baseline commit | `120f205f20729a2044e1038442e371f184c5d75d` (merge of PR #28, branch `main`) |
| Working branch | `arena/bbc0e4ed-lightnin` (branched from the baseline commit) |
| Tags at baseline | none |
| Files at baseline | 188 (first-party ~14,119 lines Python/TypeScript) |
| Prior merged history | 28 merged PRs (recorded, not re-written) |

## 2. Baseline verification results (pre-remediation)

Recorded at the baseline commit before any first-party change:

| Gate | Result |
|---|---|
| `python -m compileall` | pass |
| `pytest tests/ -q` | **1442 passed, 2 skipped, 1 xfailed** (xfail = H7, documented) |
| `ruff check .` / `ruff format --check .` | pass |
| `mypy --config-file mypy.toml` | pass |
| `vitest run` (apps/web) | 5 passed |
| SystemDiagnostics self-test | OPERATIONAL (ki lookup, s = 1.200 m, nodal 0.00 %, Dwight 2.51 Ω) |
| Skips | 2 dist tests skipped for environmental reasons (PEP 668 / Python ≥3.12 requirement of `aegislps-standards-data` installed with `--ignore-requires-python` on sandbox Python 3.11) |

## 3. Post-remediation commits (same branch, no history rewrites)

| Commit | Content |
|---|---|
| `b5e47c9` | Phase 6 remediation: D-001..D-018 + D-016 resolved, D-019 partially resolved/blocked, characterization baselines regenerated |
| `23beafe` | Phase 9/10: real-browser GUI e2e (22/22), D-020 GUI/API contract fixes, CI release gates |
| `91dde94bdd06ef5ee5c728e474a469f54c17e416` | Deliverables, benchmarks, reports (release candidate) |

## 4. Baseline artifacts

- Clause-verification oracles (read-only, never copied into deliverables): `docs/62305-1-2024.md`, `docs/62305-2-2024.md`, `docs/62305-3-2024.md`, `docs/62305-4-2024.md`, `docs/80-2013.md`, `docs/81-2025.md`, `docs/142-2007.md`.
- Source-review ledger: `docs/vv/SOURCE_REVIEW_LEDGER.md` (Phase 2 COMPLETE).
- Research bibliography with verified oracle values: `docs/vv/RESEARCH_BIBLIOGRAPHY.md` §A.
- Defect register: `docs/vv/DEFECT_REGISTER.md` (D-001..D-020).

## 5. Environment

- Sandbox Python 3.11.2 (`.venv`, installed with `--ignore-requires-python`), ruff 0.17.6, mypy 2.4.1, Node 22, npm workspaces.
- CI runs Python 3.12 / Node 24 (`.github/workflows/ci.yml`).


### 2026-12-12 follow-up

The risk-management characterization snapshot was regenerated after the result schema added explicit `not_calculable_components` reporting. The Table C.2 follow-up confirms `R_A` is populated for all categories; the field remains empty for this fixture. This is a compatibility snapshot only, not an independent numerical oracle. Current full-suite verification is recorded in `RELEASE_REPORT.md`; the overall verdict remains NOT VERIFIED.
