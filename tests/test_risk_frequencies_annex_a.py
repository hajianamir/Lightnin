"""Independent equation tests for supported IEC 62305-2:2024 Annex A frequencies."""

import math

import pytest
from aegislps_engine.risk_frequencies import (
    annual_events_near_line,
    annual_events_near_structure,
    annual_events_to_line,
    annual_events_to_structure,
    frequency_of_damage_components,
    frequency_of_damage_is_tolerable,
    line_installation_factor,
    near_line_collection_area_m2,
    near_structure_collection_area_m2,
    structure_collection_area_m2,
)


def test_clause_9_table_4_frequency_components_use_explicit_inputs():
    result = frequency_of_damage_components(
        n_d=2.0,
        n_m=3.0,
        n_l=5.0,
        n_dj=7.0,
        n_i=11.0,
        p_c=0.1,
        p_m=0.2,
        p_w=0.3,
        p_z=0.4,
        p_e=0.5,
    )
    assert result == pytest.approx({"f_c": 0.1, "f_m": 0.3, "f_w": 1.8, "f_z": 2.2, "f_total": 4.4})


def test_clause_9_comparison_uses_explicit_tolerable_frequency():
    assert frequency_of_damage_is_tolerable(0.1, 0.1)
    assert not frequency_of_damage_is_tolerable(0.1000001, 0.1)
    with pytest.raises(ValueError):
        frequency_of_damage_is_tolerable(0.1, 0.0)


def test_clause_9_components_reject_invalid_events_and_probabilities():
    inputs = {
        "n_d": 1.0,
        "n_m": 1.0,
        "n_l": 1.0,
        "n_dj": 1.0,
        "n_i": 1.0,
        "p_c": 0.5,
        "p_m": 0.5,
        "p_w": 0.5,
        "p_z": 0.5,
        "p_e": 0.5,
    }
    for field, invalid in (("n_dj", -1.0), ("p_w", 1.01), ("p_e", float("nan")), ("p_c", True)):
        with pytest.raises(ValueError):
            frequency_of_damage_components(**{**inputs, field: invalid})


def test_structure_collection_area_eq_a3_and_frequency_eq_a5():
    ad = structure_collection_area_m2(40.0, 25.0, 15.0)
    assert ad == pytest.approx(13211.7251, rel=1e-8)
    assert annual_events_to_structure(5.0, ad, 1.0) == pytest.approx(0.0660586256)
    assert annual_events_to_structure(5.0, ad, 0.5) == pytest.approx(0.0330293128)


@pytest.mark.parametrize(
    ("length", "width", "uw", "expected"),
    [
        (40.0, 25.0, 2.5, 2 * (350 / 2.5) * (40 + 25) + math.pi * (350 / 2.5) ** 2),
        (10.0, 10.0, 1.0, 2 * 350 * 20 + math.pi * 350**2),
    ],
)
def test_near_structure_area_eq_a8(length, width, uw, expected):
    assert near_structure_collection_area_m2(length, width, uw) == pytest.approx(expected)


def test_near_structure_frequency_eq_a7_uses_one_over_k():
    am = near_structure_collection_area_m2(40.0, 25.0, 2.5)
    assert annual_events_near_structure(5.0, am, 2.0) == pytest.approx(am * 2.5e-6)


def test_to_line_frequency_eq_a9_and_collection_area_eq_a10():
    # A_L=40*1000 m²; factors are independent and explicit.
    assert annual_events_to_line(5.0, 40000.0, 0.3, 0.2, 0.5) == pytest.approx(0.006)


def test_line_installation_factor_table_a2():
    assert line_installation_factor("aerial") == 1.0
    assert line_installation_factor("buried") == 0.3
    assert line_installation_factor("buried_meshed_earth") == 0.01
    with pytest.raises(ValueError, match="Unsupported line routing"):
        line_installation_factor("unknown")
    with pytest.raises(ValueError, match="Unsupported line routing"):
        line_installation_factor([])


def test_near_line_area_and_frequency_eqs_a11_a12():
    ai = near_line_collection_area_m2(1000.0, 2.5)
    ri = 2000.0 / 2.5**1.8
    assert ai == pytest.approx(2 * ri * 1000.0)
    # k=2, buried routing, separated-winding HV/LV transformer, suburban.
    assert annual_events_near_line(5.0, ai, 2.0, 0.3, 0.2, 0.5) == pytest.approx(
        (5.0 / 2.0) * ai * 0.3 * 0.2 * 0.5e-6
    )


@pytest.mark.parametrize(
    "call",
    [
        lambda: structure_collection_area_m2(0, 1, 1),
        lambda: structure_collection_area_m2(1, float("inf"), 1),
        lambda: annual_events_to_structure(1, 1, float("nan")),
        lambda: near_structure_collection_area_m2(1, 1, 0),
        lambda: annual_events_near_structure(1, 1, -2),
        lambda: annual_events_to_line(1, 1, 1, 1, 0),
        lambda: near_line_collection_area_m2(1, float("inf")),
        lambda: annual_events_near_line(1, 1, True, 1, 1, 1),
    ],
)
def test_frequency_equations_reject_invalid_numeric_inputs(call):
    with pytest.raises(ValueError):
        call()
