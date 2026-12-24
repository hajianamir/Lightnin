"""Reference, consistency, and validation tests for IEC 62305-2:2024 risk factors (Step 2.5 — H3)."""

import pytest
from aegislps_engine.comprehensive_risk import (
    ComprehensiveRisk2024Engine,
    ComprehensiveRiskInput,
    IncomingServiceLine,
)
from aegislps_engine.risk import RiskAssessmentInput, RiskManagementEngine
from aegislps_engine.risk_factors import (
    calculate_r1_table3_components,
    k_s1_or_k_s2_from_mesh_width,
    k_s3_from_internal_wiring,
    loss,
    map_fire_risk_rf,
    p_ad_direct_exposure,
    p_b,
    p_c,
    p_eb_from_table,
    p_equipment_exposure,
    p_ld_from_table,
    p_lps,
    p_m,
    p_ms,
    p_person_exposure,
    p_s,
    p_spd,
    p_spd_from_failure_probabilities,
    p_tws,
    p_u,
    p_v,
    p_w,
    p_z,
    r_f,
    r_p,
    table_b9_line_factors,
)

# ---------------------------------------------------------------------------
# 1. Table B.3 Reference Tests — IEC 62305-2:2024 Annex B, Table B.3 (p. 56)
# ---------------------------------------------------------------------------


def test_table_b3_row1_unprotected():
    """IEC 62305-2:2024 Table B.3, row 1 (p. 56): unprotected structure -> P_LPS = 1."""
    assert p_lps("none") == 1.0
    assert p_lps("unprotected") == 1.0
    assert p_lps(None) == 1.0


def test_table_b3_row2_class_iv():
    """IEC 62305-2:2024 Table B.3, row 2 (p. 56): LPS Class IV -> P_LPS = 0.2."""
    assert p_lps("IV", "standard") == 0.2


def test_table_b3_row3_class_iii():
    """IEC 62305-2:2024 Table B.3, row 3 (p. 56): LPS Class III -> P_LPS = 0.1."""
    assert p_lps("III", "standard") == 0.1


def test_table_b3_row4_class_ii():
    """IEC 62305-2:2024 Table B.3, row 4 (p. 56): LPS Class II -> P_LPS = 0.05."""
    assert p_lps("II", "standard") == 0.05


def test_table_b3_row5_class_i_standard():
    """IEC 62305-2:2024 Table B.3, row 5 (p. 56): LPS Class I (standard) -> P_LPS = 0.02."""
    assert p_lps("I") == 0.02
    assert p_lps("I", "standard") == 0.02


def test_table_b3_row6_class_i_framework_natural_downconductor():
    """IEC 62305-2:2024 Table B.3, row 6 (p. 56): LPS I + continuous metal/RC framework -> P_LPS = 0.01."""
    assert p_lps("I", "framework_natural_downconductor") == 0.01


def test_table_b3_row7_class_i_metal_roof_full_protection():
    """IEC 62305-2:2024 Table B.3, row 7 (p. 56): LPS I + metal roof + complete air-termination + framework -> P_LPS = 0.001."""
    assert p_lps("I", "metal_roof_full_protection") == 0.001


def test_p_ad_direct_exposure_probability_uses_b3_not_surface_factor():
    # Annex B Eq. (B.3): P_AD = P_TWS * P_am * P_O * P_LPS. P_O=1 is the
    # exposed-person case; surface resistance r_t belongs to P_AT, not P_AD.
    assert p_ad_direct_exposure(lps_class="I") == pytest.approx(0.02)
    assert p_ad_direct_exposure(
        lps_class="I", protection_measures=["warning_notice"]
    ) == pytest.approx(0.002)
    assert p_ad_direct_exposure(
        lps_class="I",
        has_tws=True,
        tws_failure_to_warn_ratio=0.05,
        tws_probability_of_detection=0.95,
        tws_pod_lead_time_min=10.0,
        tws_complies_with_iec_62793=True,
        tws_protective_actions_activated=True,
        tws_lead_time_sufficient=True,
    ) == pytest.approx(0.001)


# ---------------------------------------------------------------------------
# 2. Table B.4 Reference Tests — IEC 62305-2:2024 Annex B, Table B.4 (p. 57)
# ---------------------------------------------------------------------------


def test_table_b4_row1_wood_masonry():
    """IEC 62305-2:2024 Table B.4, row 1 (p. 57): Wood and masonry -> P_S = 1."""
    assert p_s() == 1.0
    assert p_s("wood_masonry") == 1.0


def test_table_b4_row2_continuous_rc_or_metal_framework():
    """IEC 62305-2:2024 Table B.4, row 2 (p. 57): Continuous RC or interconnected metal framework -> P_S = 0.5."""
    assert p_s("continuous_rc_or_metal_framework") == 0.5


# ---------------------------------------------------------------------------
# 3. Table B.5 Reference Tests — IEC 62305-2:2024 Annex B, Table B.5 (p. 58)
# ---------------------------------------------------------------------------


def test_table_b5_row1_no_provisions():
    """IEC 62305-2:2024 Table B.5, row 1 (p. 58): No provisions -> r_p = 1."""
    assert r_p() == 1.0
    assert r_p("none") == 1.0


def test_table_b5_row2_passive_or_manual():
    """IEC 62305-2:2024 Table B.5, row 2 (p. 58): Manual/passive fire provisions -> r_p = 0.5."""
    assert r_p("passive_or_manual") == 0.5


def test_table_b5_row3_automatic():
    """IEC 62305-2:2024 Table B.5, row 3 (p. 58): Automatic extinguishing or protected alarm -> r_p = 0.2."""
    assert r_p("automatic") == 0.2


# ---------------------------------------------------------------------------
# 4. Table B.6 Reference Tests — IEC 62305-2:2024 Annex B, Table B.6 (p. 58)
# ---------------------------------------------------------------------------


def test_table_b6_row1_explosion_zone_0_20():
    """IEC 62305-2:2024 Table B.6, row 1 (p. 58): Explosion Zones 0, 20 and solid explosive -> r_f = 1."""
    assert r_f("explosion_zone_0_20") == 1.0
    assert map_fire_risk_rf(1) == "explosion_zone_0_20"
    assert r_f(1.0) == 1.0


def test_table_b6_row2_explosion_zone_1_21():
    """IEC 62305-2:2024 Table B.6, row 2 (p. 58): Explosion Zones 1, 21 -> r_f = 1e-1."""
    assert r_f("explosion_zone_1_21") == 1e-1


def test_table_b6_row3_explosion_zone_2_22():
    """IEC 62305-2:2024 Table B.6, row 3 (p. 58): Explosion Zones 2, 22 -> r_f = 1e-3."""
    assert r_f("explosion_zone_2_22") == 1e-3


def test_table_b6_row4_fire_high():
    """IEC 62305-2:2024 Table B.6, row 4 (p. 58): Fire — High -> r_f = 1e-1."""
    assert r_f("fire_high") == 1e-1
    assert map_fire_risk_rf(1e-1) == "fire_high"
    assert r_f(1e-1) == 1e-1


def test_table_b6_row5_fire_ordinary():
    """IEC 62305-2:2024 Table B.6, row 5 (p. 58): Fire — Ordinary -> r_f = 1e-2."""
    assert r_f("fire_ordinary") == 1e-2
    assert map_fire_risk_rf(1e-2) == "fire_ordinary"
    assert r_f(1e-2) == 1e-2


def test_table_b6_row6_fire_low():
    """IEC 62305-2:2024 Table B.6, row 6 (p. 58): Fire — Low -> r_f = 1e-3."""
    assert r_f("fire_low") == 1e-3
    assert map_fire_risk_rf(1e-3) == "fire_low"
    assert r_f(1e-3) == 1e-3


def test_table_b6_row7_none():
    """IEC 62305-2:2024 Table B.6, row 7 (p. 58): Explosion or fire — None -> r_f = 0."""
    assert r_f("none") == 0.0
    assert map_fire_risk_rf(0) == "none"
    assert r_f(0.0) == 0.0


# ---------------------------------------------------------------------------
# 5. Table B.7 Reference Tests — IEC 62305-2:2024 Annex B, Table B.7 (p. 60)
# ---------------------------------------------------------------------------


def test_table_b7_row1_no_spd():
    """IEC 62305-2:2024 Table B.7, row 1 (p. 60): No SPDs (or uncoordinated) -> P_SPD = 1."""
    for src in ("S1", "S2", "S3", "S4"):
        assert p_spd("I", False, False, src) == 1.0
        assert p_spd("I", True, False, src) == 1.0


def test_table_b7_row2_lpl_iii_and_iv():
    """IEC 62305-2:2024 Table B.7, row 2 (p. 60): LPL III–IV -> P_SPD = 0.05."""
    for src in ("S1", "S2", "S3", "S4"):
        assert p_spd("IV", True, True, src) == 0.05
        assert p_spd("III", True, True, src) == 0.05


def test_table_b7_row3_lpl_ii():
    """IEC 62305-2:2024 Table B.7, row 3 (p. 60): LPL II -> P_SPD = 0.02."""
    for src in ("S1", "S2", "S3", "S4"):
        assert p_spd("II", True, True, src) == 0.02


def test_table_b7_row4_lpl_i():
    """IEC 62305-2:2024 Table B.7, row 4 (p. 60): LPL I -> P_SPD = 0.01."""
    for src in ("S1", "S2", "S3", "S4"):
        assert p_spd("I", True, True, src) == 0.01


@pytest.mark.parametrize(
    "current_ka,expected",
    [
        (2.5, 1e-4),
        (3.75, 5e-5),
        (5.0, 1e-5),
    ],
)
def test_table_b7_rows5_to_7_better_than_lpl_i(current_ka: float, expected: float):
    """IEC 62305-2:2024 Table B.7, rows 5–7 (p. 60): Better than LPL I (S2 and S4 only)."""
    assert p_spd("I", True, True, "S2", enhanced_spd_current_ka=current_ka) == expected
    assert p_spd("I", True, True, "S4", enhanced_spd_current_ka=current_ka) == expected


def test_p_spd_equal_across_sources_at_every_lpl_row():
    """IEC 62305-2:2024 Table B.7 (p. 60): S1, S2, S3, S4 yield identical P_SPD at every LPL row."""
    for spd_flag in (False, True):
        for cls in ("none", "IV", "III", "II", "I"):
            vals = [p_spd(cls, spd_flag, spd_flag, src) for src in ("S1", "S2", "S3", "S4")]
            assert len(set(vals)) == 1


# ---------------------------------------------------------------------------
# 6. Table C.2 Reference Tests — IEC 62305-2:2024 Annex C, Table C.2 (p. 73)
# ---------------------------------------------------------------------------


def test_table_c2_populated_cells_match_provided_primary_copy():
    """Table C.2 category/factor values checked against the supplied copy; range upper-bound policy applied."""
    very_high = loss("very_high")
    assert (very_high.l_t, very_high.l_d) == (1e-2, 1e-1)
    assert (very_high.l_f1, very_high.l_f2, very_high.l_o1, very_high.l_o2) == (
        2e-1,
        2e-1,
        1e-2,
        1e-2,
    )

    high = loss("high")
    assert (high.l_t, high.l_d) == (1e-2, 1e-1)
    assert (high.l_f1, high.l_f2, high.l_o1, high.l_o2) == (1e-1, 1e-1, 1e-3, 1e-3)

    normal = loss("normal")
    assert (normal.l_t, normal.l_d) == (1e-2, 1e-1)
    assert (normal.l_f1, normal.l_f2, normal.l_o1, normal.l_o2) == (
        5e-2,
        5e-2,
        5e-4,
        5e-4,
    )

    # D-033: the L_T and L_D cells span all four rows (rowspan="4" in the bundled HTML).
    # Annex F uses L_T = 1e-2 (F.7, F.16, F.17) and L_D = 1e-1 (F.17, F.31) for low-loss
    # zones. The earlier expectation (2e-2, 2e-2) was the neighbouring L_F1/L_F2 range.
    low = loss("low")
    assert (low.l_t, low.l_d) == (1e-2, 1e-1)
    assert (low.l_f1, low.l_f2, low.l_o1, low.l_o2) == (2e-2, 2e-2, 1e-4, 1e-4)


def test_table_c2_populated_touch_loss_values_flow_through_both_engines():
    """Every Table C.2 category has a populated L_T cell used for R_A."""
    risk_input = {
        "structure_length_m": 30.0,
        "structure_width_m": 20.0,
        "structure_height_m": 15.0,
        "ng_flashes_per_km2_year": 2.5,
        "environmental_cd": 1.0,
        "lps_class": "I",
        "fire_risk_rf": 0.01,
        "has_coordinated_spd": True,
    }
    for category in ("very_high", "high", "normal", "low"):
        fast = RiskManagementEngine().evaluate_r1_risk(
            RiskAssessmentInput(**risk_input, loss_category=category)
        )
        full = ComprehensiveRisk2024Engine().evaluate_risk(
            ComprehensiveRiskInput(
                **risk_input,
                loss_category=category,
                has_tws_early_warning=True,
            )
        )
        assert fast.risk_ra_touch_step is not None
        assert fast.risk_r1_loss_of_life is None
        assert fast.risk_acceptable is None
        assert len(fast.not_calculable_components) >= 5
        assert not any(item.startswith("R_AT") for item in fast.not_calculable_components)
        assert full.risk_components.r_a_touch_step is not None
        assert full.risk_components.total_risk_r1 is None
        assert full.risk_components.is_r1_acceptable is None
        assert not any(
            item.startswith("R_AT") for item in full.risk_components.not_calculable_components
        )


# ---------------------------------------------------------------------------
# 7. Equation (B.4) Exhaustive Product Test — IEC 62305-2:2024 Clause B.4 (p. 57)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "lps_class,variant",
    [
        ("none", "standard"),
        ("IV", "standard"),
        ("III", "standard"),
        ("II", "standard"),
        ("I", "standard"),
        ("I", "framework_natural_downconductor"),
        ("I", "metal_roof_full_protection"),
    ],
)
@pytest.mark.parametrize("structure_type", ["wood_masonry", "continuous_rc_or_metal_framework"])
@pytest.mark.parametrize("provisions", ["none", "passive_or_manual", "automatic"])
@pytest.mark.parametrize(
    "fire_level",
    ["explosion_zone_0_20", "explosion_zone_1_21", "fire_ordinary", "fire_low", "none"],
)
def test_equation_b4_pb_product_all_combinations(
    lps_class: str,
    variant: str,
    structure_type: str,
    provisions: str,
    fire_level: str,
):
    """IEC 62305-2:2024 Eq. (B.4) (p. 57): P_B = P_S * P_LPS * r_p * r_f across all valid combinations.

    D-029: Table B.4 NOTE 1 sets P_S = 1 once an LPS is installed; the tabulated P_S is
    for structures without one. Published check: R_B falls 5,770 -> 0,577 (x 0,1, not
    x 0,05) in Annex F Tables F.21/F.23 when a class II LPS is added to a concrete building.
    """
    p_s_value = p_s(structure_type) if lps_class in (None, "none", "unprotected") else 1.0
    expected = p_s_value * p_lps(lps_class, variant) * r_p(provisions) * r_f(fire_level)
    actual = p_b(
        lps_class=lps_class,
        fire_risk_level=fire_level,
        structure_type=structure_type,
        protection_variant=variant,
        provisions=provisions,
    )
    assert actual == pytest.approx(expected, rel=1e-15, abs=0.0)


def test_rp_applied_once_in_pb_and_legacy_half_factor_removed():
    """Confirm automatic provisions enter solely via r_p in P_B (no 0.5 double-counting in L_F)."""
    eng = RiskManagementEngine()
    base_kwargs = {
        "structure_length_m": 30.0,
        "structure_width_m": 20.0,
        "structure_height_m": 15.0,
        "ng_flashes_per_km2_year": 2.5,
        "environmental_cd": 1.0,
        "lps_class": "I",
        "fire_risk_rf": 0.01,
        "has_coordinated_spd": True,
        "time_in_structure_hours_per_year": 2190.0,
        "loss_category": "normal",  # Test fixture assumption: normal-loss structure. Not a default.
    }
    base = eng.evaluate_r1_risk(
        RiskAssessmentInput(
            **base_kwargs,
            provisions="none",
            has_automatic_fire_system=False,
        )
    )
    legacy_flag_true = eng.evaluate_r1_risk(
        RiskAssessmentInput(
            **base_kwargs,
            provisions="none",
            has_automatic_fire_system=True,
        )
    )
    auto_prov = eng.evaluate_r1_risk(
        RiskAssessmentInput(
            **base_kwargs,
            provisions="automatic",
            has_automatic_fire_system=True,
        )
    )
    assert legacy_flag_true.risk_rb_physical_damage == pytest.approx(
        base.risk_rb_physical_damage, rel=1e-15
    )
    assert auto_prov.risk_rb_physical_damage == pytest.approx(
        0.2 * base.risk_rb_physical_damage, rel=1e-15
    )


# ---------------------------------------------------------------------------
# 8. Cross-Module Consistency Tests (risk.py vs comprehensive_risk.py)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "lps_class,variant",
    [
        ("none", "standard"),
        ("IV", "standard"),
        ("III", "standard"),
        ("II", "standard"),
        ("I", "standard"),
        ("I", "framework_natural_downconductor"),
        ("I", "metal_roof_full_protection"),
    ],
)
@pytest.mark.parametrize("loss_category", ["very_high", "high", "normal", "low"])
@pytest.mark.parametrize("has_spd", [True, False])
def test_cross_engine_consistency_pb_pspd_and_loss(
    lps_class: str,
    variant: str,
    loss_category: str,
    has_spd: bool,
):
    """For identical inputs, risk.py and comprehensive_risk.py produce identical P_B, P_SPD, L_F, L_O, R_B, and R_C."""
    risk_eng = RiskManagementEngine()
    comp_eng = ComprehensiveRisk2024Engine()

    common = {
        "structure_length_m": 35.0,
        "structure_width_m": 22.0,
        "structure_height_m": 14.0,
        "ng_flashes_per_km2_year": 3.0,
        "environmental_cd": 0.5,
        "lps_class": lps_class,
        "structure_type": "continuous_rc_or_metal_framework",
        "protection_variant": variant,
        "provisions": "passive_or_manual",
        "fire_risk_rf": 0.01,
        "has_coordinated_spd": has_spd,
        "loss_category": loss_category,
        "time_in_structure_hours_per_year": 4380.0,
        "equipment_exposure_hours_per_year": 8760.0,
        "internal_system_c_ld": 1.0,
    }

    res_r = risk_eng.evaluate_r1_risk(RiskAssessmentInput(**common))
    res_c = comp_eng.evaluate_risk(ComprehensiveRiskInput(**common, has_tws_early_warning=True))

    assert res_r.annual_strikes_nd == pytest.approx(res_c.annual_strikes_nd_direct, rel=1e-15)
    assert res_r.risk_rb_physical_damage == pytest.approx(
        res_c.risk_components.r_b_physical_damage, rel=1e-15
    )
    assert res_r.risk_rc_internal_systems == pytest.approx(
        res_c.risk_components.r_c_internal_surges, rel=1e-15
    )

    nd = res_r.annual_strikes_nd
    expected_pb = p_b(
        lps_class=lps_class,
        fire_risk_level="fire_ordinary",
        structure_type="continuous_rc_or_metal_framework",
        protection_variant=variant,
        provisions="passive_or_manual",
    )
    expected_pspd = p_spd(lps_class, has_spd, has_spd, "S1")
    expected_t_occ = 4380.0 / 8760.0
    expected_lf = loss(loss_category).l_f1 * expected_t_occ
    expected_lo = loss(loss_category).l_o1 * expected_t_occ

    assert res_r.risk_rb_physical_damage / nd == pytest.approx(expected_pb * expected_lf, rel=1e-15)
    assert res_c.risk_components.r_b_physical_damage / nd == pytest.approx(
        expected_pb * expected_lf, rel=1e-15
    )
    assert res_r.risk_rc_internal_systems / nd == pytest.approx(
        expected_pspd * expected_lo, rel=1e-15
    )
    assert res_c.risk_components.r_c_internal_surges / nd == pytest.approx(
        expected_pspd * expected_lo, rel=1e-15
    )


def test_t_occupancy_consistency_at_8760_hours():
    """At hours = 8760, t_occ = 1.0 and both engines match unscaled Table C.2 L_F1 and L_O1."""
    risk_eng = RiskManagementEngine()
    comp_eng = ComprehensiveRisk2024Engine()

    r_8760 = risk_eng.evaluate_r1_risk(
        RiskAssessmentInput(
            structure_length_m=40.0,
            structure_width_m=25.0,
            structure_height_m=15.0,
            ng_flashes_per_km2_year=2.5,
            environmental_cd=1.0,
            lps_class="I",
            fire_risk_rf=0.01,
            has_coordinated_spd=True,
            time_in_structure_hours_per_year=8760.0,
            equipment_exposure_hours_per_year=8760.0,
            internal_system_c_ld=1.0,
            loss_category="normal",  # Test fixture assumption: normal-loss structure. Not a default.
        )
    )
    c_8760 = comp_eng.evaluate_risk(
        ComprehensiveRiskInput(
            structure_length_m=40.0,
            structure_width_m=25.0,
            structure_height_m=15.0,
            ng_flashes_per_km2_year=2.5,
            environmental_cd=1.0,
            lps_class="I",
            fire_risk_rf=0.01,
            has_coordinated_spd=True,
            has_tws_early_warning=True,
            time_in_structure_hours_per_year=8760.0,
            equipment_exposure_hours_per_year=8760.0,
            internal_system_c_ld=1.0,
            loss_category="normal",  # Test fixture assumption: normal-loss structure. Not a default.
        )
    )
    with pytest.raises(ValueError):
        RiskAssessmentInput(
            structure_length_m=40.0,
            structure_width_m=25.0,
            structure_height_m=15.0,
            ng_flashes_per_km2_year=2.5,
            environmental_cd=1.0,
            lps_class="I",
            fire_risk_rf=0.01,
            has_coordinated_spd=True,
            time_in_structure_hours_per_year=10000.0,
            loss_category="normal",
        )

    nd = r_8760.annual_strikes_nd
    assert r_8760.risk_rb_physical_damage == pytest.approx(
        c_8760.risk_components.r_b_physical_damage, rel=1e-15
    )
    assert r_8760.risk_rc_internal_systems == pytest.approx(
        c_8760.risk_components.r_c_internal_surges, rel=1e-15
    )
    assert r_8760.risk_rb_physical_damage / nd == pytest.approx(
        p_b("I", 0.01) * loss("normal").l_f1, rel=1e-15
    )
    assert r_8760.risk_rc_internal_systems / nd == pytest.approx(
        p_spd("I", True, True, "S1") * loss("normal").l_o1, rel=1e-15
    )


# ---------------------------------------------------------------------------
# 9. Input Validation Tests (H9 Pattern — Section 4.4)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bad_class", ["V", "0", "i", " I ", "", 1, True])
def test_unknown_lps_class_raises_value_error(bad_class):
    """Unknown or ill-typed lps_class raises ValueError in risk_factors and both input models."""
    with pytest.raises(ValueError):
        p_lps(bad_class)
    with pytest.raises(ValueError):
        p_spd(bad_class, True, True, "S1")
    base_risk = {
        "structure_length_m": 30.0,
        "structure_width_m": 20.0,
        "structure_height_m": 15.0,
        "ng_flashes_per_km2_year": 2.5,
        "environmental_cd": 1.0,
        "fire_risk_rf": 0.01,
        "has_coordinated_spd": True,
        "loss_category": "normal",
    }
    with pytest.raises(ValueError):
        RiskAssessmentInput(**base_risk, lps_class=bad_class)
    with pytest.raises(ValueError):
        ComprehensiveRiskInput(**base_risk, has_tws_early_warning=True, lps_class=bad_class)


@pytest.mark.parametrize("non_i_class", ["II", "III", "IV", "none", None])
@pytest.mark.parametrize(
    "special_variant",
    ["framework_natural_downconductor", "metal_roof_full_protection"],
)
def test_special_protection_variants_reject_non_class_i(non_i_class, special_variant):
    """Table B.3 special variants are valid only for Class I; other classes raise ValueError."""
    with pytest.raises(ValueError):
        p_lps(non_i_class, special_variant)


def test_invalid_enums_and_float_mappings_raise_value_error():
    """Unknown enum tokens, S1a/S1b SPD sources, non-Table-B.6 floats, and missing loss_category raise ValueError."""
    with pytest.raises(ValueError):
        p_lps("I", "custom_variant")
    with pytest.raises(ValueError):
        p_s("steel_shed")
    with pytest.raises(ValueError):
        r_p("sprinkler_maybe")
    with pytest.raises(ValueError):
        r_f("fire_medium")
    for bad_rf in (0.02, 0.5, -0.01, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            map_fire_risk_rf(bad_rf)
        with pytest.raises(ValueError):
            r_f(bad_rf)
    for bad_src in ("S1a", "S1b", "S5", ""):
        with pytest.raises(ValueError):
            p_spd("I", True, True, bad_src)
    with pytest.raises(ValueError):
        p_spd("I", False, True, "S1")
    with pytest.raises(ValueError):
        p_spd("I", True, True, "S1", enhanced_spd_current_ka=2.5)
    with pytest.raises(ValueError):
        p_spd("I", True, True, "S2", enhanced_spd_current_ka=4.0)
    for bad_cat in ("", "medium", None, 1):
        with pytest.raises(ValueError):
            loss(bad_cat)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        RiskAssessmentInput()  # type: ignore[call-arg]
    with pytest.raises(ValueError):
        ComprehensiveRiskInput()  # type: ignore[call-arg]


@pytest.mark.parametrize(
    "field,bad_val",
    [
        ("structure_length_m", 0.0),
        ("structure_length_m", -5.0),
        ("structure_width_m", float("nan")),
        ("structure_height_m", float("inf")),
        ("ng_flashes_per_km2_year", -0.1),
        ("ng_flashes_per_km2_year", float("inf")),
        ("environmental_cd", -1.0),
        ("fire_risk_rf", 0.02),
        ("time_in_structure_hours_per_year", -10.0),
        ("time_in_structure_hours_per_year", float("nan")),
        ("structure_type", "brick"),
        ("provisions", "hydrant"),
        ("loss_category", "unknown"),
    ],
)
def test_engine_input_models_reject_invalid_values(field: str, bad_val):
    """Both RiskAssessmentInput and ComprehensiveRiskInput reject negative, non-finite, and unknown values."""
    base_risk = {
        "structure_length_m": 30.0,
        "structure_width_m": 20.0,
        "structure_height_m": 15.0,
        "ng_flashes_per_km2_year": 2.5,
        "environmental_cd": 1.0,
        "lps_class": "I",
        "fire_risk_rf": 0.01,
        "has_coordinated_spd": True,
        "loss_category": "normal",
    }
    risk_kwargs = {**base_risk, field: bad_val}
    comp_kwargs = {**base_risk, "has_tws_early_warning": True, field: bad_val}
    with pytest.raises(ValueError):
        RiskAssessmentInput(**risk_kwargs)
    with pytest.raises(ValueError):
        ComprehensiveRiskInput(**comp_kwargs)


@pytest.mark.parametrize(
    "line_type,kwargs,expected",
    [
        ("aerial_unshielded", {}, (1.0, 1.0)),
        ("buried_unshielded", {}, (1.0, 1.0)),
        ("multi_grounded_neutral_power", {}, (1.0, 0.2)),
        (
            "shielded_buried",
            {"shield_bonded_to_same_bar": False},
            (1.0, 0.3),
        ),
        (
            "shielded_aerial",
            {"shield_bonded_to_same_bar": False},
            (1.0, 0.1),
        ),
        (
            "shielded_buried",
            {"shield_bonded_to_same_bar": True},
            (1.0, 0.0),
        ),
        (
            "shielded_aerial",
            {"shield_bonded_to_same_bar": True},
            (1.0, 0.0),
        ),
        (
            "lightning_protective_cable",
            {"shield_bonded_to_same_bar": True},
            (0.0, 0.0),
        ),
        ("no_external_or_optical", {}, (0.0, 0.0)),
        (
            "isolating_interface",
            {"isolation_interface_surge_protected_or_tested": True},
            (0.0, 0.0),
        ),
        (
            "isolating_interface",
            {"isolation_interface_surge_protected_or_tested": False},
            (1.0, 0.0),
        ),
    ],
)
def test_table_b9_external_line_shielding_factors(line_type, kwargs, expected):
    """Table B.9 factors are returned only for explicitly declared connection conditions."""
    assert table_b9_line_factors(line_type, **kwargs) == expected


def test_table_b9_requires_explicit_interface_and_shield_attestations():
    with pytest.raises(ValueError, match="explicit same-bar bonding"):
        table_b9_line_factors("shielded_aerial")
    with pytest.raises(ValueError, match="explicit surge-protection/withstand"):
        table_b9_line_factors("isolating_interface")
    with pytest.raises(ValueError, match="requires same-bar bonding"):
        table_b9_line_factors("lightning_protective_cable")
    with pytest.raises(ValueError, match="Unsupported Table B.9"):
        table_b9_line_factors("unknown")


def test_incoming_service_line_validation():
    """IncomingServiceLine rejects unknown service_type and negative/non-finite line_length_m."""
    with pytest.raises(ValueError):
        IncomingServiceLine(service_type="fiber_unknown")
    with pytest.raises(ValueError):
        IncomingServiceLine(line_length_m=-1.0)
    with pytest.raises(ValueError):
        IncomingServiceLine(line_length_m=float("nan"))


# ---------------------------------------------------------------------------
# Annex B equations/tables B.1, B.5-B.15 — pure factor oracles
# ---------------------------------------------------------------------------


def test_annex_b_equation_oracles_and_line_table_lookups():
    # Independent equation products, intentionally not reusing engine internals.
    assert p_spd_from_failure_probabilities(0.1, 0.2) == pytest.approx(1 - 0.9 * 0.8)
    assert p_tws(has_tws=False) == 1.0
    assert p_tws(
        has_tws=True,
        failure_to_warn_ratio=0.04,
        probability_of_detection=0.95,
        lead_time_min=10.0,
        complies_with_iec_62793=True,
        protective_actions_activated=True,
        lead_time_sufficient=True,
    ) == pytest.approx(0.05)
    assert p_c(0.01, 0.3) == pytest.approx(0.003)
    assert p_ms(0.5, 0.4, 0.2) == pytest.approx((0.5 * 0.4 * 0.2) ** 2)
    assert p_m(0.04) == pytest.approx(0.04)
    assert p_m(0.04, p_spd_value=0.1) == pytest.approx(0.004)
    assert p_m(0.04, p_spd_value=0.1, equipment_withstands=False) == 1.0
    assert p_u(0.1, 0.2, 0.3, 0.4, 0.5, 0.006) == pytest.approx(0.1 * 0.2 * 0.3 * 0.4 * 0.5 * 0.006)
    assert p_v(0.2, 0.3, 0.4, 0.5, 0.1, 0.2) == pytest.approx(0.2 * 0.3 * 0.4 * 0.5 * 0.1 * 0.2)
    assert p_w(0.1, 0.2, 0.3, 0.4) == pytest.approx(0.1 * 0.2 * 0.3 * 0.4)
    assert p_z(0.1, 0.2, 0.3) == pytest.approx(0.1 * 0.2 * 0.3)
    assert p_person_exposure(4380.0, p_tws=0.2) == pytest.approx(0.1)
    assert p_equipment_exposure(4380.0, explosive_atmosphere_presence_factor=0.2) == pytest.approx(
        0.1
    )
    assert k_s1_or_k_s2_from_mesh_width(5.0) == pytest.approx(0.6)
    assert k_s1_or_k_s2_from_mesh_width(5.0, meshed_bonding_network=True) == pytest.approx(0.3)
    assert k_s3_from_internal_wiring("same_cable_or_0_5m2", circuit_length_m=50.0) == pytest.approx(
        0.005
    )
    assert k_s3_from_internal_wiring(
        "unshielded_uncontrolled_loops", circuit_length_m=100.0, loop_area_m2=10.0
    ) == pytest.approx(0.2)
    assert p_ld_from_table(
        2.5, shield_bonded_to_same_bar=True, shield_resistance_ohm_per_km=0.8
    ) == pytest.approx(0.2)
    assert p_ld_from_table(2.5, shield_bonded_to_same_bar=False) == 1.0
    assert p_eb_from_table("I", service_type="power", spd_installed=True) == pytest.approx(0.01)
    assert p_eb_from_table("IV", service_type="telecommunication", spd_installed=False) == 1.0


def test_k_s3_loop_area_already_contains_the_circuit_length():
    """D-032: B.6 NOTE 4 gives K_S3 = S/50 with S = w * l; S must not be length-scaled again."""
    wiring = "unshielded_uncontrolled_loops"
    # w = 0.5 m, l = 50 m -> S = 25 m2 -> K_S3 = 0.5, equal to the footnote a scaling.
    assert k_s3_from_internal_wiring(
        wiring, circuit_length_m=50.0, loop_area_m2=25.0
    ) == pytest.approx(0.5)
    assert k_s3_from_internal_wiring(wiring, circuit_length_m=50.0) == pytest.approx(0.5)
    # w = 0.25 m, l = 200 m -> S = 50 m2 -> K_S3 = 1: longer circuits scale up, capped at 1.
    row_c = "same_conduit_or_small_building_25m2"
    assert k_s3_from_internal_wiring(row_c, circuit_length_m=200.0) == pytest.approx(1.0)
    assert k_s3_from_internal_wiring(row_c, circuit_length_m=900.0) == 1.0


def test_p_ad_measures_need_an_lps_or_natural_lps():
    """D-031: Table 2 footnote h — S1 protection measures need an LPS or natural LPS."""
    assert p_ad_direct_exposure(lps_class="none", protection_measures=["warning_notice"]) == 1.0
    assert p_ad_direct_exposure(
        lps_class="II", protection_measures=["warning_notice"]
    ) == pytest.approx(0.05 * 0.1)


def test_annex_b_table_helpers_reject_unknown_or_unverifiable_values():
    with pytest.raises(ValueError, match="not an exact Table"):
        p_ld_from_table(2.0, shield_bonded_to_same_bar=True, shield_resistance_ohm_per_km=1.0)
    with pytest.raises(ValueError, match="requires measured shield_resistance"):
        p_ld_from_table(2.5, shield_bonded_to_same_bar=True)
    with pytest.raises(ValueError, match="no shield-resistance row"):
        p_ld_from_table(2.5, shield_bonded_to_same_bar=True, shield_resistance_ohm_per_km=25.0)
    with pytest.raises(ValueError, match="Unsupported Table B.10"):
        k_s3_from_internal_wiring("not-a-standard-category", circuit_length_m=10.0)


def test_table3_l1_component_equations_share_one_null_preserving_calculator():
    components = calculate_r1_table3_components(
        n_d=10.0,
        p_at=0.1,
        p_ad=0.2,
        p_b=0.3,
        p_c=0.4,
        p_p=0.5,
        p_e=0.6,
        l_at=0.01,
        l_ad=0.02,
        l_b1=0.03,
        l_c1=0.04,
        n_m=11.0,
        p_m=0.12,
        l_m1=0.05,
        n_l_plus_n_dj=13.0,
        p_u=0.14,
        l_ut=0.06,
        p_v=0.16,
        l_v1=0.07,
        p_w=0.18,
        l_w1=0.08,
        n_i=17.0,
        p_z=0.2,
        l_z1=0.09,
        p_p_direct=0.25,
    )
    expected = {
        "r_at": 10.0 * 0.1 * 0.5 * 0.01,
        "r_ad": 10.0 * 0.2 * 0.25 * 0.02,
        "r_b1": 10.0 * 0.3 * 0.5 * 0.03,
        "r_c1": 10.0 * 0.4 * 0.5 * 0.6 * 0.04,
        "r_m1": 11.0 * 0.12 * 0.5 * 0.6 * 0.05,
        "r_u": 13.0 * 0.14 * 0.5 * 0.06,
        "r_v1": 13.0 * 0.16 * 0.5 * 0.07,
        "r_w1": 13.0 * 0.18 * 0.5 * 0.6 * 0.08,
        "r_z1": 17.0 * 0.2 * 0.5 * 0.6 * 0.09,
    }
    assert components == pytest.approx(expected)

    partial = calculate_r1_table3_components(
        n_d=10.0,
        p_at=0.1,
        p_ad=None,
        p_b=0.3,
        p_c=None,
        p_p=0.5,
        p_e=None,
        l_at=0.01,
        l_ad=0.02,
        l_b1=0.03,
        l_c1=0.04,
    )
    assert partial["r_at"] == pytest.approx(10.0 * 0.1 * 0.5 * 0.01)
    assert partial["r_b1"] == pytest.approx(10.0 * 0.3 * 0.5 * 0.03)
    assert partial["r_ad"] is None
    assert partial["r_c1"] is None
