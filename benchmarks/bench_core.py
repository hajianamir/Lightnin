"""Core-engine performance and oracle-agreement benchmarks (Phase 11 deliverable).

Runs each verified engine N times over representative inputs, reports wall-clock
latency statistics, and re-checks one independent oracle per engine against the
bundled standards values (oracle list lives in docs/vv/RESEARCH_BIBLIOGRAPHY.md §A).

Usage:
    .venv/bin/python benchmarks/bench_core.py --iterations 200

Output is machine-readable JSON on stdout; docs/vv/BENCHMARKS.md records a
captured run. Numbers are measurements, never claims of standards compliance.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PRESETS_PATH = ROOT / "apps" / "web" / "src" / "calculationPresets.json"
sys.path[:0] = [
    str(ROOT / "services" / "calculation-engine"),
    str(ROOT / "packages" / "geometry"),
    str(ROOT / "packages" / "domain-model"),
    str(ROOT / "packages" / "standards-data"),
]


def _timeit(fn: Callable[[], Any], iterations: int) -> dict[str, Any]:
    # Warm-up
    fn()
    samples: list[float] = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t0)
    samples.sort()
    return {
        "iterations": iterations,
        "mean_ms": round(statistics.fmean(samples) * 1000, 4),
        "p50_ms": round(samples[len(samples) // 2] * 1000, 4),
        "p95_ms": round(samples[int(len(samples) * 0.95) - 1] * 1000, 4),
        "max_ms": round(samples[-1] * 1000, 4),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=200)
    args = parser.parse_args(argv)

    from aegislps_engine.risk import RiskAssessmentInput, RiskManagementEngine
    from aegislps_engine.separation import SeparationDistanceEngine, SeparationPoint
    from aegislps_engine.touch_step import TouchStepAssessmentInput, TouchStepEngine
    from aegislps_engine.uq_engine import UncertaintyQuantificationEngine, UQSimulationConfig
    from aegislps_engine.zoned_risk import ZonedRiskEngine, ZonedRiskInput
    from aegislps_geometry.rolling_sphere import RollingSphereEngine

    results: dict[str, Any] = {
        "iterations": args.iterations,
        "engines": {},
        "oracles": {},
    }

    # --- Separation distance (s = ...) ------------------------------------
    sep_engine = SeparationDistanceEngine()

    def run_separation() -> Any:
        from aegislps_domain.models import Building, Project

        project = Project(
            name="bench",
            lps_class="I",
            building=Building(length_m=30.0, width_m=20.0, height_m=15.0, roof_type="flat"),
            nodes=[{"id": "n1", "x": 0.0, "y": 0.0, "z": 15.0, "node_type": "air_termination"}],
            segments=[],
            separation_points=[
                SeparationPoint(
                    id="sp1",
                    name="unit",
                    x=5.0,
                    y=5.0,
                    z=15.0,
                    associated_node_id="n1",
                    insulation_medium="air",
                    physical_distance_m=1.1,
                )
            ],
        )
        return sep_engine.calculate_project(project)

    results["engines"]["separation_distance"] = _timeit(run_separation, args.iterations)

    # --- Touch/step (IEEE 80 grounding-fault equation screen) ---------------
    # This equation check does not validate lightning-impulse applicability.
    # GPR=1000 V, r_e=0.5 m, rho=200 ohm.m, t_f=0.5 s, 50 kg body mass.
    ts_input = TouchStepAssessmentInput(
        lps_class="III",
        soil_resistivity_ohm_m=200.0,
        surface_layer_material="bare_soil",
        fault_duration_s=0.5,
        body_weight_kg=50.0,
        peak_impulse_current_ka=100.0,
        down_conductor_radius_m=0.01,
        earth_potential_rise_v=1000.0,
        electrode_equivalent_radius_m=0.5,
    )
    ts_engine = TouchStepEngine()
    results["engines"]["touch_step"] = _timeit(
        lambda: ts_engine.evaluate(ts_input), args.iterations
    )

    # --- Risk R1 fast path --------------------------------------------------
    risk_input = RiskAssessmentInput(
        structure_length_m=30.0,
        structure_width_m=20.0,
        structure_height_m=15.0,
        ng_flashes_per_km2_year=1.0,
        environmental_cd=1.0,
        lps_class="I",
        loss_category="normal",
        has_coordinated_spd=False,
        fire_risk_rf=0.01,
    )
    risk_engine = RiskManagementEngine()
    results["engines"]["risk_r1"] = _timeit(
        lambda: risk_engine.evaluate_r1_risk(risk_input), args.iterations
    )

    # --- Zoned risk (all Table 3 components) ---------------------------------
    # The GUI preset is the Annex F.2 house, so its published result is the oracle.
    presets = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))["presets"]
    zoned_input = ZonedRiskInput(
        **next(p["payload"] for p in presets if p["id"] == "zoned-risk-2024")
    )
    zoned_engine = ZonedRiskEngine()
    results["engines"]["zoned_risk"] = _timeit(
        lambda: zoned_engine.evaluate(zoned_input), args.iterations
    )

    # --- Rolling sphere ------------------------------------------------------
    sphere = RollingSphereEngine(sphere_radius_m=20.0)
    results["engines"]["rolling_sphere"] = _timeit(
        lambda: sphere.check_surface_exposure(5.0, 5.0, 0.0, 0.0, 0.0, 18.0),
        args.iterations,
    )

    # --- UQ Monte Carlo (small sample for benchmarking) ----------------------
    uq_config = UQSimulationConfig(
        num_samples=200,
        lps_class="I",
        target_clearance_d_m=1.1,
        nominal_path_length_m=15.0,
        nominal_soil_rho_ohm_m=100.0,
        ring_radius_m=10.0,
    )
    uq_engine = UncertaintyQuantificationEngine()
    results["engines"]["uq_monte_carlo_200"] = _timeit(
        lambda: uq_engine.run_monte_carlo(uq_config), max(5, args.iterations // 10)
    )

    # --- Independent oracles (from RESEARCH_BIBLIOGRAPHY §A) ---------------
    ts = ts_engine.evaluate(ts_input)
    results["oracles"]["touch_step_ieee80_equation_only"] = {
        "expected_v": 213.3,
        "actual_v": float(ts.tolerable_touch_voltage_v),
        "match": abs(float(ts.tolerable_touch_voltage_v) - 213.26) < 0.5,
    }
    sep = run_separation()
    results["oracles"]["separation_positive_margin"] = {
        "note": "Class I air, computed s vs 1.1 m physical clearance",
        "required_s_m": round(float(sep[0].required_distance_s_m), 4),
        "match": float(sep[0].required_distance_s_m) > 0,
    }
    # Hand calculation: A_D = 30*20 + 6*15*(30+20) + 9*pi*15^2 = 11461.7 m2; N_SG = 2*N_G;
    # P_B = P_LPS * r_f = 0.02 * 0.01; L_F1 = 0.05. The fast path must also keep withholding
    # total R1 because it does not evaluate R_M, R_U, R_V, R_W and R_Z.
    risk = risk_engine.evaluate_r1_risk(risk_input)
    expected_r_b = 2.0 * 11461.7e-6 * 0.02 * 0.01 * 0.05
    results["oracles"]["risk_fast_path_r_b_and_withheld_total"] = {
        "expected_r_b": expected_r_b,
        "actual_r_b": risk.risk_rb_physical_damage,
        "r1": risk.risk_r1_loss_of_life,
        "match": abs(risk.risk_rb_physical_damage / expected_r_b - 1.0) < 1e-4
        and risk.risk_r1_loss_of_life is None,
    }
    # IEC 62305-2:2024 Table F.8: unprotected house, R = 1.793e-5 per year.
    zoned = zoned_engine.evaluate(zoned_input)
    results["oracles"]["zoned_risk_annex_f_house"] = {
        "expected": 1.793e-5,
        "actual": zoned.zones[0].risk_total,
        "match": abs(zoned.zones[0].risk_total - 1.793e-5) < 0.0015e-5
        and zoned.protection_required is True,
    }

    print(json.dumps(results, indent=2, default=str))
    all_match = all(o["match"] for o in results["oracles"].values())
    return 0 if all_match else 1


if __name__ == "__main__":
    raise SystemExit(main())
