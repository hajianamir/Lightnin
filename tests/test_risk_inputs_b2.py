import math

import pytest
from aegislps_api.main import app
from aegislps_engine.comprehensive_risk import (
    ComprehensiveRisk2024Engine,
    ComprehensiveRiskInput,
    IncomingServiceLine,
)
from aegislps_engine.risk import RiskAssessmentInput, RiskManagementEngine
from fastapi.testclient import TestClient

client = TestClient(app)


def _valid_risk_kwargs() -> dict:
    return {
        "structure_length_m": 30.0,
        "structure_width_m": 20.0,
        "structure_height_m": 15.0,
        "ng_flashes_per_km2_year": 2.5,
        "environmental_cd": 1.0,
        "lps_class": "I",
        "loss_category": "normal",
        "fire_risk_rf": 0.01,
        "has_coordinated_spd": True,
    }


def _valid_comp_kwargs() -> dict:
    return {
        "structure_length_m": 40.0,
        "structure_width_m": 25.0,
        "structure_height_m": 15.0,
        "ng_flashes_per_km2_year": 2.5,
        "environmental_cd": 1.0,
        "lps_class": "I",
        "loss_category": "normal",
        "fire_risk_rf": 0.01,
        "has_coordinated_spd": True,
        "has_tws_early_warning": True,
    }


# ---------------------------------------------------------------------------
# Rule A.1 & A.2: RiskAssessmentInput.time_in_structure_hours_per_year
# ---------------------------------------------------------------------------


def test_a1_a2_risk_hours_default_8760_and_range_validation():
    inp_default = RiskAssessmentInput(**_valid_risk_kwargs())
    assert inp_default.time_in_structure_hours_per_year == 8760.0

    eng = RiskManagementEngine()
    res_default = eng.evaluate_r1_risk(inp_default)
    res_explicit = eng.evaluate_r1_risk(
        RiskAssessmentInput(**_valid_risk_kwargs(), time_in_structure_hours_per_year=8760.0)
    )
    assert res_default.risk_r1_loss_of_life == res_explicit.risk_r1_loss_of_life

    # Boundary values 0 and 8760 are valid
    assert (
        RiskAssessmentInput(
            **_valid_risk_kwargs(), time_in_structure_hours_per_year=0.0
        ).time_in_structure_hours_per_year
        == 0.0
    )
    assert (
        RiskAssessmentInput(
            **_valid_risk_kwargs(), time_in_structure_hours_per_year=4380.0
        ).time_in_structure_hours_per_year
        == 4380.0
    )

    # Above 8760 (no silent clamp), negative, non-finite, and bool raise ValueError
    for bad_hours in (
        -0.01,
        -10.0,
        8760.01,
        10000.0,
        float("nan"),
        float("inf"),
        -float("inf"),
        True,
        False,
    ):
        with pytest.raises(ValueError):
            RiskAssessmentInput(**_valid_risk_kwargs(), time_in_structure_hours_per_year=bad_hours)


def test_exposed_person_hours_are_explicit_and_bounded_for_r_ad():
    assert (
        RiskAssessmentInput(**_valid_risk_kwargs()).time_people_exposed_on_structure_hours_per_year
        is None
    )
    assert (
        ComprehensiveRiskInput(
            **_valid_comp_kwargs()
        ).time_people_exposed_on_structure_hours_per_year
        is None
    )
    assert RiskAssessmentInput(**_valid_risk_kwargs()).equipment_exposure_hours_per_year is None
    assert ComprehensiveRiskInput(**_valid_comp_kwargs()).equipment_exposure_hours_per_year is None
    assert RiskAssessmentInput(**_valid_risk_kwargs()).internal_system_c_ld is None
    assert ComprehensiveRiskInput(**_valid_comp_kwargs()).internal_system_c_ld is None
    for value in (0.0, 8760.0):
        assert (
            RiskAssessmentInput(
                **_valid_risk_kwargs(),
                time_people_exposed_on_structure_hours_per_year=value,
            ).time_people_exposed_on_structure_hours_per_year
            == value
        )
        assert (
            ComprehensiveRiskInput(
                **_valid_comp_kwargs(),
                time_people_exposed_on_structure_hours_per_year=value,
            ).time_people_exposed_on_structure_hours_per_year
            == value
        )
        assert (
            RiskAssessmentInput(
                **_valid_risk_kwargs(), equipment_exposure_hours_per_year=value
            ).equipment_exposure_hours_per_year
            == value
        )
        assert (
            ComprehensiveRiskInput(
                **_valid_comp_kwargs(), equipment_exposure_hours_per_year=value
            ).equipment_exposure_hours_per_year
            == value
        )
    for value in (-0.1, 8760.1, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            RiskAssessmentInput(
                **_valid_risk_kwargs(),
                time_people_exposed_on_structure_hours_per_year=value,
            )
        with pytest.raises(ValueError):
            ComprehensiveRiskInput(
                **_valid_comp_kwargs(),
                time_people_exposed_on_structure_hours_per_year=value,
            )
    for value in (-0.1, 1.1, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            RiskAssessmentInput(**_valid_risk_kwargs(), internal_system_c_ld=value)
        with pytest.raises(ValueError):
            ComprehensiveRiskInput(**_valid_comp_kwargs(), internal_system_c_ld=value)
    for value in (-0.1, 8760.1, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            RiskAssessmentInput(**_valid_risk_kwargs(), equipment_exposure_hours_per_year=value)
        with pytest.raises(ValueError):
            ComprehensiveRiskInput(**_valid_comp_kwargs(), equipment_exposure_hours_per_year=value)


# ---------------------------------------------------------------------------
# Rule A.3: RiskAssessmentInput.lps_class required and in {"none","I","II","III","IV"}
# ---------------------------------------------------------------------------


def test_a3_risk_lps_class_required_and_validated():
    missing = _valid_risk_kwargs()
    missing.pop("lps_class")
    with pytest.raises(ValueError):
        RiskAssessmentInput(**missing)

    for valid_cls in ("none", "I", "II", "III", "IV"):
        kw = {**_valid_risk_kwargs(), "lps_class": valid_cls}
        assert RiskAssessmentInput(**kw).lps_class == valid_cls

    for bad_cls in ("unprotected", "V", "i", " I", "", None, 1, True):
        kw = {**_valid_risk_kwargs(), "lps_class": bad_cls}
        with pytest.raises(ValueError):
            RiskAssessmentInput(**kw)


# ---------------------------------------------------------------------------
# Rule A.4: RiskAssessmentInput.has_coordinated_spd required strict bool
# ---------------------------------------------------------------------------


def test_a4_risk_has_coordinated_spd_required_and_strict_bool():
    missing = _valid_risk_kwargs()
    missing.pop("has_coordinated_spd")
    with pytest.raises(ValueError):
        RiskAssessmentInput(**missing)

    for valid_flag in (True, False):
        kw = {**_valid_risk_kwargs(), "has_coordinated_spd": valid_flag}
        assert RiskAssessmentInput(**kw).has_coordinated_spd is valid_flag

    for bad_flag in (1, 0, "true", "false", None):
        kw = {**_valid_risk_kwargs(), "has_coordinated_spd": bad_flag}
        with pytest.raises(ValueError):
            RiskAssessmentInput(**kw)


# ---------------------------------------------------------------------------
# Rule A.5: Required positive finite numeric inputs on RiskAssessmentInput
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "field_name",
    [
        "structure_length_m",
        "structure_width_m",
        "structure_height_m",
        "ng_flashes_per_km2_year",
        "environmental_cd",
    ],
)
def test_a5_risk_positive_numeric_fields_required_and_validated(field_name: str):
    missing = _valid_risk_kwargs()
    missing.pop(field_name)
    with pytest.raises(ValueError):
        RiskAssessmentInput(**missing)

    for bad_val in (
        0.0,
        -1e-6,
        -5.0,
        float("nan"),
        float("inf"),
        -float("inf"),
        True,
        False,
    ):
        kw = {**_valid_risk_kwargs(), field_name: bad_val}
        with pytest.raises(ValueError):
            RiskAssessmentInput(**kw)

    for cd_val in (0.25, 0.5, 1.0, 2.0):
        kw = {**_valid_risk_kwargs(), "environmental_cd": cd_val}
        assert RiskAssessmentInput(**kw).environmental_cd == cd_val


def test_a5_risk_ng_to_nsg_factor_default_and_independent_event_frequency():
    """Annex A.1 conversion k=2 feeds N_D per Eq. (A.5); explicit k remains supported."""
    default_input = RiskAssessmentInput(**_valid_risk_kwargs())
    assert default_input.ng_to_nsg_factor == 2.0

    default_result = RiskManagementEngine().evaluate_r1_risk(default_input)
    area = 30.0 * 20.0 + 6.0 * 15.0 * (30.0 + 20.0) + 9.0 * math.pi * 15.0**2
    expected_nd = 2.0 * 2.5 * area * 1.0e-6
    assert default_result.annual_strikes_nd == pytest.approx(expected_nd, rel=1e-14)

    explicit_input = RiskAssessmentInput(**_valid_risk_kwargs(), ng_to_nsg_factor=1.0)
    explicit_result = RiskManagementEngine().evaluate_r1_risk(explicit_input)
    assert explicit_result.annual_strikes_nd == pytest.approx(expected_nd / 2.0, rel=1e-14)

    for bad_factor in (0.0, -1.0, float("nan"), float("inf"), True, False):
        with pytest.raises(ValueError, match="ng_to_nsg_factor"):
            RiskAssessmentInput(**_valid_risk_kwargs(), ng_to_nsg_factor=bad_factor)


# ---------------------------------------------------------------------------
# Rule A.6: Explicit fire_risk_level or fire_risk_rf required
# ---------------------------------------------------------------------------


def test_a6_risk_requires_explicit_fire_risk_level_or_rf():
    missing = _valid_risk_kwargs()
    missing.pop("fire_risk_rf")
    with pytest.raises(ValueError):
        RiskAssessmentInput(**missing)

    # Explicit fire_risk_level alone passes
    by_level = RiskAssessmentInput(**missing, fire_risk_level="explosion_zone_1_21")
    assert by_level.fire_risk_level == "explosion_zone_1_21"
    assert by_level.fire_risk_rf is None

    # Explicit fire_risk_rf alone passes
    by_rf = RiskAssessmentInput(**missing, fire_risk_rf=0.001)
    assert by_rf.fire_risk_rf == 0.001
    assert by_rf.fire_risk_level is None

    # Conflicting fire_risk_level and fire_risk_rf raises ValueError
    with pytest.raises(ValueError):
        RiskAssessmentInput(**missing, fire_risk_level="fire_low", fire_risk_rf=0.1)


# ---------------------------------------------------------------------------
# Rule B.1: IncomingServiceLine.line_length_m default 1000.0, > 0, no 100m clamp
# ---------------------------------------------------------------------------


def test_b1_incoming_service_line_length_validation_and_unclamped_short_line():
    default_line = IncomingServiceLine()
    assert default_line.line_length_m == 1000.0

    for bad_len in (
        0.0,
        -0.1,
        -100.0,
        float("nan"),
        float("inf"),
        -float("inf"),
        True,
        False,
    ):
        with pytest.raises(ValueError):
            IncomingServiceLine(line_length_m=bad_len)

    eng = ComprehensiveRisk2024Engine()
    res_50m = eng.evaluate_risk(
        ComprehensiveRiskInput(
            **_valid_comp_kwargs(),
            incoming_lines=[IncomingServiceLine(service_type="aerial_power", line_length_m=50.0)],
        )
    )
    res_100m = eng.evaluate_risk(
        ComprehensiveRiskInput(
            **_valid_comp_kwargs(),
            incoming_lines=[IncomingServiceLine(service_type="aerial_power", line_length_m=100.0)],
        )
    )
    assert res_50m.collection_area_al_services_m2 == pytest.approx(2000.0, rel=1e-12)
    assert res_100m.collection_area_al_services_m2 == pytest.approx(4000.0, rel=1e-12)
    assert res_50m.annual_strikes_nl_services == pytest.approx(
        0.5 * res_100m.annual_strikes_nl_services, rel=1e-12
    )


# ---------------------------------------------------------------------------
# Rule B.2: ComprehensiveRiskInput required fields & validators
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "required_field",
    [
        "structure_length_m",
        "structure_width_m",
        "structure_height_m",
        "ng_flashes_per_km2_year",
        "environmental_cd",
        "lps_class",
        "has_coordinated_spd",
        "has_tws_early_warning",
    ],
)
def test_b2_comprehensive_risk_required_fields(required_field: str):
    missing = _valid_comp_kwargs()
    missing.pop(required_field)
    with pytest.raises(ValueError):
        ComprehensiveRiskInput(**missing)


def test_b2_comprehensive_risk_field_validators():
    for field_name in (
        "structure_length_m",
        "structure_width_m",
        "structure_height_m",
        "ng_flashes_per_km2_year",
        "environmental_cd",
    ):
        for bad_val in (0.0, -1.0, float("nan"), float("inf"), True, False):
            with pytest.raises(ValueError):
                ComprehensiveRiskInput(**{**_valid_comp_kwargs(), field_name: bad_val})

    for valid_cls in ("none", "I", "II", "III", "IV"):
        assert (
            ComprehensiveRiskInput(**{**_valid_comp_kwargs(), "lps_class": valid_cls}).lps_class
            == valid_cls
        )

    for bad_cls in ("unprotected", "V", "i", "", None, 1, True):
        with pytest.raises(ValueError):
            ComprehensiveRiskInput(**{**_valid_comp_kwargs(), "lps_class": bad_cls})

    for bool_field in (
        "has_coordinated_spd",
        "has_tws_early_warning",
        "tws_complies_with_iec_62793",
        "tws_protective_actions_activated",
        "tws_lead_time_sufficient",
    ):
        for bad_bool in (1, 0, "true", None):
            with pytest.raises(ValueError):
                ComprehensiveRiskInput(**{**_valid_comp_kwargs(), bool_field: bad_bool})


# ---------------------------------------------------------------------------
# Rule B.3, B.4, B.5: ComprehensiveRiskInput occupancy, fire_risk, standard defaults
# ---------------------------------------------------------------------------


def test_b3_b4_b5_comprehensive_risk_hours_fire_and_standard_defaults():
    inp = ComprehensiveRiskInput(**_valid_comp_kwargs())
    assert inp.time_in_structure_hours_per_year == 8760.0
    assert inp.structure_type == "wood_masonry"
    assert inp.protection_variant == "standard"
    assert inp.provisions == "none"

    assert (
        ComprehensiveRiskInput(
            **_valid_comp_kwargs(), time_in_structure_hours_per_year=0.0
        ).time_in_structure_hours_per_year
        == 0.0
    )

    for bad_hours in (-0.1, 8760.1, 10000.0, float("nan"), float("inf"), True, False):
        with pytest.raises(ValueError):
            ComprehensiveRiskInput(
                **_valid_comp_kwargs(), time_in_structure_hours_per_year=bad_hours
            )

    missing_fire = _valid_comp_kwargs()
    missing_fire.pop("fire_risk_rf")
    with pytest.raises(ValueError):
        ComprehensiveRiskInput(**missing_fire)

    by_level = ComprehensiveRiskInput(**missing_fire, fire_risk_level="fire_high")
    assert by_level.fire_risk_level == "fire_high"
    assert by_level.fire_risk_rf is None


# ---------------------------------------------------------------------------
# HTTP Endpoint Checks (/risk and /comprehensive-risk-2024)
# ---------------------------------------------------------------------------


def test_risk_and_comprehensive_risk_http_endpoints():
    resp_risk_empty = client.post("/api/v1/calculations/risk", json={})
    assert resp_risk_empty.status_code == 422

    resp_comp_empty = client.post("/api/v1/calculations/comprehensive-risk-2024", json={})
    assert resp_comp_empty.status_code == 422

    resp_risk_ok = client.post("/api/v1/calculations/risk", json=_valid_risk_kwargs())
    assert resp_risk_ok.status_code == 200
    risk_body = resp_risk_ok.json()
    # IEC 62305-2:2024 Annex A & Tables B.3-B.6, C.2 (30x20x15, N_G=2.5, k=2, C_D=1):
    # A_D = 11461.7251 m^2, N_SG = k*N_G = 5, N_D = 0.057308625618 /yr,
    # R_B = N_D * 2e-4 * 5e-2 = 5.7308625618e-7.
    assert risk_body["collection_area_ad_m2"] == pytest.approx(11461.7, abs=0.1)
    assert risk_body["annual_strikes_nd"] == pytest.approx(0.057308625618, rel=1e-12)
    assert risk_body["risk_rb_physical_damage"] == pytest.approx(5.7308625618e-7, rel=1e-6)
    # R1 = R_A + R_B + R_C recomputed here independently from IEC 62305-2:2024 formulas:
    #   R_A = N_D * P_AT * L_T, with P_AT = P_LPS(0.02) * P_am(1.0) * r_t(0.01)
    #         * P_TWS(1.0) = 2e-4 (Tables B.1-B.3, Eq. B.2; default concrete surface),
    #         L_T = 1e-2 * t_z/8760 (Table C.2; t_z = 8760 -> 1e-2)
    #   R_B = N_D * P_B * L_F1, with P_B = P_S*P_LPS*r_p*r_f = 1*0.02*1*0.01 = 2e-4,
    #         L_F1 = 5e-2 (Table C.2 normal), t_z/8760 = 1
    #   R_C1 additionally requires P_e from explicit equipment-exposure hours (Annex B.12).
    #         Without that input the API must return null, not assume P_e=1.
    _nd = risk_body["annual_strikes_nd"]
    _r_a = _nd * 2e-4 * 1e-2
    assert risk_body["p_at_touch_step"] == pytest.approx(2e-4, rel=1e-15)
    assert risk_body["risk_ra_touch_step"] == pytest.approx(_r_a, rel=1e-6)
    assert risk_body["risk_rc_internal_systems"] is None
    assert (
        "R_C1 (needs equipment_exposure_hours_per_year and internal_system_c_ld from Table B.9)"
        in risk_body["not_calculable_components"]
    )
    # This endpoint exposes component values but cannot present their partial sum as total R1.
    assert risk_body["risk_r1_loss_of_life"] is None
    assert {
        "R_AD (needs explicit exposed-person time and Table C.2 L_D)",
        "R_M (near-structure flash component not implemented in this endpoint)",
        "R_U (line-touch-voltage component not implemented in this endpoint)",
        "R_V (line-physical-damage component not implemented in this endpoint)",
        "R_W (line-internal-system component not implemented in this endpoint)",
        "R_Z (near-line component not implemented in this endpoint)",
    }.issubset(set(risk_body["not_calculable_components"]))
    # R_T comparison must remain unavailable until all applicable Table 3 terms exist.
    assert risk_body["risk_acceptable"] is None
    assert risk_body["risk_assessment_complete"] is False
    assert risk_body["status"] == "INDETERMINATE (incomplete Table 3 components)"

    low_loss_kwargs = {**_valid_risk_kwargs(), "loss_category": "low"}
    resp_low_loss = client.post("/api/v1/calculations/risk", json=low_loss_kwargs)
    assert resp_low_loss.status_code == 200
    low_loss_body = resp_low_loss.json()
    assert low_loss_body["risk_ra_touch_step"] is not None
    assert not any(item.startswith("R_AT") for item in low_loss_body["not_calculable_components"])

    exposed_person_payload = {
        **_valid_risk_kwargs(),
        "time_people_exposed_on_structure_hours_per_year": 2190.0,
    }
    exposed_person_response = client.post("/api/v1/calculations/risk", json=exposed_person_payload)
    assert exposed_person_response.status_code == 200
    exposed_person_body = exposed_person_response.json()
    # Eq. (B.3): P_AD = P_TWS(1) * P_am(1) * P_O(1) * P_LPS(0.02).
    # Table C.1: L_AD=L_D; for this explicit normal-loss fixture L_D=0.1.
    expected_r_ad = exposed_person_body["annual_strikes_nd"] * 0.02 * (2190.0 / 8760.0) * 0.1
    assert exposed_person_body["risk_r_ad_direct_strike_person"] == pytest.approx(
        expected_r_ad, rel=1e-12
    )
    assert not any(
        item.startswith("R_AD") for item in exposed_person_body["not_calculable_components"]
    )
    assert exposed_person_body["risk_r1_loss_of_life"] is None

    equipment_payload = {
        **_valid_risk_kwargs(),
        "time_in_structure_hours_per_year": 4380.0,
        "equipment_exposure_hours_per_year": 4380.0,
        "internal_system_c_ld": 1.0,
    }
    equipment_response = client.post("/api/v1/calculations/risk", json=equipment_payload)
    assert equipment_response.status_code == 200
    equipment_body = equipment_response.json()
    # Table 3 R_C1 = N_D * P_C * P_P * P_e * L_C1; each explicit exposure is 0.5.
    expected_r_c1 = equipment_body["annual_strikes_nd"] * 0.01 * 0.5 * 0.5 * 5e-4
    assert equipment_body["risk_rc_internal_systems"] == pytest.approx(expected_r_c1, rel=1e-12)
    assert not any(item.startswith("R_C1") for item in equipment_body["not_calculable_components"])
    assert equipment_body["risk_r1_loss_of_life"] is None

    # Exposure alone is insufficient: P_C also requires the Table B.9 C_LD topology factor.
    missing_c_ld = {
        **_valid_risk_kwargs(),
        "equipment_exposure_hours_per_year": 8760.0,
    }
    missing_c_ld_response = client.post("/api/v1/calculations/risk", json=missing_c_ld)
    assert missing_c_ld_response.status_code == 200
    assert missing_c_ld_response.json()["risk_rc_internal_systems"] is None
    assert any(
        "internal_system_c_ld from Table B.9" in item
        for item in missing_c_ld_response.json()["not_calculable_components"]
    )

    resp_comp_ok = client.post(
        "/api/v1/calculations/comprehensive-risk-2024",
        json=_valid_comp_kwargs(),
    )
    assert resp_comp_ok.status_code == 200
    comp_body = resp_comp_ok.json()
    # IEC 62305-2:2024 Annex A & Tables B.3-B.6, C.2 (40x25x15, N_G=2.5, k=2, C_D=1, Class I, normal, t_z=8760):
    # A_D = 1000 + 5850 + 2025*pi = 13211.7251 m^2, N_SG=5, N_D = 0.066058625618 /yr, R_B = 6.6058625618e-7
    assert comp_body["collection_area_ad_structure_m2"] == pytest.approx(13211.7, abs=0.1)
    assert comp_body["nsg_strike_points_per_km2_year"] == pytest.approx(5.0)
    assert comp_body["risk_components"]["r_b_physical_damage"] == pytest.approx(
        6.6058625618e-7, rel=1e-6
    )
    # Five Table 3 components are missing, so no partial sum is published as total R1.
    _components = comp_body["risk_components"]
    assert _components["is_r1_acceptable"] is None
    assert comp_body["risk_assessment_complete"] is False
    assert comp_body["status"] == "INDETERMINATE (unverified Annex A/B factors)"
    assert comp_body["risk_components_provisional"] is True
    assert comp_body["risk_component_factors_validated"] is False
    assert comp_body["risk_acceptance_status"] == "INDETERMINATE"
    assert comp_body["mitigations_required"] == []
    assert "preliminary_mitigation_considerations" in comp_body
    # D-002: R_M/R_U/R_V/R_W/R_Z are NOT CALCULABLE (None); total R1 stays None.
    for _k in (
        "r_m_magnetic_pulse",
        "r_u_touch_voltage_service",
        "r_v_physical_damage_service",
        "r_w_internal_surges_service",
        "r_z_incoming_telecom",
    ):
        assert _components[_k] is None, _k
    assert _components["not_calculable_components"] == [
        "R_AD (needs explicit exposed-person time and Table C.2 L_D)",
        "R_C1 (needs equipment_exposure_hours_per_year and internal_system_c_ld from Table B.9)",
        "R_M (needs N_M, P_M, P_e and zone loss L_M1/L_M2 per Table 3)",
        "R_U (needs N_L+N_DJ, P_U, P_UT and L_U per Table 3)",
        "R_V (needs N_L+N_DJ, P_V, P_e and zone loss L_V1/L_V2 per Table 3)",
        "R_W (needs N_L+N_DJ, P_W, P_e, P_I and zone loss L_W1/L_W2 per Table 3)",
        "R_Z (needs N_I, P_Z, P_e, P_I and zone loss L_Z1/L_Z2 per Table 3)",
    ]
    assert _components["total_risk_r1"] is None
    assert _components["is_r1_acceptable"] is None
    assert comp_body["risk_acceptance_status"] == "INDETERMINATE"
    # R_A uses P_AT from Eq. (B.2), not an independent C_TWS multiplier on L_T.
    # This fixture has Class I, default concrete surface r_t=0.01, no verified TWS
    # performance data, so P_AT=0.02*1*0.01*1=2e-4 and L_T=1e-2.
    _nd_c = comp_body["annual_strikes_nd_direct"]
    assert comp_body["p_at_touch_step"] == pytest.approx(2e-4, rel=1e-15)
    assert _components["r_a_touch_step"] == pytest.approx(_nd_c * 2e-4 * 1e-2, rel=1e-6)

    exposed_comp = client.post(
        "/api/v1/calculations/comprehensive-risk-2024",
        json={
            **_valid_comp_kwargs(),
            "time_in_structure_hours_per_year": 4380.0,
            "time_people_exposed_on_structure_hours_per_year": 2190.0,
            "equipment_exposure_hours_per_year": 4380.0,
            "internal_system_c_ld": 1.0,
        },
    )
    assert exposed_comp.status_code == 200
    exposed_comp_body = exposed_comp.json()
    exposed_components = exposed_comp_body["risk_components"]
    expected_comp_r_ad = (
        exposed_comp_body["annual_strikes_nd_direct"] * 0.02 * (2190.0 / 8760.0) * 0.1
    )
    assert exposed_components["r_ad_direct_strike_person"] == pytest.approx(
        expected_comp_r_ad, rel=1e-12
    )
    expected_comp_r_c1 = exposed_comp_body["annual_strikes_nd_direct"] * 0.01 * 0.5 * 0.5 * 5e-4
    assert exposed_components["r_c_internal_surges"] == pytest.approx(expected_comp_r_c1, rel=1e-12)
    assert exposed_components["total_risk_r1"] is None
    assert exposed_components["is_r1_acceptable"] is None


def test_partial_r1_never_compares_against_tolerable_threshold():
    # Deliberately high caller-supplied N_G makes even a known component exceed R_T.
    # The omitted Table 3 terms still prevent a total-risk conclusion.
    risk_payload = {**_valid_risk_kwargs(), "ng_flashes_per_km2_year": 100_000.0}
    risk_response = client.post("/api/v1/calculations/risk", json=risk_payload)
    assert risk_response.status_code == 200
    risk_body = risk_response.json()
    assert risk_body["risk_rb_physical_damage"] > risk_body["tolerable_risk_rt"]
    assert risk_body["risk_r1_loss_of_life"] is None
    assert risk_body["risk_acceptable"] is None

    comprehensive_payload = {
        **_valid_comp_kwargs(),
        "ng_flashes_per_km2_year": 100_000.0,
    }
    comprehensive_response = client.post(
        "/api/v1/calculations/comprehensive-risk-2024",
        json=comprehensive_payload,
    )
    assert comprehensive_response.status_code == 200
    comprehensive_body = comprehensive_response.json()
    comp = comprehensive_body["risk_components"]
    assert comp["r_b_physical_damage"] > comp["tolerable_risk_rt"]
    assert comp["total_risk_r1"] is None
    assert comp["is_r1_acceptable"] is None
