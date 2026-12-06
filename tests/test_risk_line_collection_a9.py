"""Independent IEC 62305-2:2024 Annex A.4 line-collection-area tests.

Reference: docs/62305-2-2024.md Clause A.4, Eq. (A.9)/(A.10), Tables A.2–A.4.
A_L = 40 L_L, modified by C_I, C_T, and C_E; buried high-resistivity lines use
A_L = 0.6 sqrt(rho) L_L (Clause A.4 NOTE 3).
"""

import math

import pytest
from aegislps_engine.comprehensive_risk import (
    ComprehensiveRisk2024Engine,
    ComprehensiveRiskInput,
    IncomingServiceLine,
)
from pydantic import ValidationError


def _risk_input(lines):
    return ComprehensiveRiskInput(
        structure_length_m=30.0,
        structure_width_m=20.0,
        structure_height_m=10.0,
        ng_flashes_per_km2_year=2.5,
        ng_to_nsg_factor=1.0,  # hold density conversion constant while testing Annex A line-area factors
        environmental_cd=1.0,
        lps_class="III",
        loss_category="normal",
        has_coordinated_spd=True,
        has_tws_early_warning=False,
        incoming_lines=lines,
        fire_risk_rf=0.01,
    )


def test_annex_a1_default_density_conversion_matches_independent_oracle():
    """Annex A.1 defines N_SG=k*N_G and permits k=2 when the provider has no value."""
    default_kwargs = _risk_input([]).model_dump()
    default_kwargs.pop("ng_to_nsg_factor")
    inp = ComprehensiveRiskInput(**default_kwargs)
    assert inp.ng_to_nsg_factor == 2.0
    result = ComprehensiveRisk2024Engine().evaluate_risk(inp)

    # Independent rectangular-area arithmetic: 30*20 + 6*10*(30+20) + 9*pi*10^2.
    # Keep the oracle independent from the implementation's NumPy expression.
    ad = 30.0 * 20.0 + 6.0 * 10.0 * (30.0 + 20.0) + 9.0 * math.pi * 10.0**2
    nsg = 2.0 * 2.5
    assert result.nsg_strike_points_per_km2_year == pytest.approx(nsg, rel=0, abs=0)
    assert result.annual_strikes_nd_direct == pytest.approx(nsg * ad * 1e-6, rel=1e-14)


def test_explicit_provider_density_conversion_factor_is_used_for_service_events():
    line = IncomingServiceLine(id="aerial", service_type="aerial_power", line_length_m=100.0)
    inp = _risk_input([line])
    inp.ng_to_nsg_factor = 1.7
    result = ComprehensiveRisk2024Engine().evaluate_risk(inp)
    # Independent Annex A formula: A_L=40*L_L*C_I*C_T*C_E=4,000 m²; N_L=N_SG*A_L*10^-6.
    assert result.nsg_strike_points_per_km2_year == pytest.approx(4.25)
    assert result.annual_strikes_nl_services == pytest.approx(4.25 * 4000.0e-6, rel=1e-14)


def test_annex_a3_a5_and_a8_a7_near_structure_frequency_are_exposed_when_uw_is_given():
    # Annex A.8: r_M=350/U_w; A_M=2*r_M*(L+W)+pi*r_M^2.
    # Annex A.7: N_M=(1/k)*N_SG*A_M*1e-6.
    kwargs = _risk_input([]).model_dump()
    kwargs["ng_to_nsg_factor"] = 2.0
    kwargs["structure_equipment_uw_kv"] = 2.5
    result = ComprehensiveRisk2024Engine().evaluate_risk(ComprehensiveRiskInput(**kwargs))
    r_m = 350.0 / 2.5
    am = 2.0 * r_m * (30.0 + 20.0) + math.pi * r_m**2
    assert result.annual_strikes_nm_near_structure == pytest.approx(
        (1.0 / 2.0) * 5.0 * am * 1e-6, rel=1e-14
    )


def test_annex_a3_note3_near_structure_environment_factor_is_explicit():
    kwargs = _risk_input([]).model_dump()
    kwargs["ng_to_nsg_factor"] = 2.0
    kwargs["structure_equipment_uw_kv"] = 2.5
    kwargs["near_structure_environment_factor_ce"] = 0.5
    result_with_ce = ComprehensiveRisk2024Engine().evaluate_risk(ComprehensiveRiskInput(**kwargs))
    kwargs["near_structure_environment_factor_ce"] = None
    result_without_ce = ComprehensiveRisk2024Engine().evaluate_risk(
        ComprehensiveRiskInput(**kwargs)
    )
    assert result_with_ce.annual_strikes_nm_near_structure == pytest.approx(
        0.5 * result_without_ce.annual_strikes_nm_near_structure
    )


def test_annex_a5_a12_a11_near_line_frequency_is_reported_per_section():
    line = IncomingServiceLine(
        id="near-aerial",
        service_type="aerial_power",
        line_length_m=1000.0,
        equipment_uw_kv=2.5,
    )
    inp = _risk_input([line])
    inp.ng_to_nsg_factor = 2.0
    result = ComprehensiveRisk2024Engine().evaluate_risk(inp)
    r_i = 2000.0 / 2.5**1.8
    ai = 2.0 * r_i * 1000.0
    assert len(result.annual_strikes_ni_near_services) == 1
    frequency = result.annual_strikes_ni_near_services[0]
    assert frequency.section_index == 0
    assert frequency.line_id == "near-aerial"
    assert frequency.collection_area_ai_m2 == pytest.approx(ai, rel=1e-14)
    assert frequency.annual_events_ni == pytest.approx((1.0 / 2.0) * 5.0 * ai * 1e-6)


def test_near_event_rates_are_not_fabricated_without_impulse_voltage_inputs():
    line = IncomingServiceLine(id="missing-uw", service_type="aerial_power")
    result = ComprehensiveRisk2024Engine().evaluate_risk(_risk_input([line]))
    assert result.annual_strikes_nm_near_structure is None
    assert result.annual_strikes_ni_near_services == []
    assert any("N_M is not calculated" in note for note in result.calculation_notes)
    assert any(
        "N_I is not calculated for line missing-uw" in note for note in result.calculation_notes
    )


def test_near_line_impulse_voltage_must_be_finite_and_positive():
    for bad_uw in (0.0, -1.0, float("nan"), float("inf"), True):
        with pytest.raises(ValidationError):
            IncomingServiceLine(
                id="bad-uw",
                service_type="aerial_power",
                equipment_uw_kv=bad_uw,
            )


def test_annex_a10_aerial_collection_area_and_a9_factors():
    line = IncomingServiceLine(
        id="aerial-1",
        service_type="aerial_power",
        line_length_m=100.0,
        line_type_factor_ct=0.2,
        environmental_factor_ce=0.5,
    )
    # A_L = 40 * 100 * C_I(1) * C_T(0.2) * C_E(0.5) = 400 m².
    assert line.collection_area_m2() == pytest.approx(400.0, rel=1e-15)
    result = ComprehensiveRisk2024Engine().evaluate_risk(_risk_input([line]))
    assert result.collection_area_al_services_m2 == pytest.approx(400.0, abs=0.05)
    # N_L = N_SG * A_L * 1e-6; environmental_cd is not C_E.
    assert result.annual_strikes_nl_services == pytest.approx(2.5 * 400.0e-6, rel=1e-15)


def test_annex_a2_buried_installation_factor():
    line = IncomingServiceLine(id="buried-1", service_type="buried_power", line_length_m=100.0)
    # Table A.2 buried C_I = 0.3 at its stated 400 ohm.m basis.
    assert line.collection_area_m2() == pytest.approx(40.0 * 100.0 * 0.3)
    assert any("rho=400 ohm.m" in note for note in line.calculation_notes())


def test_annex_a4_high_resistivity_buried_line_area():
    line = IncomingServiceLine(
        id="buried-high-rho",
        service_type="buried_power",
        line_length_m=100.0,
        soil_resistivity_ohm_m=900.0,
    )
    # NOTE 3: A_L = 0.6 * sqrt(900) * 100 = 1,800 m².
    assert line.collection_area_m2() == pytest.approx(1800.0, rel=1e-15)
    assert not any("rho=400" in note for note in line.calculation_notes())


def test_annex_a2_buried_cable_within_meshed_earth_factor():
    line = IncomingServiceLine(
        id="meshed",
        service_type="buried_power",
        line_length_m=100.0,
        routing_type="buried_meshed_earth",
    )
    # Table A.2 C_I=0.01 for buried cables entirely within meshed earthing.
    assert line.collection_area_m2() == pytest.approx(40.0)


def test_annex_a3_and_a4_factor_application():
    line = IncomingServiceLine(
        id="urban-hv",
        service_type="aerial_power",
        line_length_m=100.0,
        line_type_factor_ct=0.2,
        environmental_factor_ce=0.01,
    )
    # A_L = 40 * 100 * 1 * 0.2 * 0.01 = 8 m².
    assert line.collection_area_m2() == pytest.approx(8.0, rel=1e-15)


def test_telecom_unknown_routing_uses_maximum_ci_and_discloses_assumption():
    line = IncomingServiceLine(id="telecom-unknown", service_type="telecom", line_length_m=100.0)
    assert line.collection_area_m2() == pytest.approx(4000.0)
    notes = " ".join(line.calculation_notes())
    assert "assumed aerial C_I=1.0" in notes
    assert "assumed rural factor 1.0" in notes
    assert "C_T omitted; assumed 1.0" in notes


def test_multiple_service_lines_sum_independent_effective_collection_areas():
    lines = [
        IncomingServiceLine(id="aerial", service_type="aerial_power", line_length_m=100.0),
        IncomingServiceLine(id="buried", service_type="buried_power", line_length_m=100.0),
    ]
    result = ComprehensiveRisk2024Engine().evaluate_risk(_risk_input(lines))
    assert result.collection_area_al_services_m2 == pytest.approx(5200.0, abs=0.05)
    assert result.annual_strikes_nl_services == pytest.approx(2.5 * 5200.0e-6, rel=1e-15)
    assert len(result.calculation_notes) >= 4


@pytest.mark.parametrize(
    "kwargs",
    [
        {"line_type_factor_ct": True},
        {"line_type_factor_ct": 0.5},
        {"environmental_factor_ce": False},
        {"environmental_factor_ce": 0.25},
        {"routing_type": "underground"},
        {"routing_type": "buried", "soil_resistivity_ohm_m": 0.0},
        {"routing_type": "aerial", "soil_resistivity_ohm_m": 100.0},
    ],
)
def test_invalid_annex_a_line_factor_inputs_fail_closed(kwargs):
    with pytest.raises(ValidationError):
        IncomingServiceLine(**kwargs)


def test_api_accepts_annex_a_line_factor_inputs_and_returns_disclosure():
    from aegislps_api.main import app
    from fastapi.testclient import TestClient

    client = TestClient(app)
    payload = _risk_input(
        [
            IncomingServiceLine(
                id="api-buried",
                service_type="buried_power",
                line_length_m=100.0,
                soil_resistivity_ohm_m=900.0,
                line_type_factor_ct=1.0,
                environmental_factor_ce=0.5,
            )
        ]
    ).model_dump(mode="json")
    response = client.post("/api/v1/calculations/comprehensive-risk-2024", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["collection_area_al_services_m2"] == pytest.approx(900.0, abs=0.05)
    assert body["annual_strikes_nl_services"] == pytest.approx(2.5 * 900.0e-6)
    assert any("P_am=1.0" in note for note in body["calculation_notes"])
    assert any("P_TWS=1.0" in note for note in body["calculation_notes"])
    # LPS Class III gives P_LPS=0.1, with concrete r_t=0.01 and P_am=P_TWS=1.
    assert body["p_at_touch_step"] == pytest.approx(1e-3, rel=1e-15)
