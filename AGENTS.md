# AGENTS.md — How to work on the AegisLPS codebase

Instructions for AI agents (and new engineers) contributing to this repository.
Read this fully before editing code. A condensed skill version lives at
`.claude/skills/aegislps-development/SKILL.md`.

---

## 1. What this repository is

A lightning-protection engineering suite: verified calculation engines
(Python), a FastAPI service, and a React web workbench — all rebuilt against
clause-level oracles from the bundled standards texts in `docs/`.

**Current release verdict: `NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE`**
(unverified engineering models, product/site evidence and D-036 remain; see
`docs/vv/RELEASE_REPORT.md` §17). Never soften, remove, or reword this status in any
artifact.

## 2. Hard rules (violating these fails review)

1. **No unsupported claims.** Never fabricate source inspection, clause
   references, calculations, test results, or compliance statements. If you did
   not verify it, say `BLOCKED` or `NOT APPLICABLE`.
2. **Never weaken tests to get green.** Do not delete, skip, loosen tolerances,
   or edit an expected value to match program output. If an oracle is wrong,
   prove the correct value independently and preserve the original evidence in
   `docs/vv/DEFECT_REGISTER.md`.
3. **Oracle discipline.** Tests must assert values derived from the bundled
   standards texts or hand/analytic computation — never the program's previous
   output. Characterization snapshots in `tests/characterization/baseline/` are
   regression-only; regenerate them with
   `python tests/characterization/generate_baseline.py` after intentional
   behaviour changes — never hand-edit the JSON, never treat them as oracles.
4. **Framework separation.** IEC, IEEE, NFPA and EN must stay explicitly
   separated. Never blend them into one "compliant" result. IEEE Std 80 AC
   touch/step equations must never be used as lightning-impulse safety
   calculations (the impulse adaptation is labelled in `touch_step.py`).
5. **Status vocabulary only:** `VERIFIED`, `FAILED`, `BLOCKED`,
   `NOT APPLICABLE`, `OUT OF SCOPE`. No "compliant"/"certified"/"safe" badges
   without exact scope and evidence. Software verification is never presented
   as legal certification.
6. **Unsupported ⇒ not calculable.** When inputs or sources are missing,
   return `not calculable` / `None` / an explicit status — never a plausible
   fallback number (see D-004, D-009, D-012 precedents).
7. **No broad exception swallowing.** Failures must surface to the user/UI
   (see D-016/D-020: every fetch checks `res.ok` and renders an error banner).
8. **No `continue-on-error`, disabled validators, or hidden retries** in CI or
   test code.
9. **Do not copy standards text** from `docs/62305-*.md`, `docs/80-2013.md`,
   `docs/81-2025.md`, `docs/142-2007.md` into new files, reports, or CI
   artifacts — cite clause identifiers and your own computed values only.
10. **Never rewrite git history.** Record the full commit SHA for every audit
    or test result you report. Push only to the current working branch.

## 3. Commands (run from repo root)

```bash
# Python env (recreate after a fresh clone; .venv is gitignored)
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pip install --ignore-requires-python -e packages/standards-data \
    -e packages/domain-model -e packages/geometry -e packages/reporting \
    -e services/calculation-engine -e services/api

# Gates — ALL must pass before you commit
.venv/bin/ruff check .                 # lint
.venv/bin/ruff format --check .        # formatting (run `ruff format .` to fix)
.venv/bin/mypy --config-file mypy.toml # types
.venv/bin/pytest tests/ -q             # expect 1571 passed, 2 skipped (Python < 3.12), 1 xfailed
npm ci && npm test                     # vitest (10 tests)
npm run build --workspace=apps/web     # tsc (strict) + vite build
node tests/e2e/gui_e2e.mjs             # real-browser e2e, 40 checks, exit 0 required
.venv/bin/python benchmarks/bench_core.py --iterations 200   # exit 0 = oracles matched
```

Run the API + web for manual testing:

```bash
export AEGISLPS_INTEGRITY_KEY='at-least-32-bytes-secret-key-here'
.venv/bin/uvicorn aegislps_api.main:app --port 8000
npm run dev --workspace=apps/web        # http://127.0.0.1:5173, proxies /api → :8000
```

Fast iteration tip: `pytest tests/test_<area>.py -q` for your area, then the
full suite once. For a single test: `pytest tests/x.py::test_name -q`.

## 4. Architecture map — where changes go

| Layer | Path | Rules |
|---|---|---|
| Standards data | `packages/standards-data/aegislps_standards/` | `repository.py` = single source for `k_i`/`k_m`/`k_c` params (`get_parameter(standard_key, param_id)`); `profiles.py` = one-framework-per-computation rule. Add parameters here, never inline in engines. |
| Domain model | `packages/domain-model/aegislps_domain/` | `models.py` (strict Pydantic, `allow_inf_nan=False`), `integrity.py` (keyed HMAC, fail-closed). |
| Geometry | `packages/geometry/aegislps_geometry/` | Rolling sphere / angle / mesh — shared Table 2 radii must stay consistent across engines. |
| Engines | `services/calculation-engine/aegislps_engine/` | Pure calculation logic. No I/O, no global RNG (`np.random.RandomState` locally — never switch RNG family), no framework blending. Every formula needs a clause citation in the docstring and an independent oracle in tests. |
| API | `services/api/aegislps_api/main.py` | Thin wiring only. `ValueError → 422`, `IntegrityKeyNotConfigured → 503`. Every endpoint has a contract test. |
| Reporting | `packages/reporting/aegislps_reporting/` | SCOPE NOTICE, provenance table, status map, HMAC seal wording ("integrity check, not a digital signature"). |
| GUI | `apps/web/src/` | Display-only. No physics, no fabricated constants (D-016), every fetch checks `res.ok` and shows errors (D-020). New API endpoints: add a preset to `apps/web/src/calculationPresets.json` **and** keep `tests/test_gui_calc_presets.py` green (it POSTs every preset to the live API). |
| Tests | `tests/` | Oracles first; mutation/property anchors; `# Sanity check only` only where an independent reference genuinely does not exist (7 allowed — see H14). |
| E2E | `tests/e2e/gui_e2e.mjs` | Spawns real uvicorn + Vite + Chromium. Prefer official Playwright (CI); `@sparticuz/chromium` fallback for sandboxes without browser downloads. |
| Verification package | `docs/vv/` | Registers/matrix/reports — update the matching row whenever behaviour or scope changes. |

## 5. Workflow for a code change

1. **Find the clause.** Locate the requirement anchor in the bundled oracle
   (`docs/62305-*.md` etc.) — use `grep -n` for TOC line numbers, then `sed -n`
   around them. Record the anchor in your test/docstring.
2. **Write/adjust the oracle test first** with an independently computed value.
3. **Implement** in the engine (single-sourced from `StandardsRepository` when
   it is a standards parameter).
4. **Run gates** (§3). If behaviour changed intentionally, regenerate
   characterization baselines — never hand-edit them.
5. **Update registers:** `docs/vv/DEFECT_REGISTER.md` (new D-xxx with
   evidence/disposition/original values), plus the affected rows in
   `CALCULATION_REGISTER.md` / `TRACEABILITY_MATRIX.md` / `COMPLIANCE_MATRIX.md`.
6. **Commit** with a message naming defects fixed and gate results; record the
   full SHA in any report you update. Push only the current branch.

## 6. Pitfalls that have burned previous agents

- The bundled standards are HTML (`docs/IEC_62305-{1,2,3,4}-2024.html`). Read table
  markup, not flattened text: IEC 62305-2 Table C.2 `L_T`/`L_D` use `rowspan="4"`,
  and missing that caused D-019 and D-033.
- IEC 62305-2 Annex F has fully worked case studies. Use them as oracles for any risk
  change (`tests/test_zoned_risk_annex_f.py`); they exposed D-029, D-030 and D-033.
- `docs/62305-3-2024.md`: Table 5 = down-conductor spacing; **Table 7** =
  cross-sections; **Table 8** = rod diameters (`grep -n "Table 8 –" | tail -1`).
- GUI lives at `apps/web/src/App.tsx` (there is no `components/` dir for it).
- API parameter lookup is `get_parameter(standard_key, param_id)` — there is no
  `.parameters` attribute.
- Status-string tests are brittle on purpose: if one fails after a wording
  change, that is the register telling you the vocabulary moved — update the
  test **with the original string preserved in a comment** and note it in the
  defect register.
- `np.random.default_rng` broke historical test streams once — engines use
  local `np.random.RandomState(seed)` (MT19937). Never change the RNG family.
- Lint gates include `ruff format --check` — run `ruff format .` before
  committing; `edit_file` replacements should be preceded by reading the exact
  target block (large hand-typed blocks fail to match).
- The sandbox may lack browsers for e2e: `E2E_FORCE_SPARTICUZ=1
  E2E_NSS_LIB_DIR=<path> node tests/e2e/gui_e2e.mjs` uses the npm-bundled
  Chromium; GitHub Actions uses `npx playwright install --with-deps chromium`.
  The NSS/NSPR libraries are in the same package: brotli-decompress and untar
  `node_modules/@sparticuz/chromium/bin/al2023.tar.br` outside the repo and pass its
  `lib/` as both `E2E_NSS_LIB_DIR` and `LD_LIBRARY_PATH`.

## 7. Where to find things

- Verification package index: `docs/vv/README.md`
- Every defect ever filed: `docs/vv/DEFECT_REGISTER.md` (D-001…D-036)
- Oracles for standards values: `docs/vv/RESEARCH_BIBLIOGRAPHY.md` §A
- CI definition: `.github/workflows/ci.yml` (`python-tests`, `frontend-build`,
  `gui-e2e`, aggregate `release-gate`)
- Historical findings: `docs/KNOWN_ISSUES.md` (audit-cycle sources were removed
  as superseded; current status lives in `docs/vv/`)
