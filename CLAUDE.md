# CLAUDE.md

Read **`AGENTS.md`** first — it is the authoritative guide for working on this
codebase (architecture map, commands, hard rules, pitfalls).

- Skill for this repo: `.claude/skills/aegislps-development/SKILL.md`
- Verification package & current verdict: `docs/vv/README.md`,
  `docs/vv/RELEASE_REPORT.md` (`NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING
  RELIANCE` — blocked item D-019)

Quick gates (from repo root):

```bash
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/mypy --config-file mypy.toml
.venv/bin/pytest tests/ -q        # 1464 passed, 2 skipped, 1 xfailed
npm test && npm run build --workspace=apps/web
node tests/e2e/gui_e2e.mjs         # ALL 22 CHECKS PASSED required
```

Never weaken tests, never blend IEC/IEEE/NFPA/EN claims, never copy standards
prose from `docs/` into new files, never soften the release verdict.
