# Independent Performance & Correctness Audit — 2026-12-23

**Scope:** whole engine surface (26 modules in `services/calculation-engine/`,
`packages/geometry/`, `packages/standards-data/`, API routes) re-derived
against the bundled oracles `docs/IEC_62305-1/2/3/4-2024.html` and
`docs/IEEE_80-2013.html`, plus classical earthing theory (Dwight, Sunde,
image-series Wenner). Every engine was probed with independent oracles
(closed forms, dense numerical integration, brute-force series) and
adversarial edge inputs. GUI code was not re-profiled this pass (e2e 44/44
on this tree from the PR #37 gates).

**Baseline:** pytest 1598 passed, 2 skipped, 1 xfailed (unchanged).
Benchmark suite: exit 0, all `match: true`.

**Release verdict unchanged: NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING
RELIANCE.**

---

## Confirmed bug

### A-01 (MEDIUM) — Thermal Eq. (D.7) overflows to `inf`; invalid JSON / leaked error

`PEECThermalEngine.evaluate_thermal_and_electrodynamic_stress`
(`peec_thermal.py:441`) computes `exp(exponent)` with no overflow guard.
For cross-sections well below the IEC 62305-1 Table A.4 minima the
exponent exceeds the float64 range and the result is `inf`:

| Input | Result |
|---|---|
| steel 1.0 mm², Class I | `delta_theta = inf` |
| steel 0.5 mm², Class I | `inf` |
| copper 0.1 mm², Class I | `inf` |
| aluminium 0.05 mm², Class I | `inf` |
| steel 16 mm², Class I | finite but absurd 709,840 K |

Root causes:

1. `ConductorStressResult` (line 93) has no
   `model_config = ConfigDict(allow_inf_nan=False)`, unlike the input
   model (line 55) — `inf` passes validation silently.
2. No exponent-domain check before `np.exp` (line 441).

Downstream effects, all reproduced:

- Direct callers: `json.dumps(result.model_dump(), allow_nan=False)`
  raises `ValueError: Out of range float values are not JSON compliant`.
- API `POST /api/v1/calculations/peec-thermal` with steel 1.0 mm²
  returns HTTP 422 with the raw internal message
  `"Out of range float values are not JSON compliant"` — an internal
  serialization error leaking as a client-facing validation message.
- A valid input (steel 50 mm², Class I) correctly returns 211.2 K,
  matching IEC 62305-1 Table D.3 — the formula itself is right; only
  the out-of-domain behaviour is unsafe.

**Recommended fix (not applied — report-first pass):** guard the
exponent (raise a domain `ValueError` naming Eq. (D.7) and the
implausible cross-section), add `allow_inf_nan=False` to
`ConductorStressResult`, and add a regression test at the API layer.

---

## Low-severity observations

### O-1 (LOW, documentation) — Heidler subsequent-stroke max slope exceeds Table 3 statistic

Dense integration of `evaluate_heidler_current` (`lemp_engine.py`,
Table B.1 parameters) reproduces Table 3 charge well (first positive:
Q = 100.02 C vs 100 C; W/R = 10.28 MJ/Ω vs 10 MJ/Ω, +2.8% — inside the
docstring's disclosed fit tolerances). However the fitted
subsequent-stroke (0.25/100 µs) maximum slope is 279 kA/µs at 50 kA peak,
i.e. ≈1.40× the Table 3 maximum steepness of 200 kA/µs (LPL I). This is
a known property of Heidler fits (front-time/tail matched; peak slope
overshoots) and errs conservative for induced-voltage peaks, but the
deviation is not disclosed. Recommend documenting it next to the
existing T1/T2 tolerance statement.

### O-2 (LOW, API hygiene) — `calculate_required_upf_c1` returns negative kV

For `U_i > U_w` the Eq. (C.1) helper returns a negative required level
(e.g. Uw = 2.5 kV, Ui = 10 kV → −7.5 kV). The consumer
`calculate_max_connecting_lead_length_m` clamps correctly to 0.0 m, so
no unsafe downstream value was found; the negative return is a smell
only. Recommend clamping or renaming to make the raw-difference
semantics explicit.

---

## Independently verified correct

All values below were recomputed from first principles or the bundled
standard text, not from the test suite's own expectations.

| Area | Oracle | Result |
|---|---|---|
| Rolling sphere radius | closed form √(2Rh−h²)−√(2Rz−z²), 300 randomized cases | max abs error 0; domain 0≤h≤2R guarded; z≥h → 0.0 correct |
| Protective angle | IEC 62305-3 Figure 1 (extracted from bundled HTML, read visually) | monotone per class; raises above per-class h_max (20/30/45/60 m); digitization consistent within disclosed ±1.5° |
| Dwight single rod | ρ/(2πL)·(ln(4L/a)−1), 200 cases | exact (rel err 0); linear in ρ; array(n=1) identity exact |
| Two-layer Wenner | independent 2000-term image series | agrees to ~1e-13; limits ρ₁ (a→0) and ρ₂ (a→∞) correct both layer orders; homogeneous identity exact |
| IEC l₁ minimum length | code audit | disclosed ±0.5 m digitization of Figure 5, domain-guarded ρ≤3000 Ω·m (Figure 5 NOTE 4). **Limitation:** Figure 5 has no raster image in the bundled HTML, so the curve could not be visually re-verified this pass |
| Heidler charge / energy | dense trapezoid integration vs Table 3 | Q = 100.02 C (100), W/R = 10.28 MJ/Ω (10) first positive; subsequent Q = 7.18 C at 50 kA |
| Shielding SF (Table A.4) | independent closed forms | exact incl. steel √(1+18e-6/r²) factor, Note-a 0 floor, +6 dB bonded |
| Annex A areas & frequencies | hand computation (10×20×15 m) | A_D = 9261.725 m², A_M = 69975.216 m², A_I = 768719.638 m² (L=1000 m); N_D/N_M/N_L = N_g·A·10⁻⁶ exact |
| Separation coefficients | Tables 11/12/13 | k_i = 0.08/0.06/0.04, k_m = 1.0/0.5, k_c = 1/0.66/0.44 — single-sourced in `StandardsRepository` |
| SPD Rule 1 boundary | Clause C.2.3.1.2/.4 | d ≤ 10 m → 0.8·U_w; d > 10 m and omitted → 0.5·U_w; L_max clamps at 0.0 |
| Mesh +25% rule | Clause 5.2.2.4 | 12.5×7.5 m (perimeter preserved) PASS; 12.5×10 m FAIL; 12.6 m FAIL |
| Earth-rod sizing | inverse check | honest `TARGET_NOT_MET_…` status when the site cannot reach target (ρ=500 Ω·m case) |
| UQ Monte Carlo | determinism + timing | same-seed bit-identical; 100k samples in 0.02 s |
| Design optimization | smoke case | 0.01 s; status honestly names sampled coverage (`SEARCH_COMPLETED_ALL_SAMPLED_TARGETS_COVERED`) |
| Thermal Eq. (D.7), valid domain | Table D.3 | steel 50 mm² Class I → 211.2 K exactly (see A-01 for out-of-domain) |

## Test-rigour mutation spot-check

Mutating `ki_class_I` 0.08 → 0.09 in the standards repository caused
**23 separation tests to fail**; restoring the value returned all 107
separation-selected tests to pass and left the tree clean
(`git diff` empty). The suite genuinely pins the separation physics.

## Performance

No pathologies found. Benchmark suite exits 0 with all comparisons
matching expected values. Worst-case identified cost is the two-layer
Wenner series at k→−1, which is term-capped and **raises** on
non-convergence instead of returning a truncated value — correct
honest-failure behaviour. UQ (100k samples, 0.02 s) and optimization
(smoke case, 0.01 s) are not bottlenecks.

## Candidate findings refuted during the audit

- Rolling-sphere "h > R does not raise": the valid domain is
  0 ≤ h ≤ 2R per the docstring and code; z ≥ h → 0.0 is the correct
  protection semantics. Not a bug.
- Heidler W/R +2.8% vs Table 3: within the fit tolerances disclosed in
  the module docstring (T2 +5.93%). Not a bug (see O-1 for the slope).

## Summary

One MEDIUM robustness bug (A-01, thermal overflow → invalid JSON /
leaked error message), two LOW observations (O-1, O-2). Every other
engine probed matched its independent oracle exactly or within
disclosed digitization/fit tolerances. No fixes were applied in this
report-first pass; A-01 should be registered (proposed D-044) and
fixed with a regression test before any reliance discussion.

## Remediation addendum (same day)

All findings remediated under D-044 and verified: exponent guard +
`allow_inf_nan=False` on `ConductorStressResult` (A-01), slope disclosure
docstring + pinning test (O-1), Eq. (C.1) clamp to 0.0 with the original
-202.14 kV oracle preserved in the updated Annex H test (O-2). Regression
tests added in five test files; full suite 1607 passed, 2 skipped,
1 xfailed; ruff and mypy clean. The early "Recommended fix (not applied)"
note above is superseded by this addendum.
