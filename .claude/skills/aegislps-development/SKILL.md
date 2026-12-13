---
name: aegislps-development
description: >
  Work on the AegisLPS lightning-protection codebase (Python engines, FastAPI
  service, React workbench). Use when editing calculation modules, adding or
  fixing tests, touching standards parameters, updating reports, running the
  verification gates, or when asked about this repository's architecture,
  verification status, defect register, or how to make a compliant change.
---

# AegisLPS Development Skill

Guided workflow for making changes to this repository without violating its
verification rules. The authoritative long-form policy is `AGENTS.md` at the
repo root — follow it; this skill is the operational cheat sheet.

## Ground truth (check before claiming anything)

- **Release verdict:** `NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE`
  (blocked: D-019, IEC 62305-2 Table C.2 cells). Source: `docs/vv/RELEASE_REPORT.md`.
  Never soften this status anywhere.
- **Defects:** `docs/vv/DEFECT_REGISTER.md` (D-001…D-020; D-019 partial/blocked).
- **Verification package index:** `docs/vv/README.md`.
- **Clause oracles (read-only):** `docs/62305-{1,2,3,4}-2024.md`,
  `docs/80-2013.md`, `docs/81-2025.md`, `docs/142-2007.md`. Cite clause ids and
  line anchors; **never copy standards prose into new files**.

## The five-minute loop

```bash
# 0. Env exists? (fresh clone has no .venv/node_modules — both gitignored)
.venv/bin/pytest --version || { python3 -m venv .venv &&
  .venv/bin/pip install -q -r requirements-dev.txt &&
  .venv/bin/pip install -q --ignore-requires-python -e packages/standards-data \
    -e packages/domain-model -e packages/geometry -e packages/reporting \
    -e services/calculation-engine -e services/api; }

# 1. Locate the clause anchor
grep -n "Table 8 –" docs/62305-3-2024.md | tail -1
sed -n '1475,1500p' docs/62305-3-2024.md

# 2. Oracle test first, then implementation, then gates
.venv/bin/pytest tests/test_<area>.py -q
.venv/bin/ruff check . && .venv/bin/ruff format . && .venv/bin/ruff format --check .
.venv/bin/mypy --config-file mypy.toml
.venv/bin/pytest tests/ -q          # must end: 1464 passed, 2 skipped, 1 xfailed
npm test && npm run build --workspace=apps/web
node tests/e2e/gui_e2e.mjs          # must end: ALL 22 CHECKS PASSED
```

## Where changes belong

| Change | Location | Constraint |
|---|---|---|
| Standards parameter (k_i, k_m, k_c, radii…) | `packages/standards-data/.../repository.py` | single source; engines call `get_parameter(standard_key, param_id)` |
| Framework/profile rule | `packages/standards-data/.../profiles.py` | one framework per computation; never blend IEC/IEEE/NFPA/EN |
| Formula / physics | `services/calculation-engine/aegislps_engine/<module>.py` | clause citation in docstring + independent oracle in `tests/` |
| Endpoint | `services/api/aegislps_api/main.py` | thin wiring; ValueError→422; add contract test |
| Report wording / seal / provenance | `packages/reporting/aegislps_reporting/` | SCOPE NOTICE; "integrity check, not a signature"; status map |
| GUI display or fetch | `apps/web/src/App.tsx` | no physics, no hardcoded results, `res.ok` checks + visible errors |
| New GUI-exposed endpoint | `apps/web/src/calculationPresets.json` + `tests/test_gui_calc_presets.py` | preset must return HTTP 200 against the live API |
| Behaviour change | engine + tests + `tests/characterization/generate_baseline.py` | regenerate baselines; never hand-edit JSON |
| Finding / fix record | `docs/vv/DEFECT_REGISTER.md` (+ affected rows in CALCULATION_REGISTER, TRACEABILITY_MATRIX, COMPLIANCE_MATRIX) | keep original values/evidence in the entry |

## Non-negotiables (abbreviated from AGENTS.md §2)

1. No fabricated claims — use only `VERIFIED / FAILED / BLOCKED / NOT
   APPLICABLE / OUT OF SCOPE`.
2. Never weaken or delete tests; never edit an expected value to match output;
   preserve originals in the defect register.
3. Oracles come from standards texts or hand computation — never from prior
   program output; characterization snapshots are regression-only.
4. Unsupported input ⇒ `not calculable` / `None`, never a plausible number.
5. No broad `except`, no `continue-on-error`, no hidden retries.
6. IEEE 80 AC equations are never used as lightning-impulse calculations.
7. Never rewrite history; record full SHAs; push only the current branch.

## Known traps

- **Table C.2 (62305-2) is BLOCKED (D-019):** OCR rows interleave; only the
  first two value groups per row line (`L_T`/`L_D`) are pinnable; row 3
  `L_T`/`L_D` are absent; `L_F`/`L_O` ambiguous. Do not guess cells, do not
  search the web again for the table (exhausted).
- **62305-3 tables:** Table 5 = spacing, Table 7 = cross-sections, Table 8 =
  rod diameters. Locate with `grep -n "Table N –" | tail -1`.
- **GUI path:** `apps/web/src/App.tsx` — no `components/` directory for it.
- **RNG:** engines use local `np.random.RandomState` (MT19937). Never switch
  to `default_rng` — it broke historical streams before.
- **Status strings in tests** are deliberate vocabulary locks: update them only
  with the original string retained in a comment and a register note.
- **Formatting:** run `ruff format .` (not just `check`) before committing.
- **E2E without browser downloads:** `E2E_FORCE_SPARTICUZ=1
  E2E_NSS_LIB_DIR=<nss-lib-path> node tests/e2e/gui_e2e.mjs`.

## Reporting results

Always report: commit SHA, exact gate outputs (counts), and which register rows
were updated. If any required item is `FAILED` or `BLOCKED`, the overall verdict
stays `NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE`.
