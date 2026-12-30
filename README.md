# AegisLPS — Advanced Lightning Protection Engineering Suite

**IEC 62305:2024-grounded calculation engines, FastAPI service, and a browser workbench for lightning-protection engineering — rebuilt and independently verified against clause-level oracles.**

[![CI](https://github.com/hajianamir/Lightnin/actions/workflows/ci.yml/badge.svg)](https://github.com/hajianamir/Lightnin/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

> ### ⚠️ Verification status
> **Current verdict: `NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE`**
> Release blockers include the unverified application of IEEE 80 grounding-fault
> equations as a lightning-impulse touch/step limit (**D-001 scope**), unverified
> engineering models and missing product/site evidence. The zoned IEC 62305-2 risk engine
> matches the Annex F case studies, but its inputs are not verified by the software.
> The release verdict remains NOT VERIFIED; see the [`follow-up audit`](docs/vv/INDEPENDENT_AUDIT_2026-12-12.md),
> the [`2026-12-23 performance audit`](docs/vv/INDEPENDENT_AUDIT_2026-12-23.md) (D-044),
> and [`release report`](docs/vv/RELEASE_REPORT.md).
> This software is a **verification tool, not a certification**. It must never be
> presented as legal certification, standards conformance, or approval of an
> installation.

---

## Features

- **Separation distance engine** — IEC 62305-3:2024 Cl. 6.3, Eqs. (5)/(6), Tables 11–13 (`k_i`, `k_c`, `k_m`), multi-segment routes and NOTE-1 handling.
- **Air-termination geometry** — rolling sphere (Table 2 radii 20/30/45/60 m), protective angle, mesh method (§5.2.2.4 a–f incl. the Table 2 +25 % rule), arbitrary-mesh screening.
- **Touch & step potentials** — IEEE Std 80-2013 Eqs. (30)/(31) as an explicitly labelled lightning-impulse adaptation (never the AC 50/60 Hz form).
- **Earthing** — Dwight multi-rod arrays, Type-B ring assessment, rod/pit sizing with IEC 62305-3 Table 8 minima; unsupported inputs return *not calculable*, never plausible-looking numbers.
- **Risk (IEC 62305-2)** — zoned engine for every Table 3 risk component and the Table 4 frequency of damage, checked against the Annex F house, office and hospital case studies. Two older endpoints return partial components and withhold total R1.
- **LEMP / induced voltage (IEC 62305-4 Annex H)** — `k_c = K_S1/2`, shielding-role separation, SPD coordination (C.2.3) and multi-service topology screening (C.2.6).
- **Supporting engines** — nodal current sharing, PEEC thermal/electrodynamic stress, UQ Monte-Carlo screening, rod-placement optimiser, BOM/lifecycle takeoff, PV clearance & bonding, HVI conductor screening.
- **Reports** — DOCX/PDF with SHA-256 input fingerprints, provenance tables, scope notices, and a FIPS 198-1 keyed-HMAC integrity seal (an integrity check — *not* a digital signature).
- **Web workbench** — React + Vite + three.js GUI driving the same verified core through the API, plus a Direct-API calculator tab covering 19 endpoints.

## Architecture

```
Lightnin/
├── packages/
│   ├── standards-data/    # StandardsRepository + framework profiles (IEC/IEEE/NFPA/EN separation)
│   ├── domain-model/      # Pydantic project model, keyed-HMAC integrity, DB models
│   ├── geometry/          # Rolling sphere, protective angle, mesh methods
│   └── reporting/         # DOCX/PDF renderers, provenance & scope notices
├── services/
│   ├── calculation-engine/# aegislps_engine — 26 calculation modules
│   └── api/               # FastAPI app (/api/v1/**, health, reports, exports)
├── apps/
│   ├── web/               # React SPA (dev server proxies /api → :8000)
│   └── desktop/           # Tauri sidecar configuration
├── tests/                 # 61 suites: oracles, property/mutation anchors,
│   │                      # characterization baselines, API contract tests
│   └── e2e/               # Real-browser GUI e2e (Playwright / Chromium)
├── benchmarks/            # bench_core.py — latency + oracle-enforced benchmarks
└── docs/                  # Bundled clause oracles (HTML), ADRs, KNOWN_ISSUES,
                           # and docs/vv/ — the full verification package
```

**Single-core rule:** the GUI never implements physics. Every displayed number comes from the same engine modules the test suite verifies.

## Standards & frameworks

| Framework | Role |
|---|---|
| **IEC 62305:2024 Parts 1–4** | Primary calculation basis (bundled clause oracles `docs/IEC_62305-*-2024.html`) |
| **IEEE Std 80-2013** | Touch/step tolerances, grounding context — kept strictly separate from IEC results |
| **NFPA / EN** | Profiles registered for separation only; no calculations sourced (OUT OF SCOPE) |

Framework separation is by construction: each engine declares exactly one framework profile in `aegislps_standards.profiles` (`profile_for_engine` resolves an engine id to its single owning profile and raises if an engine is claimed by zero or two profiles), and results are never blended into a single "compliant" claim. The registry is data, not a runtime gate: no engine consults it during a calculation, so separation rests on the declared ownership plus code review, not on enforcement at call time.

## Quick start

### Windows (one command)

```bat
start.bat              :: install prerequisites if needed, then launch API + web UI
start.bat --no-web     :: launch API only (skip the web UI window)
start.bat --test       :: install, then run the pytest suite
start.bat --reinstall  :: clean reinstall
```

### Manual (Linux/macOS)

```bash
# 1. Python environment
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pip install --ignore-requires-python \
      -e packages/standards-data \
      -e packages/domain-model \
      -e packages/geometry \
      -e packages/reporting \
      -e services/calculation-engine \
      -e services/api

# 2. API service (http://127.0.0.1:8000, /health)
export AEGISLPS_INTEGRITY_KEY='at-least-32-bytes-secret-key-here'   # required for report seals
.venv/bin/uvicorn aegislps_api.main:app --host 127.0.0.1 --port 8000

# 3. Web workbench (http://127.0.0.1:5173, proxies /api → :8000)
npm ci
npm run dev --workspace=apps/web
```

`AEGISLPS_INTEGRITY_KEY` (≥ 32 UTF-8 bytes) is **fail-closed**: checksum/report endpoints return HTTP 503 until it is set.

## Verification gates

```bash
# Python: lint, format, types, full suite
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/mypy --config-file mypy.toml
.venv/bin/pytest tests/ -q                     # 1607 passed, 2 skipped, 1 xfailed

# Frontend: unit tests, types, build, audit
npm test                                        # vitest
npm run build --workspace=apps/web              # tsc + vite build
npm audit --audit-level=moderate

# GUI end-to-end (real Chromium + real API + Vite)
node tests/e2e/gui_e2e.mjs                      # nonzero exit on any failed check

# Benchmarks (latency + independent oracles; exits nonzero on oracle mismatch)
.venv/bin/python benchmarks/bench_core.py --iterations 200
```

CI (`.github/workflows/ci.yml`) runs `python-tests`, `frontend-build`, and `gui-e2e`, then a **`release-gate`** job that fails if any gate is `failure`, `cancelled`, or `skipped`. There is no `continue-on-error` anywhere.

## Documentation map

| Start here | Path |
|---|---|
| **Release verdict & outstanding work** | [`docs/vv/RELEASE_REPORT.md`](docs/vv/RELEASE_REPORT.md) |
| **Independent audit follow-up** | [`docs/vv/INDEPENDENT_AUDIT_2026-12-12.md`](docs/vv/INDEPENDENT_AUDIT_2026-12-12.md) |
| **2026-12-23 performance audit (D-044)** | [`docs/vv/INDEPENDENT_AUDIT_2026-12-23.md`](docs/vv/INDEPENDENT_AUDIT_2026-12-23.md) |
| **In-app help guideline (comprehensive HTML reference)** | [`apps/web/public/help.html`](apps/web/public/help.html) — open via the **? help icon** in the web workbench header (served at `/help.html`) |
| Deliverables index (15/15) | [`docs/vv/README.md`](docs/vv/README.md) |
| Defect register (D-001…D-044) | [`docs/vv/DEFECT_REGISTER.md`](docs/vv/DEFECT_REGISTER.md) |
| Calculation register (every formula + oracle) | [`docs/vv/CALCULATION_REGISTER.md`](docs/vv/CALCULATION_REGISTER.md) |
| Traceability matrix (clause → code → test) | [`docs/vv/TRACEABILITY_MATRIX.md`](docs/vv/TRACEABILITY_MATRIX.md) |
| Standards register & framework separation | [`docs/vv/STANDARDS_REGISTER.md`](docs/vv/STANDARDS_REGISTER.md) |
| Source review ledger / research bibliography | [`docs/vv/SOURCE_REVIEW_LEDGER.md`](docs/vv/SOURCE_REVIEW_LEDGER.md), [`docs/vv/RESEARCH_BIBLIOGRAPHY.md`](docs/vv/RESEARCH_BIBLIOGRAPHY.md) |
| Numerical & GUI verification reports | [`docs/vv/NUMERICAL_VERIFICATION_REPORT.md`](docs/vv/NUMERICAL_VERIFICATION_REPORT.md), [`docs/vv/GUI_VERIFICATION_REPORT.md`](docs/vv/GUI_VERIFICATION_REPORT.md) |
| Open historical findings | [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md) |
| Architecture decision records | `docs/adr/` |

Clause-verification oracles (the bundled `docs/IEC_62305-*-2024.html`, `docs/IEC_62561-*.html` and `docs/IEEE_80-2013.html` texts) are reference texts for tests — **never copy text from them into new documents or artifacts.**

## Working with AI agents

Read [`AGENTS.md`](AGENTS.md) before changing code. It covers the architecture map, the exact commands, and the hard rules (oracle discipline, no test weakening, framework separation, status vocabulary). A dedicated skill lives at [`.claude/skills/aegislps-development/SKILL.md`](.claude/skills/aegislps-development/SKILL.md).

## License

[MIT](LICENSE) © 2026 hajianamir.

## Disclaimer

This repository provides **software verification of calculation code within an explicitly defined scope**. It is not legal certification, not a standards-conformance certificate, and not approval of any real-world installation. Engineering use requires licensed standards text and review by a qualified engineer.
