"""Regression tests for the R4 kc-provenance and rod-diameter-provenance fixes.

These cover two defects that survived an earlier documentation-only "fix":

M5 - `pv_module.py` fell back to `kc = 0.5` when `down_conductor_count` was omitted and
     described that as "conservative". It is not: kc multiplies the required separation
     distance `s = ki * (kc / km) * l`, so kc = 0.5 under-required s by a factor of two
     against an unknown arrangement (an n = 1 isolated LPS needs kc = 1.0). The fallback is
     now kc = 1.0 (IEC 62305-3:2024 Table 13 fallback, matching
     `SeparationDistanceEngine._resolve_kc`) and the result discloses the assumption.

M7 - `earth_rod_sizing.py` stored one diameter per material that both drove the resistance
     calculation and produced a user-facing claim that a chosen commercial size was an IEC
     minimum. Diameter provenance is split into `standard_min_dia_mm` and `applied_dia_mm`.
     The follow-up source review used IEC 62561-2:2025 HTML available on main at commit
     `2d0454e` to set generic coating criteria; the criteria do not measure or certify an
     individual rod. See the current source-backed assertions in
     `tests/test_earth_pit_and_rod_sizing.py`.
"""

from __future__ import annotations

import pytest
from aegislps_engine.earth_rod_sizing import EarthRodSizingEngine, EarthRodSizingInput
from aegislps_engine.pv_module import PVArraySpecification, PVEngineeringModule

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _pv_kwargs(**overrides):
    base = {
        "tilt_angle_deg": 15.0,
        "panel_count": 24,
        "array_length_m": 12.0,
        "array_width_m": 6.0,
        "separation_to_lps_m": 0.85,
        "lps_class": "I",
        "down_conductor_length_l_m": 15.0,
        "insulation_medium": "air",
    }
    base.update(overrides)
    return base


def _rod_kwargs(**overrides):
    base = {
        "lps_class": "I",
        "soil_resistivity_ohm_m": 120.0,
        "target_resistance_ohm": 10.0,
        "electrode_material": "copper_bonded_steel",
        "rod_length_per_unit_m": 3.0,
        "min_distance_to_building_foundation_m": 1.0,
        "site_boundary_length_m": 40.0,
        "site_boundary_width_m": 25.0,
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# M5 - kc fallback is the most conservative Table 13 value and is disclosed
# ---------------------------------------------------------------------------


def test_m5_default_kc_is_table_13_fallback_of_one():
    """kc = 1.0, not 0.5, when down_conductor_count is omitted."""
    engine = PVEngineeringModule()
    kc, source, warnings = engine._resolve_kc(None)

    assert kc == 1.0
    assert source == "Table 13 fallback (kc=1.0)"
    assert any("down_conductor_count was not given" in w for w in warnings)


@pytest.mark.parametrize(
    ("count", "expected_kc", "expected_source"),
    [
        (1, 1.0, "Table 13 (n=1, isolated LPS)"),
        (2, 0.66, "Table 13 (n=2)"),
        (3, 0.44, "Table 13 (n=3, 3 and more)"),
        (4, 0.44, "Table 13 (n=4, 3 and more)"),
        (12, 0.44, "Table 13 (n=12, 3 and more)"),
    ],
)
def test_m5_explicit_counts_resolve_table_13_exactly(count, expected_kc, expected_source):
    engine = PVEngineeringModule()
    kc, source, warnings = engine._resolve_kc(count)

    assert kc == pytest.approx(expected_kc, abs=1e-12)
    assert source == expected_source
    # only the n = 1 isolated-LPS caveat is a warning
    assert (len(warnings) == 1) if count == 1 else (warnings == [])


def test_m5_required_separation_is_not_under_required_by_default():
    """s = ki * (kc / km) * l with the default kc = 1.0 -> 1.714 m, not 0.857 m."""
    result = PVEngineeringModule().evaluate_pv_installation(PVArraySpecification(**_pv_kwargs()))

    # ki = 0.08 (Class I), kc = 1.0 (fallback), km_air = 1.0, l = 15.0 m
    assert result.required_separation_s_m == pytest.approx(0.08 * (1.0 / 1.0) * 15.0, abs=1e-9)
    assert result.kc_used == 1.0


def test_m5_result_carries_kc_provenance_and_warning():
    result = PVEngineeringModule().evaluate_pv_installation(PVArraySpecification(**_pv_kwargs()))

    assert result.kc_used == 1.0
    assert result.kc_source == "Table 13 fallback (kc=1.0)"
    assert result.warnings
    assert any("kc = 1.00 assumed" in rec for rec in result.engineering_recommendations)


def test_m5_warning_drops_once_count_is_supplied():
    engine = PVEngineeringModule()

    resolved = engine.evaluate_pv_installation(
        PVArraySpecification(**_pv_kwargs(down_conductor_count=4))
    )

    assert resolved.kc_used == 0.44
    assert resolved.kc_source == "Table 13 (n=4, 3 and more)"
    assert resolved.warnings == []
    assert all("kc = 0.44 assumed" not in rec for rec in resolved.engineering_recommendations)


def test_m5_n1_isolated_limitation_is_disclosed():
    engine = PVEngineeringModule()
    _, _, warnings = engine._resolve_kc(1)

    assert any("isolated LPS" in w for w in warnings)


# ---------------------------------------------------------------------------
# M7 - rod diameter provenance is separated from the standard minimum
# ---------------------------------------------------------------------------


def test_m7_no_material_claims_a_verified_standard_minimum():
    """D-017: minima are now sourced from IEC 62305-3:2024 Table 8 (bundled),
    NEVER from the unbundled IEC 62561-2 Table 1 (original assertion that all
    minima must be None is retained in DEFECT_REGISTER D-017 — it predated the
    Table 8 sourcing)."""
    expected = {
        "copper_bonded_steel": 14.0,  # copper-coated steel
        "solid_copper": 15.0,
        "galvanized_steel": 14.0,
        "stainless_steel": 15.0,
    }
    for material, spec in EarthRodSizingEngine.IEC_62561_2_SPECS.items():
        assert spec["standard_min_dia_mm"] == expected[material], material
        assert spec["applied_dia_mm"] >= expected[material], material


def test_m7_note_reports_applied_diameter_without_conformance_claim():
    result = EarthRodSizingEngine().size_earth_rod_system(EarthRodSizingInput(**_rod_kwargs()))

    joined = "\n".join(result.material_compliance_notes)
    assert "Conforms to IEC 62561-2" not in joined
    assert "IEC 62561-2 Table 1" not in joined
    assert "Applied rod diameter: 16.0 mm" in joined
    # D-017: conformance now cites the sourced Table 8 minimum instead of
    # the pre-fix "not verified in this build" (original in DEFECT_REGISTER).
    assert "IEC 62305-3:2024 Table 8 minimum of 14.0 mm" in joined


def test_m7_applied_diameter_and_resistance_are_unchanged():
    """Splitting the fields must not move any numeric result."""
    result = EarthRodSizingEngine().size_earth_rod_system(EarthRodSizingInput(**_rod_kwargs()))

    assert result.nominal_diameter_mm == 16.0
    # D-017: scoped to the user-supplied target (original retained in register).
    assert result.status == "TARGET_RESISTANCE_MET_VS_USER_TARGET"


def test_m7_note_flags_applied_below_a_verified_minimum(monkeypatch):
    """If a verified Table 8 minimum is raised, a too-small rod is flagged."""
    specs = EarthRodSizingEngine.IEC_62561_2_SPECS
    monkeypatch.setitem(
        specs, "copper_bonded_steel", {**specs["copper_bonded_steel"], "standard_min_dia_mm": 25.0}
    )

    result = EarthRodSizingEngine().size_earth_rod_system(EarthRodSizingInput(**_rod_kwargs()))

    assert any(
        "BELOW the IEC 62305-3:2024 Table 8 minimum" in n for n in result.material_compliance_notes
    )


def test_m7_note_confirms_compliance_when_applied_meets_minimum(monkeypatch):
    specs = EarthRodSizingEngine.IEC_62561_2_SPECS
    monkeypatch.setitem(
        specs, "copper_bonded_steel", {**specs["copper_bonded_steel"], "standard_min_dia_mm": 14.2}
    )

    result = EarthRodSizingEngine().size_earth_rod_system(EarthRodSizingInput(**_rod_kwargs()))

    assert any(
        "not less than the IEC 62305-3:2024 Table 8 minimum" in n
        for n in result.material_compliance_notes
    )
