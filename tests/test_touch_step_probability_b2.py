"""Independent IEC 62305-2:2024 Annex B Eq. (B.2) tests for P_AT.

Primary source: bundled ``docs/62305-2-2024.md`` Tables B.1/B.2 and B.1/B.2 notes.
"""

import pytest
from aegislps_engine.comprehensive_risk import (
    ComprehensiveRisk2024Engine,
    ComprehensiveRiskInput,
)
from aegislps_engine.risk import RiskAssessmentInput, RiskManagementEngine
from aegislps_engine.risk_factors import p_at_touch_step
from pydantic import ValidationError


def _risk_args():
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
        "has_tws_early_warning": False,
    }


def _comp_input(**overrides):
    args = {
        **_risk_args(),
        "has_tws_early_warning": False,
        "has_coordinated_spd": True,
    }
    args.update(overrides)
    return ComprehensiveRiskInput(**args)


def test_p_at_eq_b2_uses_all_four_factors():
    # Table B.3 P_LPS=0.02, no Table B.1 measures P_am=1, Table B.2 concrete r_t=0.01,
    # no verified TWS credit P_TWS=1: P_AT=0.02*1*0.01*1=2e-4.
    assert p_at_touch_step(lps_class="I") == pytest.approx(2e-4, rel=1e-15)


def test_table_b1_multiple_protection_measures_multiply():
    result = p_at_touch_step(
        lps_class="I",
        protection_measures=["warning_notice", "insulation_of_exposed_parts"],
        surface_type="gravel_moquette_carpet",
    )
    # P_am = 0.1 * 0.01; r_t=1e-4; P_LPS=0.02; P_TWS=1.
    assert result == pytest.approx(2e-9, rel=1e-15)


def test_access_restrictions_give_zero_table_b1_probability():
    assert p_at_touch_step(lps_class="III", protection_measures=["access_restrictions"]) == 0.0


def test_annex_b2_note2_prevents_credit_without_lps_or_natural_lps():
    # NOTE 2 withholds Table B.1 measures only. r_t describes the existing surface and
    # stays in Eq. (B.2): Annex F gives R_AT = 0,036e-5 for unprotected concrete ground
    # (Table F.35, Z1) and ~0 for the unprotected house on linoleum (Table F.8). The
    # earlier expectation of 1.0 also dropped r_t (D-030).
    assert p_at_touch_step(
        lps_class="none",
        protection_measures=["warning_notice"],
        surface_type="asphalt_linoleum_wood",
    ) == pytest.approx(1e-5)


def test_unprotected_structure_r_at_matches_annex_f_table_f35():
    # Hospital zone Z1: N_D = 1,79e-1, P_P = 175/8760, L_T = 1e-2, concrete r_t = 1e-2.
    p_at = p_at_touch_step(lps_class="none", surface_type="agricultural_concrete")
    assert 1.79e-1 * p_at * (175.0 / 8760.0) * 1e-2 == pytest.approx(0.036e-5, rel=0.01)


def test_natural_lps_measure_allows_table_b1_credit_without_classed_lps():
    assert p_at_touch_step(lps_class="none", protection_measures=["natural_lps"]) == pytest.approx(
        1e-5, rel=1e-15
    )


def test_tws_failure_probability_is_max_of_ftwr_and_one_minus_pod():
    # P_TWS=max(0.2, 1-0.95)=0.2; all other factors are the default 2e-4.
    # Product data alone are insufficient: no credit without explicit applicability attestation.
    assert p_at_touch_step(
        lps_class="I",
        has_tws=True,
        tws_failure_to_warn_ratio=0.2,
        tws_probability_of_detection=0.95,
        tws_pod_lead_time_min=10.0,
    ) == pytest.approx(2e-4, rel=1e-15)
    assert p_at_touch_step(
        lps_class="I",
        has_tws=True,
        tws_failure_to_warn_ratio=0.2,
        tws_probability_of_detection=0.95,
        tws_pod_lead_time_min=10.0,
        tws_complies_with_iec_62793=True,
        tws_protective_actions_activated=True,
        tws_lead_time_sufficient=True,
    ) == pytest.approx(4e-5, rel=1e-15)


def test_incomplete_tws_data_fails_instead_of_partial_reduction():
    with pytest.raises(ValueError, match="must be provided together"):
        p_at_touch_step(
            lps_class="I",
            has_tws=True,
            tws_failure_to_warn_ratio=0.2,
        )


def test_both_risk_engines_apply_p_at_and_report_probability_basis():
    risk_inputs = RiskAssessmentInput(**_risk_args())
    risk_result = RiskManagementEngine().evaluate_r1_risk(risk_inputs)
    assert risk_result.p_at_touch_step == pytest.approx(2e-4, rel=1e-15)
    assert risk_result.risk_ra_touch_step == pytest.approx(
        risk_result.annual_strikes_nd * 2e-4 * 1e-2, rel=1e-15
    )
    assert risk_result.risk_acceptable is None
    assert risk_result.risk_assessment_complete is False
    assert risk_result.status == "INDETERMINATE (incomplete Table 3 components)"
    # Previous disclosure was "not a complete whole-structure R1 assessment";
    # now state the serialized total and R_T comparison are unavailable.
    assert any(
        "Total R1 and comparison with R_T are NOT CALCULABLE" in note
        for note in risk_result.calculation_notes
    )
    assert any("Table B.2 surface_type omitted" in note for note in risk_result.calculation_notes)
    assert any("P_TWS=1.0" in note for note in risk_result.calculation_notes)

    comprehensive = ComprehensiveRisk2024Engine().evaluate_risk(_comp_input())
    assert comprehensive.p_at_touch_step == pytest.approx(2e-4, rel=1e-15)
    assert comprehensive.risk_components.r_a_touch_step == pytest.approx(
        comprehensive.annual_strikes_nd_direct * 2e-4 * 1e-2, rel=1e-15
    )
    assert comprehensive.risk_components.is_r1_acceptable is None
    assert comprehensive.risk_assessment_complete is False
    assert comprehensive.status == "INDETERMINATE (unverified Annex A/B factors)"
    # D-002 disclosure: fabricated multipliers named + NOT CALCULABLE status.
    assert any("0.1/0.5/0.2 multipliers" in note for note in comprehensive.calculation_notes)
    assert any("NOT CALCULABLE" in note for note in comprehensive.calculation_notes)
    assert any("Table B.2 surface_type omitted" in note for note in comprehensive.calculation_notes)


def test_tws_credit_requires_complete_data_and_a_source_in_both_models():
    for model in (RiskAssessmentInput, ComprehensiveRiskInput):
        tws_args = _risk_args()
        tws_args["has_tws_early_warning"] = True
        with pytest.raises(ValidationError, match="tws_data_source is required"):
            model(
                **tws_args,
                tws_failure_to_warn_ratio=0.2,
                tws_probability_of_detection=0.95,
                tws_pod_lead_time_min=10.0,
            )
        valid = model(
            **tws_args,
            tws_failure_to_warn_ratio=0.2,
            tws_probability_of_detection=0.95,
            tws_pod_lead_time_min=10.0,
            tws_data_source="manufacturer datasheet, POD at 10 min",
            tws_complies_with_iec_62793=True,
            tws_protective_actions_activated=True,
            tws_lead_time_sufficient=True,
        )
        assert valid.tws_data_source.startswith("manufacturer")
        assessment = (
            RiskManagementEngine().evaluate_r1_risk(valid)
            if model is RiskAssessmentInput
            else ComprehensiveRisk2024Engine().evaluate_risk(valid)
        )
        assert assessment.p_at_touch_step == pytest.approx(4e-5)


def test_unverified_tws_probability_does_not_reduce_p_at():
    # Presence alone receives no credit: Annex B.1 requires demonstrated applicability.
    assert p_at_touch_step(lps_class="I", has_tws=True) == pytest.approx(2e-4)


def test_tws_credit_requires_applicability_actions_and_sufficient_lead_time():
    complete_product_data = {
        "lps_class": "I",
        "has_tws": True,
        "tws_failure_to_warn_ratio": 0.2,
        "tws_probability_of_detection": 0.95,
        "tws_pod_lead_time_min": 10.0,
    }
    for attestations in (
        {},
        {"tws_complies_with_iec_62793": True},
        {
            "tws_complies_with_iec_62793": True,
            "tws_protective_actions_activated": True,
        },
    ):
        assert p_at_touch_step(**complete_product_data, **attestations) == pytest.approx(2e-4)

    all_applicable = {
        "tws_complies_with_iec_62793": True,
        "tws_protective_actions_activated": True,
        "tws_lead_time_sufficient": True,
    }
    assert p_at_touch_step(**complete_product_data, **all_applicable) == pytest.approx(4e-5)
    assert p_at_touch_step(
        lps_class="none",
        has_tws=True,
        tws_failure_to_warn_ratio=0.2,
        tws_probability_of_detection=0.95,
        tws_pod_lead_time_min=10.0,
        **all_applicable,
    ) == pytest.approx(1e-2)  # default concrete r_t only; no TWS credit (D-030)


def test_tws_applicability_attestations_are_strict_booleans():
    with pytest.raises(ValueError, match="must be booleans"):
        p_at_touch_step(lps_class="I", tws_complies_with_iec_62793=1)
    with pytest.raises(ValueError, match="cannot be attested"):
        p_at_touch_step(lps_class="I", tws_complies_with_iec_62793=True)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"protection_measures": ["made_up"]},
        {"protection_measures": ["warning_notice", "warning_notice"]},
        {"surface_type": "wet_carpet"},
        {"has_tws": "yes"},
        {
            "has_tws": True,
            "tws_failure_to_warn_ratio": 1.2,
            "tws_probability_of_detection": 0.9,
            "tws_pod_lead_time_min": 5.0,
        },
        {
            "has_tws": True,
            "tws_failure_to_warn_ratio": 0.2,
            "tws_probability_of_detection": 0.9,
            "tws_pod_lead_time_min": 0.0,
        },
    ],
)
def test_p_at_rejects_invalid_standard_factor_inputs(kwargs):
    with pytest.raises((ValueError, TypeError)):
        p_at_touch_step(lps_class="I", **kwargs)
