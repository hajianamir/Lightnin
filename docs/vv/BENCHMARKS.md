# Benchmarks (Deliverable 9)

**Status:** VERIFIED (measurements captured from a real run of `benchmarks/bench_core.py`)
**Recorded:** 2026-12-12 · Environment: sandbox Python 3.11 (`.venv`), Linux x86_64, single run, no warm-cache tricks beyond one warm-up call per engine.

Reproduce:

```bash
.venv/bin/python benchmarks/bench_core.py --iterations 200
```

The script exits non-zero if any independent oracle mismatch — performance numbers are never accepted without oracle agreement.

## Current run (2026-12-23)

Same environment type, 200 iterations, exit code **0**. The older tables below are kept as recorded.

| Engine | Mean | p50 | p95 | max |
|---|---|---|---|---|
| Separation distance | 0.0337 ms | 0.0242 ms | 0.0758 ms | 0.1023 ms |
| Touch/step (AC screen) | 0.0152 ms | 0.0142 ms | 0.0205 ms | 0.0691 ms |
| Risk fast path (partial) | 0.0455 ms | 0.0362 ms | 0.1019 ms | 0.1338 ms |
| Zoned risk, Annex F house | 0.0787 ms | 0.0747 ms | 0.0986 ms | 0.1363 ms |
| Rolling-sphere point check | 0.0039 ms | 0.0036 ms | 0.0047 ms | 0.0229 ms |
| UQ Monte Carlo, 200 samples (20 iterations) | 0.5273 ms | 0.5259 ms | 0.5780 ms | 0.7869 ms |

| Oracle | Expected | Actual | Match |
|---|---|---|---|
| Touch tolerance (AC screen case) | 213.3 V | 213.3 V | ✓ |
| Separation required s | > 0 | 1.200 m | ✓ |
| Fast-path R_B by hand; total R1 withheld | 2.29234×10⁻⁷ | 2.29235×10⁻⁷, R1 `null` | ✓ |
| Annex F house, Table F.8 | 1.793×10⁻⁵ | 1.7929×10⁻⁵ | ✓ |

The former "Risk R1 finite" oracle was withdrawn because the fast path no longer returns a total (D-026).

## 1. Latency (200 iterations unless noted)

| Engine | Mean | p50 | p95 | max |
|---|---|---|---|---|
| Separation distance (`calculate_project`, full Project) | 0.0277 ms | 0.0250 ms | 0.0425 ms | 0.1183 ms |
| Touch/step evaluation (IEEE 80 audit case) | 0.0153 ms | 0.0143 ms | 0.0193 ms | 0.0606 ms |
| Risk R1 fast path | 0.0198 ms | 0.0184 ms | 0.0303 ms | 0.0616 ms |
| Rolling-sphere point check (R = 20 m) | 0.0047 ms | 0.0043 ms | 0.0051 ms | 0.0455 ms |
| UQ Monte Carlo, 200 samples (20 iterations) | 0.6319 ms | 0.6198 ms | 0.6843 ms | 0.8598 ms |

Notes:
- All interactive solvers are far below human-perceptible latency; the UQ engine scales linearly in samples (1 500-sample GUI run completes within the e2e wait budget).
- No I/O, no network and no randomness outside the seeded local `RandomState` are involved in these timings.

## 2. Oracle agreement (same run, exit-code enforced)

| Oracle | Expected | Actual | Match |
|---|---|---|---|
| Touch tolerance audit case (IEEE 80 Eqs 30/31 impulse form) | 331.4 V | 331.4 V | ✓ |
| Separation required s (Class I, air, GUI defaults) | > 0 | 1.200 m | ✓ |
| Risk R1 finite and ≥ 0 | ≥ 0 | 5.8684032632418975e-06 | ✓ |

Exit code of the captured run: **0** (all oracles matched).

## 3. Test-suite scale (release candidate)

| Suite | Count |
|---|---|
| Full pytest run | 1464 passed, 2 skipped, 1 xfailed |
| Characterization baselines (regression only, not oracles) | 21 passed (20 JSON baselines) |
| GUI preset contract tests | 19 passed |
| GUI end-to-end checks (real browser) | 22 passed |
| Frontend vitest | 5 passed |

## 4. Interpretation limits

These are performance and oracle-agreement measurements of the software. They are **not** statements of standards compliance for any installation and carry no certification meaning.
