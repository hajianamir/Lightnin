import json
import math

import pytest
from aegislps_engine.comprehensive_risk import (
    ComprehensiveRisk2024Engine,
    ComprehensiveRiskInput,
    IncomingServiceLine,
)
from aegislps_engine.peec_thermal import (
    ConductorStressResult,
    ConductorThermalProperties,
    PEECThermalEngine,
    SkewSegment3D,
)
from aegislps_geometry.mesh_rolling_sphere import (
    ArbitraryMeshRollingSphereEngine,
    MeshRollingSphereInput,
    TriangleFace,
)
from pydantic import ValidationError


def test_neumann_mutual_inductance_parallel_segments():
    # Two parallel conductors of length L = 5 m spaced d = 0.5 m apart.
    # Elementary closed-form evaluation of the filament double integral in docs/35 §3.2
    # (formula and source to be confirmed by owner):
    # M = (mu_0 / (2*pi)) * [L * asinh(L / d) - sqrt(L^2 + d^2) + d]
    #   = 2e-7 * [5 * asinh(10) - sqrt(25.25) + 0.5] = 2.093235388186e-06 H.
    seg_1 = SkewSegment3D(start=(0, 0, 0), end=(5, 0, 0))
    seg_2 = SkewSegment3D(start=(0, 0.5, 0), end=(5, 0.5, 0))

    m_val = PEECThermalEngine.calculate_mutual_inductance_neumann(seg_1, seg_2)
    assert m_val == pytest.approx(2.093235388186e-06, rel=1e-6)


def test_neumann_touching_and_overlapping_collinear_segments_raise_value_error():
    """Step 3.4 (M2, A-b): touching or overlapping collinear filaments diverge logarithmically."""
    seg_base = SkewSegment3D(start=(0.0, 0.0, 0.0), end=(10.0, 0.0, 0.0))
    divergent_partners = [
        # Parallel collinear sharing endpoint (10, 0, 0)
        SkewSegment3D(start=(10.0, 0.0, 0.0), end=(20.0, 0.0, 0.0)),
        # Anti-parallel collinear sharing endpoint (10, 0, 0)
        SkewSegment3D(start=(20.0, 0.0, 0.0), end=(10.0, 0.0, 0.0)),
        # Overlapping collinear segments
        SkewSegment3D(start=(5.0, 0.0, 0.0), end=(15.0, 0.0, 0.0)),
        # Coincident collinear segment
        SkewSegment3D(start=(0.0, 0.0, 0.0), end=(10.0, 0.0, 0.0)),
    ]
    for seg_other in divergent_partners:
        with pytest.raises(ValueError, match="logarithmic divergence"):
            PEECThermalEngine.calculate_mutual_inductance_neumann(seg_base, seg_other)


@pytest.mark.parametrize(
    ("spacing_m", "ref_40pt_h"),
    [
        # Converged 40-point adaptive Gauss-Legendre reference values for L = 10 m
        # parallel filaments (agreeing to 12 significant digits with exact analytical
        # antiderivative (mu_0 / (2*pi)) * [L * asinh(L/d) - sqrt(L^2 + d^2) + d]):
        (0.01, 1.320380441908e-05),
        (0.10, 8.616584733721e-06),
        (1.00, 4.186470776372e-06),
    ],
)
def test_neumann_parallel_10m_matches_40pt_reference_within_1e6(
    spacing_m: float, ref_40pt_h: float
):
    """Step 3.4 (M2, A-c & B-c): 10 m parallel filaments at 1 cm, 10 cm, 1 m within 1e-6 rel."""
    seg_1 = SkewSegment3D(start=(0.0, 0.0, 0.0), end=(10.0, 0.0, 0.0))
    seg_2 = SkewSegment3D(start=(0.0, spacing_m, 0.0), end=(10.0, spacing_m, 0.0))

    m_10 = PEECThermalEngine.calculate_mutual_inductance_neumann(seg_1, seg_2, num_gauss_points=10)
    m_20 = PEECThermalEngine.calculate_mutual_inductance_neumann(seg_1, seg_2, num_gauss_points=20)
    m_40 = PEECThermalEngine.calculate_mutual_inductance_neumann(seg_1, seg_2, num_gauss_points=40)

    assert m_10 == pytest.approx(ref_40pt_h, rel=1e-6)
    assert m_20 == pytest.approx(ref_40pt_h, rel=1e-6)
    assert m_40 == pytest.approx(ref_40pt_h, rel=1e-6)
    assert abs(m_20 - m_40) / abs(m_40) < 1e-6


def test_neumann_collinear_1mm_gap_and_noncollinear_crossing_converge():
    """Step 3.4 (M2): 1 mm collinear gap and non-collinear crossing/shared-vertex filaments."""
    # (iv) Two 10 m collinear segments separated by a 1 mm gap:
    # Exact analytical integral of 1e-7 * int_0^10 int_{10.001}^{20.001} dx dy / (y - x)
    # = 1e-7 * (20.001 * ln(20.001) - 2 * 10.001 * ln(10.001) + 0.001 * ln(0.001))
    seg_c1 = SkewSegment3D(start=(0.0, 0.0, 0.0), end=(10.0, 0.0, 0.0))
    seg_c2 = SkewSegment3D(start=(10.001, 0.0, 0.0), end=(20.001, 0.0, 0.0))
    m_gap_10 = PEECThermalEngine.calculate_mutual_inductance_neumann(
        seg_c1, seg_c2, num_gauss_points=10
    )
    m_gap_20 = PEECThermalEngine.calculate_mutual_inductance_neumann(
        seg_c1, seg_c2, num_gauss_points=20
    )
    m_gap_40 = PEECThermalEngine.calculate_mutual_inductance_neumann(
        seg_c1, seg_c2, num_gauss_points=40
    )
    assert m_gap_10 == pytest.approx(1.385342634301e-06, rel=1e-6)
    assert abs(m_gap_20 - m_gap_40) / abs(m_gap_40) < 1e-6

    # (iii) Two 10 m non-collinear segments crossing at their midpoint at 60 deg
    # (including odd num_gauss_points=11 where single-panel Gauss hits s=t=0.5):
    half_h = 2.5 * math.sqrt(3.0)
    seg_x1 = SkewSegment3D(start=(-5.0, 0.0, 0.0), end=(5.0, 0.0, 0.0))
    seg_x2 = SkewSegment3D(start=(-2.5, -half_h, 0.0), end=(2.5, half_h, 0.0))
    m_cross_10 = PEECThermalEngine.calculate_mutual_inductance_neumann(
        seg_x1, seg_x2, num_gauss_points=10
    )
    m_cross_11 = PEECThermalEngine.calculate_mutual_inductance_neumann(
        seg_x1, seg_x2, num_gauss_points=11
    )
    m_cross_40 = PEECThermalEngine.calculate_mutual_inductance_neumann(
        seg_x1, seg_x2, num_gauss_points=40
    )
    assert m_cross_10 == pytest.approx(1.86626404e-06, rel=1e-6)
    assert m_cross_11 == pytest.approx(1.86626404e-06, rel=1e-6)
    assert m_cross_40 == pytest.approx(1.86626404e-06, rel=1e-6)

    # Non-collinear 0.1 m segments sharing endpoint (0, 0, 0) at 60 deg:
    # Exact analytical integral = (mu_0 / (4*pi)) * L * cos(60 deg) * 2 * ln(3) = 1e-7 * 0.1 * ln(3)
    seg_v1 = SkewSegment3D(start=(0.0, 0.0, 0.0), end=(0.1, 0.0, 0.0))
    seg_v2 = SkewSegment3D(start=(0.0, 0.0, 0.0), end=(0.05, 0.05 * math.sqrt(3.0), 0.0))
    m_vert = PEECThermalEngine.calculate_mutual_inductance_neumann(seg_v1, seg_v2)
    assert m_vert == pytest.approx(1.098612288668e-08, rel=1e-6)


def test_conductor_adiabatic_heating_and_lorentz_force():
    props = ConductorThermalProperties(
        material="copper", cross_section_mm2=50.0, initial_temperature_c=20.0
    )
    res = PEECThermalEngine.evaluate_thermal_and_electrodynamic_stress(
        props, lps_class="I", parallel_conductor_spacing_m=0.1
    )

    # Ampère parallel-filament force per unit length (docs/35 §3.2) for IEC 62305-1:2024
    # Table C.1 Class I peak current I = 200 kA split equally across two paths (i_1 = i_2 = 100 kA)
    # at d = 0.1 m: F/L = (mu_0 / (2*pi)) * i_1 * i_2 / d = 2e-7 * (1e5)^2 / 0.1 = 20000.0 N/m.
    # D-008/D-009: without caller-supplied limits there is NO pass/fail verdict.
    assert res.thermal_stress_safe is None
    assert res.max_permitted_temp_c is None
    assert res.recommended_fastener_spacing_m is None
    assert res.status == "TEMPERATURE_RISE_ONLY_NO_LIMIT_SUPPLIED"
    assert res.peak_repulsive_force_n_per_m == pytest.approx(20000.0, rel=1e-6)

    # Independent oracle for Eq. (D.7) with Table D.2 copper constants:
    # W/R = 10 MJ/ohm (Table C.1, Class I), q = 50 mm2, rho_0 = 17.8e-9,
    # alpha = 3.92e-3, gamma = 8920, C_w = 385, theta_0 = 20 degC.
    w_r = 10.0e6
    q_m2 = 50.0e-6
    exponent = (w_r * 3.92e-3 * 17.8e-9) / ((q_m2**2) * 8920.0 * 385.0)
    expected_rise = (1.0 / 3.92e-3) * (math.exp(exponent) - 1.0)
    # Result field is rounded to 0.1 K.
    assert res.adiabatic_temp_rise_delta_theta_k == pytest.approx(expected_rise, abs=0.05)
    assert res.final_temperature_c == pytest.approx(20.0 + expected_rise, abs=0.05)

    # With an explicit caller-supplied limit the verdict becomes calculable.
    res_limited = PEECThermalEngine.evaluate_thermal_and_electrodynamic_stress(
        props,
        lps_class="I",
        parallel_conductor_spacing_m=0.1,
        max_permitted_temperature_c=10_000.0,
        fastener_holder_capacity_n=500.0,
    )
    assert res_limited.thermal_stress_safe is True
    assert res_limited.status == "WITHIN_USER_SUPPLIED_LIMIT"
    assert res_limited.max_permitted_temp_c == 10_000.0
    assert res_limited.recommended_fastener_spacing_m is not None


def test_f04_table_d3_steel_rows_reproduced_by_eq_d7():
    """Audit F-04 REFUTED by recomputation (2026-12-26): the audit claimed the
    engine's steel constants cannot reproduce IEC 62305-1 Table D.3 (211 K at
    25 mm^2 / 2.5 MJ/ohm; 912 K at 16 mm^2 / 10 MJ/ohm). Independent Eq. (D.7)
    evaluation with Table D.2 steel constants (rho_0 = 120e-9, alpha = 6.5e-3,
    gamma = 7700, C_w = 469) gives exactly the printed rises, and the engine
    agrees. The audit's 56 K figure is the COPPER row at 25 mm^2. These rows
    pin the steel constants so the claim stays refuted-or-caught either way.
    (Class II W/R = 5.6 MJ/ohm at 25 mm^2 -> 911.7 K, also pinned.)"""
    cases = [
        # (cross_section_mm2, lps_class, printed rise K)
        (25.0, "III", 211.0),
        (25.0, "II", 912.0),
        (16.0, "III", 1114.0),
    ]
    w_over_r = {"II": 5.6e6, "III": 2.5e6}
    for q_mm2, lps_class, printed_k in cases:
        q_m2 = q_mm2 * 1e-6
        exponent = (w_over_r[lps_class] * 6.5e-3 * 120e-9) / ((q_m2**2) * 7700.0 * 469.0)
        expected_rise = (1.0 / 6.5e-3) * (math.exp(exponent) - 1.0)
        assert expected_rise == pytest.approx(printed_k, abs=1.0)

        res = PEECThermalEngine.evaluate_thermal_and_electrodynamic_stress(
            ConductorThermalProperties(
                material="steel", cross_section_mm2=q_mm2, initial_temperature_c=20.0
            ),
            lps_class=lps_class,
            parallel_conductor_spacing_m=0.1,
        )
        assert res.adiabatic_temp_rise_delta_theta_k == pytest.approx(expected_rise, abs=0.05)


@pytest.mark.parametrize(
    ("material", "cross_section_mm2"),
    [("steel", 1.0), ("steel", 0.5), ("copper", 0.1), ("aluminium", 0.05)],
)
def test_d044_eq_d7_overflow_raises_domain_error(material, cross_section_mm2):
    """D-044/A-01 (2026-12-23 audit): cross-sections far below IEC 62305-1
    Table A.4 minima overflowed Eq. (D.7) to inf. The engine must raise a
    domain ValueError naming Table A.4, never return inf."""
    props = ConductorThermalProperties(material=material, cross_section_mm2=cross_section_mm2)
    with pytest.raises(ValueError, match="Table A.4"):
        PEECThermalEngine.evaluate_thermal_and_electrodynamic_stress(
            props, lps_class="I", parallel_conductor_spacing_m=0.5
        )


def test_d044_steel_16_mm2_class_i_finite_and_json_serializable():
    """Remainder of D-044: the finite-but-large Eq. (D.7) result at steel
    16 mm^2 / Class I (~7.1e5 K, exponent ~8.4) stays calculable and the
    result model must serialize under strict JSON (allow_nan=False)."""
    res = PEECThermalEngine.evaluate_thermal_and_electrodynamic_stress(
        ConductorThermalProperties(material="steel", cross_section_mm2=16.0),
        lps_class="I",
        parallel_conductor_spacing_m=0.5,
    )
    assert math.isfinite(res.adiabatic_temp_rise_delta_theta_k)
    json.dumps(res.model_dump(), allow_nan=False)


def test_d044_result_model_rejects_non_finite_values():
    """D-044: ConductorStressResult now carries allow_inf_nan=False like its
    input model, so inf/nan can never pass validation silently."""
    with pytest.raises(ValidationError):
        ConductorStressResult(
            material="steel",
            cross_section_mm2=50.0,
            action_integral_w_over_r_mj_per_ohm=10.0,
            adiabatic_temp_rise_delta_theta_k=math.inf,
            final_temperature_c=math.inf,
            peak_repulsive_force_n_per_m=1.0,
            status="X",
        )


def test_fastener_pitch_never_exceeds_holder_capacity():
    """D-025: pitch <= F_holder / (F/L); the former 0.2 m floor raised it 16-fold."""
    props = ConductorThermalProperties(material="copper", cross_section_mm2=50.0)

    def evaluate(spacing_m: float, capacity_n: float):
        return PEECThermalEngine.evaluate_thermal_and_electrodynamic_stress(
            props,
            lps_class="I",
            parallel_conductor_spacing_m=spacing_m,
            fastener_holder_capacity_n=capacity_n,
        )

    # Hand calculation: 2e-7 * (1e5 A)^2 / 0.05 m = 40 000 N/m; 500 N / 40 000 N/m = 0.0125 m.
    result = evaluate(0.05, 500.0)
    assert result.peak_repulsive_force_n_per_m == pytest.approx(40_000.0, rel=1e-6)
    assert result.recommended_fastener_spacing_m == pytest.approx(0.0125, rel=1e-9)
    assert any("0.0125 m" in text for text in result.engineering_insights)

    for spacing_m in (0.03, 0.05, 0.07, 0.3, 5.0):
        for capacity_n in (0.5, 137.0, 500.0, 50_000.0):
            result = evaluate(spacing_m, capacity_n)
            pitch_m = result.recommended_fastener_spacing_m
            force_n_per_m = 2e-7 * 1e5**2 / spacing_m
            assert 0.0 < pitch_m <= 1.0
            assert pitch_m * force_n_per_m <= capacity_n * (1.0 + 1e-9)


def test_arbitrary_mesh_rolling_sphere_protection():
    engine = ArbitraryMeshRollingSphereEngine()

    # 2 roof triangles, one protected under rod at (0, 0, 20), one far away
    triangles = [
        TriangleFace(id="tri-near", v0=(0, 0, 15), v1=(2, 0, 15), v2=(1, 2, 15)),
        TriangleFace(id="tri-far", v0=(40, 40, 15), v1=(42, 40, 15), v2=(41, 42, 15)),
    ]
    tips = [(0.0, 0.0, 20.0)]  # 5m rod above roof at z=15m

    res = engine.evaluate_mesh_protection(
        MeshRollingSphereInput(sphere_radius_m=20.0, triangles=triangles, air_termination_tips=tips)
    )

    assert res.evaluated_faces_count == 2
    assert res.unprotected_faces_count == 2
    assert res.coverage_percentage == 0.0
    assert res.face_clearances[0].is_protected is False
    assert res.face_clearances[0].status == "PARTIALLY_EXPOSED"
    assert res.face_clearances[1].is_protected is False
    assert res.face_clearances[1].status == "EXPOSED"


def test_comprehensive_risk_2024_8_components():
    engine = ComprehensiveRisk2024Engine()
    inp = ComprehensiveRiskInput(
        structure_length_m=40.0,
        structure_width_m=25.0,
        structure_height_m=15.0,
        ng_flashes_per_km2_year=2.5,
        environmental_cd=1.0,
        lps_class="I",
        fire_risk_rf=0.01,
        has_coordinated_spd=True,
        has_tws_early_warning=True,
        equipment_exposure_hours_per_year=8760.0,
        internal_system_c_ld=1.0,
        loss_category="normal",  # Test fixture assumption: normal-loss structure. Not a default.
        incoming_lines=[IncomingServiceLine(service_type="aerial_power", line_length_m=500.0)],
    )
    res = engine.evaluate_risk(inp)

    comp = res.risk_components
    # IEC 62305-2:2024 Annex A & Tables B.3-B.7, C.2 (t_z/8760 = 1.0):
    # A_D = 40*25 + 6*15*65 + 9*pi*225 = 1000 + 5850 + 2025*pi = 13211.7251 m^2
    # N_SG = 2*N_G = 5 strike-points/km²/year by Annex A.1 NOTE 1 (provider k unavailable);
    # N_D = 5 * A_D * 1e-6 = 0.066058625618 /yr.
    # P_B = 1.0 * 0.02 * 1.0 * 0.01 = 2e-4, L_F1("normal") = 5e-2 -> R_B = 6.6058625618e-7
    # P_SPD("I", S1) = 0.01, L_O1("normal") = 5e-4 -> R_C = 3.3029312809e-7
    assert res.collection_area_ad_structure_m2 == pytest.approx(13211.7, abs=0.1)
    assert comp.r_b_physical_damage == pytest.approx(6.6058625618e-7, rel=1e-6)
    assert comp.r_c_internal_surges == pytest.approx(3.3029312809e-7, rel=1e-6)
    # R_A = N_D * P_AT * L_T, not P_LPS with a standalone legacy C_TWS.
    # Eq. (B.2): Class I P_LPS=0.02, concrete r_t=0.01, and no TWS product data
    # means P_am=1 and P_TWS=1, hence P_AT=2e-4. L_T=1e-2.
    # N_D = 2 * 2.5 * 13211.7251 * 1e-6 = 0.066058625618 /yr.
    assert res.p_at_touch_step == pytest.approx(2e-4, rel=1e-15)
    assert comp.r_a_touch_step == pytest.approx(0.066058625618 * 2e-4 * 1e-2, rel=1e-6)
    # Service-line term R_U uses A_L = 40 * L (Eq. A.10, aerial power) = 20000 m²;
    # this legacy service-line multiplier remains separately disclosed as unresolved.
    # No TWS performance values were supplied, so the old C_TWS=0.2 credit is not applied.
    assert res.collection_area_al_services_m2 == pytest.approx(20000.0, abs=0.1)
    # D-002: R_U is NOT CALCULABLE (None) until its Annex B probabilities
    # (P_U, P_PU) are implemented; the pre-fix engine reported a fabricated
    # value from a fixed 0.5 multiplier (original assertion retained in
    # DEFECT_REGISTER D-002).
    assert comp.r_u_touch_voltage_service is None
    assert comp.r_m_magnetic_pulse is None
    assert comp.r_v_physical_damage_service is None
    assert comp.r_w_internal_surges_service is None
    assert comp.r_z_incoming_telecom is None
    # Omitted Table 3 components are unknown, not zero; no partial total is exposed.
    assert comp.total_risk_r1 is None
    assert comp.is_r1_acceptable is None
    assert comp.is_r1_acceptable is None
    assert res.risk_assessment_complete is False
    assert res.status == "INDETERMINATE (unverified Annex A/B factors)"
    # Disclosure must still call out the pre-fix fabricated multipliers (D-002)
    # and the NOT CALCULABLE replacement.
    assert any("0.1/0.5/0.2 multipliers" in note for note in res.calculation_notes)
    assert any("NOT CALCULABLE" in note for note in res.calculation_notes)
