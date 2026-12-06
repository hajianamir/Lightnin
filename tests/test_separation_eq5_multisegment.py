"""IEC 62305-3:2024 Clause 6.3.1 Eq. (5) multi-segment + NOTE 1 exemption.

Primary source: docs/62305-3-2024.md, Clause 6.3.1:
    s = (k_i / k_m) x (k_c1*l_1 + k_c2*l_2 + ... + k_cn*l_n)        (5)
    NOTE 1 "The length, l, along the air termination can be disregarded in
    structures with continuous metal roof acting as a natural air-termination
    system."
Eq. (6) (Clause 6.3.2) must remain the behaviour when no segments are supplied.
"""

import math

import pytest

from aegislps_domain.models import Building, Project, SeparationPoint
from aegislps_engine.separation import SeparationDistanceEngine


@pytest.fixture()
def building():
    return Building(
        length_m=20.0, width_m=10.0, height_m=15.0, roof_type="flat"
    )


def _project(
    building,
    lps_class="I",
    segments=None,
    n=4,
    within2=True,
    continuous_metal_roof_natural_air_termination=False,
    bonding_network_installed=False,
):
    project = Project(
        name="eq5",
        lps_class=lps_class,
        building=building,
        down_conductor_count=n,
        earth_resistances_within_factor_2=within2,
        bonding_network_iec_62305_4_5_3_installed=bonding_network_installed,
    )
    project.nodes = []  # route comes from segments / explicit length only
    project.separation_points = [
        SeparationPoint(
            name="point",
            x=1.0,
            y=1.0,
            z=8.0,
            associated_node_id="n1",
            insulation_medium="air",
            physical_distance_m=0.5,
            route_length_to_bonding_m=None if segments else 10.0,
            segments=segments,
            continuous_metal_roof_natural_air_termination=(
                continuous_metal_roof_natural_air_termination
            ),
        )
    ]
    return project


def _one(project):
    results = SeparationDistanceEngine().calculate_project(project)
    assert len(results) == 1
    return results[0]


# ---------------------------------------------------------------- Eq. (5) core
def test_eq5_matches_closed_form(building):
    # s = (ki/km) * (0.44*4 + 0.66*6) = 0.08 * 5.72
    res = _one(
        _project(
            building,
            segments=[
                {"length_m": 4.0, "kc": 0.44},
                {"length_m": 6.0, "kc": 0.66},
            ],
            continuous_metal_roof_natural_air_termination=True,
        )
    )
    assert res.required_distance_s_m == pytest.approx(0.08 * 5.72, abs=1e-12)
    assert res.ki_used == pytest.approx(0.08)
    assert res.km_used == pytest.approx(1.0)
    assert res.length_l_m == pytest.approx(10.0)


def test_eq5_is_equation6_for_single_segment(building):
    seg = _one(_project(building, segments=[{"length_m": 12.0, "kc": 0.44}]))
    eq6 = _one(_project(building))
    # Eq. (6) uses project kc (n=4, within factor 2 -> 0.44) and l = 10 m.
    assert eq6.required_distance_s_m == pytest.approx(0.08 * 0.44 * 10.0, abs=1e-12)
    assert seg.required_distance_s_m == pytest.approx(0.08 * 0.44 * 12.0, abs=1e-12)


@pytest.mark.parametrize("lps_class,ki", [("I", 0.08), ("II", 0.06), ("III", 0.04), ("IV", 0.04)])
def test_eq5_scales_with_lps_class(building, lps_class, ki):
    res = _one(
        _project(
            building,
            lps_class=lps_class,
            segments=[{"length_m": 4.0, "kc": 0.44}, {"length_m": 6.0, "kc": 0.66}],
        )
    )
    assert res.required_distance_s_m == pytest.approx(ki * 5.72, abs=1e-12)


@pytest.mark.parametrize("medium,km", [("air", 1.0), ("solid", 0.5), ("insulating_standoff", 0.7)])
def test_eq5_scales_with_insulation(building, medium, km):
    project = _project(
        building, segments=[{"length_m": 4.0, "kc": 0.44}, {"length_m": 6.0, "kc": 0.66}]
    )
    project.separation_points[0].insulation_medium = medium
    res = _one(project)
    assert res.required_distance_s_m == pytest.approx((0.08 / km) * 5.72, abs=1e-12)


def test_eq5_additive_in_segments(building):
    a = _one(_project(building, segments=[{"length_m": 4.0, "kc": 0.44}]))
    b = _one(_project(building, segments=[{"length_m": 7.0, "kc": 0.66}]))
    both = _one(
        _project(building, segments=[{"length_m": 4.0, "kc": 0.44}, {"length_m": 7.0, "kc": 0.66}])
    )
    assert both.required_distance_s_m == pytest.approx(
        a.required_distance_s_m + b.required_distance_s_m, abs=1e-12
    )


def test_eq5_trace_names_equation_5(building):
    res = _one(
        _project(building, segments=[{"length_m": 4.0, "kc": 0.44}, {"length_m": 6.0, "kc": 0.66}])
    )
    assert "Eq. (5)" in res.formula_trace
    assert "SUM(kc_n * l_n)" in res.formula_trace
    assert "Eq. (6)" not in res.formula_trace


# ------------------------------------------------------- NOTE 1 roof exemption
def test_note1_air_termination_segment_disregarded(building):
    res = _one(
        _project(
            building,
            segments=[
                {"length_m": 5.0, "kc": 0.44, "along_air_termination": True},
                {"length_m": 6.0, "kc": 0.66},
            ],
            continuous_metal_roof_natural_air_termination=True,
        )
    )
    assert res.required_distance_s_m == pytest.approx(0.08 * 0.66 * 6.0, abs=1e-12)
    assert res.status.value == "WARNING"
    assert "NOTE 1" in res.formula_trace
    assert "disregarded" in res.formula_trace


def test_note1_is_a_strict_reduction(building):
    with_roof = _one(
        _project(
            building,
            segments=[
                {"length_m": 5.0, "kc": 0.44, "along_air_termination": True},
                {"length_m": 6.0, "kc": 0.66},
            ],
            continuous_metal_roof_natural_air_termination=True,
        )
    )
    without = _one(
        _project(building, segments=[{"length_m": 5.0, "kc": 0.44}, {"length_m": 6.0, "kc": 0.66}])
    )
    assert with_roof.required_distance_s_m < without.required_distance_s_m


def test_note1_false_flag_is_kept(building):
    res = _one(
        _project(
            building,
            segments=[
                {"length_m": 5.0, "kc": 0.44, "along_air_termination": False},
                {"length_m": 6.0, "kc": 0.66},
            ],
            continuous_metal_roof_natural_air_termination=False,
        )
    )
    assert res.required_distance_s_m == pytest.approx(0.08 * (0.44 * 5 + 0.66 * 6), abs=1e-12)
    assert res.status.value == "CALCULATED"


def test_note1_all_segments_excluded_raises(building):
    project = _project(
        building,
        segments=[{"length_m": 5.0, "kc": 0.44, "along_air_termination": True}],
        continuous_metal_roof_natural_air_termination=True,
    )
    with pytest.raises(ValueError, match="all segments are along the air termination"):
        SeparationDistanceEngine().calculate_project(project)


# ------------------------------------------------------- kc fallback / warnings
def test_segment_without_kc_uses_project_kc_and_warns(building):
    res = _one(_project(building, segments=[{"length_m": 4.0}, {"length_m": 6.0}]))
    assert res.required_distance_s_m == pytest.approx(0.08 * 0.44 * 10.0, abs=1e-12)
    assert res.status.value == "WARNING"
    assert "no kc" in res.formula_trace


def test_mixed_segment_kc_and_fallback(building):
    res = _one(_project(building, segments=[{"length_m": 4.0, "kc": 0.66}, {"length_m": 6.0}]))
    assert res.required_distance_s_m == pytest.approx(0.08 * (0.66 * 4 + 0.44 * 6), abs=1e-12)


# --------------------------------------------------- bonded-network exemption

def test_explicit_iec_62305_4_bonding_network_removes_separation_requirement(building):
    res = _one(
        _project(
            building,
            segments=[{"length_m": 12.0, "kc": 0.44}],
            bonding_network_installed=True,
        )
    )
    assert res.required_distance_s_m == 0.0
    assert res.pass_compliance is True
    assert res.safety_margin_m == pytest.approx(0.5)
    assert res.length_l_m == 0.0
    assert res.ki_used is None
    assert res.kc_used is None
    assert res.km_used is None
    assert res.status.value == "WARNING"
    assert "IEC 62305-4:2024 Clause 5.3 bonding network is installed" in res.formula_trace
    assert "not independently verified" in res.formula_trace


def test_bonded_network_attestation_overrides_segment_note1_without_geometry_inference(building):
    res = _one(
        _project(
            building,
            segments=[{"length_m": 5.0, "along_air_termination": False}],
            bonding_network_installed=True,
        )
    )
    assert res.required_distance_s_m == 0.0
    assert "bonding-network case applied" in res.formula_trace
    assert "NOTE 1" not in res.formula_trace


def test_bonded_network_attestation_is_strict_boolean(building):
    with pytest.raises(ValueError, match="must be a boolean attestation"):
        _project(building, bonding_network_installed="installed")


def test_engine_revalidates_bonded_network_attestation_after_model_bypass(building):
    project = _project(building)
    object.__setattr__(project, "bonding_network_iec_62305_4_5_3_installed", "yes")
    with pytest.raises(ValueError, match="must be a boolean attestation"):
        SeparationDistanceEngine().calculate_project(project)


def test_engine_revalidates_roof_attestation_after_model_bypass(building):
    project = _project(building, segments=[{"length_m": 4.0}])
    object.__setattr__(
        project.separation_points[0],
        "continuous_metal_roof_natural_air_termination",
        "yes",
    )
    with pytest.raises(ValueError, match="must be a boolean attestation"):
        SeparationDistanceEngine().calculate_project(project)


# ------------------------------------------------------------- input validation
@pytest.mark.parametrize("bad", [0.0, -1.0, float("nan"), float("inf"), True, "4", None])
def test_invalid_segment_length_raises_at_domain_boundary(building, bad):
    with pytest.raises(ValueError, match="length_m"):
        _project(building, segments=[{"length_m": bad, "kc": 0.44}])


@pytest.mark.parametrize("bad", [0.0, -0.5, float("nan"), True, "0.44"])
def test_invalid_segment_kc_raises_at_domain_boundary(building, bad):
    with pytest.raises(ValueError, match="kc"):
        _project(building, segments=[{"length_m": 4.0, "kc": bad}])


@pytest.mark.parametrize("bad", [0, 1, "true", None])
def test_air_termination_flag_requires_a_boolean(building, bad):
    with pytest.raises(ValueError, match="along_air_termination must be a boolean"):
        _project(building, segments=[{"length_m": 4.0, "along_air_termination": bad}])


def test_non_object_segment_rejected_at_model_layer(building):
    """Layer 1: pydantic refuses a non-dict segment when the point is built."""
    with pytest.raises(Exception, match="valid dictionary"):
        _project(building, segments=["nope"])


def test_non_model_segment_rejected_at_engine_layer(building):
    """The engine rechecks nested-model identity when Pydantic is bypassed."""
    project = _project(building, segments=None)
    object.__setattr__(project.separation_points[0], "segments", ["nope"])
    with pytest.raises(ValueError, match="expected a validated SeparationRouteSegment"):
        SeparationDistanceEngine().calculate_project(project)


def test_note1_exemption_rejected_without_explicit_roof_attestation(building):
    with pytest.raises(ValueError, match="continuous_metal_roof_natural_air_termination=True"):
        _project(
            building,
            segments=[{"length_m": 5.0, "along_air_termination": True}],
        )


def test_roof_attestation_must_be_boolean(building):
    with pytest.raises(ValueError, match="must be a boolean attestation"):
        _project(
            building,
            segments=[{"length_m": 5.0, "along_air_termination": True}],
            continuous_metal_roof_natural_air_termination="yes",
        )


# --------------------------------------------- regression: Eq. (6) unaffected
def test_empty_segment_list_falls_back_to_eq6(building):
    res = _one(_project(building, segments=[]))
    assert res.required_distance_s_m == pytest.approx(0.08 * 0.44 * 10.0, abs=1e-12)
    assert "Eq. (6)" in res.formula_trace


def test_none_segments_falls_back_to_eq6(building):
    res = _one(_project(building, segments=None))
    assert "Eq. (6)" in res.formula_trace


def test_eq6_kc_fallback_still_warns(building):
    res = _one(_project(building, segments=None, within2=None))
    assert res.kc_used == pytest.approx(1.0)
    assert res.status.value == "WARNING"
