"""Independent IEC 62305-2:2024 Annex A.4 line-collection-area tests.

Reference: docs/62305-2-2024.md Clause A.4, Eq. (A.9)/(A.10), Tables A.2–A.4.
A_L = 40 L_L, modified by C_I, C_T, and C_E; buried high-resistivity lines use
A_L = 0.6 sqrt(rho) L_L (Clause A.4 NOTE 3).
"""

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
        environmental_cd=1.0,
        lps_class="III",
        loss_category="normal",
        has_coordinated_spd=True,
        has_tws_early_warning=False,
        incoming_lines=lines,
        fire_risk_rf=0.01,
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
    line = IncomingServiceLine(
        id="buried-1", service_type="buried_power", line_length_m=100.0
    )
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
    line = IncomingServiceLine(
        id="telecom-unknown", service_type="telecom", line_length_m=100.0
    )
    assert line.collection_area_m2() == pytest.approx(4000.0)
    notes = " ".join(line.calculation_notes())
    assert "assumed aerial C_I=1.0" in notes
    assert "assumed rural factor 1.0" in notes
    assert "C_T omitted; assumed 1.0" in notes


def test_multiple_service_lines_sum_independent_effective_collection_areas():
    lines = [
        IncomingServiceLine(
            id="aerial", service_type="aerial_power", line_length_m=100.0
        ),
        IncomingServiceLine(
            id="buried", service_type="buried_power", line_length_m=100.0
        ),
    ]
    result = ComprehensiveRisk2024Engine().evaluate_risk(_risk_input(lines))
    assert result.collection_area_al_services_m2 == pytest.approx(5200.0, abs=0.05)
    assert result.annual_strikes_nl_services == pytest.approx(
        2.5 * 5200.0e-6, rel=1e-15
    )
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
