"""Physics and regression tests for TouchStepEngine (Step 1.3: C2; updated for H9-B4)."""

import itertools
import math

import pytest
from aegislps_engine.touch_step import TouchStepAssessmentInput, TouchStepEngine

EXPECTED_MITIGATION_WARNING = (
    "Mitigation flags are recommendations only. Any reduction credit requires "
    "engineer verification and is NOT applied in this calculation."
)

_BASE_TS_KWARGS = {
    "lps_class": "I",
    "soil_resistivity_ohm_m": 100.0,
    "surface_layer_material": "bare_soil",
    "fault_duration_s": 0.05,
    "body_weight_kg": 70.0,
    "peak_impulse_current_ka": 100.0,
    "down_conductor_radius_m": 0.005,
}


def test_gpr_and_equivalent_radius_required():
    """5.1: Missing or non-positive GPR / equivalent radius raises ValueError at model construction."""
    with pytest.raises(ValueError, match="earth_potential_rise_v"):
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            electrode_equivalent_radius_m=2.0,
        )

    with pytest.raises(ValueError, match="electrode_equivalent_radius_m"):
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            earth_potential_rise_v=10000.0,
        )

    with pytest.raises(ValueError, match="-50"):
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            earth_potential_rise_v=-50.0,
            electrode_equivalent_radius_m=2.0,
        )

    with pytest.raises(ValueError, match="0.0"):
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            earth_potential_rise_v=10000.0,
            electrode_equivalent_radius_m=0.0,
        )


def test_manual_hemispherical_prospective_voltages():
    """5.2: GPR=10000 V, r_e=2.0 m -> U_touch,prosp=3333.333 V, U_step,prosp=3333.333 V (within 0.1 V).

    Step convention (IEEE Std 80-2013 Clause 16.5.2): the maximum step voltage occurs
    over 1 m beginning at the perimeter conductor/electrode, i.e. V(0) - V(1) with
    V(0) = GPR. For the hemispherical model this equals the touch prospective voltage.
    The former V(1) - V(2) = 1666.667 V understated the maximum (audit D2).
    """
    engine = TouchStepEngine()
    gpr = 10000.0
    r_e = 2.0
    res = engine.evaluate(
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            earth_potential_rise_v=gpr,
            electrode_equivalent_radius_m=r_e,
        )
    )

    v_1 = gpr * r_e / (r_e + 1.0)
    expected_touch = gpr - v_1  # 3333.333... V
    expected_step = gpr - v_1  # V(0) - V(1) = 3333.333... V (maximum 1 m step at perimeter)

    assert res.prospective_touch_voltage_v == pytest.approx(expected_touch, abs=0.1)
    assert res.prospective_step_voltage_v == pytest.approx(expected_step, abs=0.1)


def test_surface_derating_cs_closed_form_and_guards():
    """5.3: IEEE 80 Eq. 27 closed-form C_s = 0.700 for rho=100, rho_s=3000, h_s=0.1, guard at rho_s=rho, and rejection of non-positive inputs."""
    cs = TouchStepEngine.calculate_surface_derating_cs(
        rho_soil=100.0, rho_surface=3000.0, h_surface_m=0.1
    )
    assert cs == pytest.approx(0.700, abs=1e-3)

    assert TouchStepEngine.calculate_surface_derating_cs(100.0, 100.0, 0.1) == 1.0
    with pytest.raises(ValueError, match="rho_surface"):
        TouchStepEngine.calculate_surface_derating_cs(100.0, 0.0, 0.1)
    with pytest.raises(ValueError, match="h_surface_m"):
        TouchStepEngine.calculate_surface_derating_cs(100.0, 3000.0, 0.0)


def test_tolerable_limit_formula_oracle():
    """5.4: Tolerable touch/step limits match analytical IEEE 80 / Dalziel equations within 0.1 V."""
    engine = TouchStepEngine()
    t_f = 0.05
    rho_s = 100.0
    c_s = 1.0

    # Independent oracle: IEEE Std 80-2013 Eqs. (30)/(31): touch uses
    # 1.5*C_s*rho_s and step uses 6.0*C_s*rho_s. The 1.5 term is the
    # parallel combination of two 3*C_s*rho_s foot resistances; 5.1 is a
    # different Thevenin-circuit coefficient in the OCR extract.
    k_t_70 = 0.157 / math.sqrt(t_f)
    expected_touch_70 = (1000.0 + 1.5 * c_s * rho_s) * k_t_70
    expected_step_70 = (1000.0 + 6.0 * c_s * rho_s) * k_t_70

    res_70 = engine.evaluate(
        TouchStepAssessmentInput(
            lps_class="I",
            soil_resistivity_ohm_m=100.0,
            surface_layer_material="bare_soil",
            fault_duration_s=t_f,
            body_weight_kg=70.0,
            peak_impulse_current_ka=100.0,
            down_conductor_radius_m=0.005,
            earth_potential_rise_v=10000.0,
            electrode_equivalent_radius_m=2.0,
        )
    )
    assert res_70.tolerable_touch_voltage_v == pytest.approx(expected_touch_70, abs=0.1)
    assert res_70.tolerable_step_voltage_v == pytest.approx(expected_step_70, abs=0.1)

    k_t_50 = 0.116 / math.sqrt(t_f)
    expected_touch_50 = (1000.0 + 1.5 * c_s * rho_s) * k_t_50
    res_50 = engine.evaluate(
        TouchStepAssessmentInput(
            lps_class="I",
            soil_resistivity_ohm_m=100.0,
            surface_layer_material="bare_soil",
            fault_duration_s=t_f,
            body_weight_kg=50.0,
            peak_impulse_current_ka=100.0,
            down_conductor_radius_m=0.005,
            earth_potential_rise_v=10000.0,
            electrode_equivalent_radius_m=2.0,
        )
    )
    assert res_50.tolerable_touch_voltage_v == pytest.approx(expected_touch_50, abs=0.1)


def test_ieee80_gravel_touch_limit_nonconservative_regression():
    """IEEE 80 touch threshold must use 1.5*C_s*rho_s; this case exceeds it."""
    result = TouchStepEngine().evaluate(
        TouchStepAssessmentInput(
            lps_class="I",
            soil_resistivity_ohm_m=100.0,
            surface_layer_material="gravel_5cm",
            surface_layer_thickness_m=0.1,
            surface_layer_resistivity_ohm_m=3000.0,
            fault_duration_s=0.5,
            body_weight_kg=50.0,
            peak_impulse_current_ka=200.0,
            down_conductor_radius_m=0.005,
            earth_potential_rise_v=5000.0,
            electrode_equivalent_radius_m=2.0,
        )
    )

    cs = 1.0 - 0.09 * (1.0 - 100.0 / 3000.0) / (2.0 * 0.1 + 0.09)
    kt = 0.116 / math.sqrt(0.5)
    expected_touch_limit_v = (1000.0 + 1.5 * cs * 3000.0) * kt
    expected_prospective_touch_v = 5000.0 - 5000.0 * 2.0 / 3.0
    assert cs == pytest.approx(0.7, abs=1e-12)
    assert result.tolerable_touch_voltage_v == pytest.approx(expected_touch_limit_v, abs=0.1)
    assert result.prospective_touch_voltage_v == pytest.approx(
        expected_prospective_touch_v, abs=0.1
    )
    assert result.touch_hazard_controlled is False


def test_mitigation_flags_do_not_change_voltages():
    """5.5: Barrier and fence flags never alter prospective voltages and never apply credit."""
    engine = TouchStepEngine()
    base_kwargs = dict(
        **_BASE_TS_KWARGS,
        earth_potential_rise_v=10000.0,
        electrode_equivalent_radius_m=2.0,
    )

    res_none = engine.evaluate(TouchStepAssessmentInput(**base_kwargs))
    res_barrier = engine.evaluate(
        TouchStepAssessmentInput(has_physical_insulation_barrier=True, **base_kwargs)
    )
    res_fence = engine.evaluate(
        TouchStepAssessmentInput(has_restricted_access_perimeter=True, **base_kwargs)
    )

    assert (
        res_none.prospective_touch_voltage_v
        == res_barrier.prospective_touch_voltage_v
        == res_fence.prospective_touch_voltage_v
    )
    assert (
        res_none.prospective_step_voltage_v
        == res_barrier.prospective_step_voltage_v
        == res_fence.prospective_step_voltage_v
    )
    for res in (res_none, res_barrier, res_fence):
        assert res.mitigation_credit_applied is False


def test_fence_only_scenario_is_not_compliant():
    """5.6: Restricted-access fence flag alone does not turn a 10 kV GPR bare-soil hazard compliant."""
    engine = TouchStepEngine()
    res_fence = engine.evaluate(
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            has_restricted_access_perimeter=True,
            earth_potential_rise_v=10000.0,
            electrode_equivalent_radius_m=2.0,
        )
    )
    assert res_fence.status.startswith("AC_GROUNDING_FAULT_SCREEN_FAIL")
    assert res_fence.touch_hazard_controlled is False
    assert res_fence.step_hazard_controlled is False
    assert res_fence.assessment_scope == (
        "AC grounding-fault screen only: IEEE 80 tolerable limits plus a simplified "
        "hemispherical GPR/equivalent-radius voltage model; not a full IEEE 80 grid design"
    )
    assert "not an IEEE 80 grounding-grid" in res_fence.formula_trace[0]
    assert "lightning surges beyond scope" in res_fence.formula_trace[0]
    assert "compliance verdict" in res_fence.formula_trace[0]
    assert res_fence.lightning_surge_assessment_supported is False
    assert any("lightning surges beyond scope" in note for note in res_fence.formula_trace)


def test_no_zero_by_flag_path():
    """5.7: Prospective touch and step voltages remain strictly positive across all flag combinations."""
    engine = TouchStepEngine()
    for barrier, fence in itertools.product([False, True], repeat=2):
        res = engine.evaluate(
            TouchStepAssessmentInput(
                **_BASE_TS_KWARGS,
                has_physical_insulation_barrier=barrier,
                has_restricted_access_perimeter=fence,
                earth_potential_rise_v=10000.0,
                electrode_equivalent_radius_m=2.0,
            )
        )
        # Hemispherical potential V(x) = GPR * r_e / (r_e + x) for GPR = 10000 V, r_e = 2.0 m:
        # U_touch,prosp = V(0) - V(1) = 10000 - 10000*(2/3) = 3333.3 V;
        # U_step,prosp = V(0) - V(1) = 3333.3 V (IEEE 80 Cl. 16.5.2 perimeter convention).
        assert res.prospective_touch_voltage_v == pytest.approx(3333.3, abs=0.1)
        assert res.prospective_step_voltage_v == pytest.approx(3333.3, abs=0.1)


def test_formula_trace_contains_equations_and_substituted_numbers():
    """5.8 (audit F-01 update): formula_trace records equations and substituted
    numbers for the declared touch-feet and step-stride endpoints, plus the
    declared-convention coincidence disclosure under the defaults."""
    engine = TouchStepEngine()
    res = engine.evaluate(
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            earth_potential_rise_v=10000.0,
            electrode_equivalent_radius_m=2.0,
        )
    )
    assert len(res.formula_trace) > 0

    # Touch-feet potential V(1) with substituted numbers (GPR=10000, r_e=2).
    v1_lines = [line for line in res.formula_trace if line.startswith("V(1) = GPR")]
    assert len(v1_lines) == 1
    assert "10000.00" in v1_lines[0]
    assert "2.0000" in v1_lines[0]
    assert "6666.67" in v1_lines[0]

    # Step stride endpoints V(0) and V(1).
    stride_lines = [line for line in res.formula_trace if "stride endpoints" in line]
    assert len(stride_lines) == 1
    assert "10000.00" in stride_lines[0]
    assert "6666.67" in stride_lines[0]

    # Both prospective values with substituted numbers.
    touch_lines = [line for line in res.formula_trace if line.startswith("U_touch,prosp")]
    step_lines = [line for line in res.formula_trace if line.startswith("U_step,prosp")]
    assert len(touch_lines) == 1
    assert len(step_lines) == 1
    assert "3333.33" in touch_lines[0]
    assert "3333.33" in step_lines[0]

    # Defaults: feet 1 m + stride from the surface coincide on a hemisphere;
    # the trace must disclose this rather than present two aliased numbers.
    coincidence = [line for line in res.formula_trace if "Declared-convention coincidence" in line]
    assert len(coincidence) == 1


def test_step_voltage_is_maximum_1m_difference_beginning_at_perimeter():
    """D2 oracle (IEEE Std 80-2013 Cl. 16.5.2): prospective step = max_x [V(x) - V(x+1)] = V(0) - V(1).

    Independent oracle: for the hemispherical distribution the 1 m potential
    difference D(x) = V(x) - V(x+1) is strictly decreasing in x, so its maximum is
    at x = 0 (the electrode perimeter). The engine must return that maximum, not
    V(1) - V(2). Audit reference case: GPR=1000 V, r_e=0.5 m, bare soil rho=200,
    t_f=0.5 s, 50 kg -> k_t=0.116/sqrt(0.5)=0.164049; U_touch,tol=(1000+1.5*1*200)*k_t=213.26 V
    (IEEE 80-2013 Eq. 30; 5.1 is the distinct Thevenin touch-circuit coefficient),
    U_step,tol=(1000+6*1*200)*k_t=360.90 V,
    V(0)=1000, V(1)=333.33, V(2)=200 -> true max step 666.67 V > 360.90 V,
    so the step hazard must be reported NOT controlled (the old V(1)-V(2)=133.3 V
    convention wrongly reported it controlled).
    """
    engine = TouchStepEngine()
    res = engine.evaluate(
        TouchStepAssessmentInput(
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
    )
    # IEEE 80-2013 Eq. (30): (1000 + 1.5*Cs*rho_s)*k_t
    # = (1000 + 300) * 0.116/sqrt(0.5) = 213.26 V.
    assert res.tolerable_touch_voltage_v == pytest.approx(213.3, abs=0.1)
    assert res.tolerable_step_voltage_v == pytest.approx(360.9, abs=0.1)
    assert res.prospective_step_voltage_v == pytest.approx(666.7, abs=0.1)
    assert res.prospective_touch_voltage_v == pytest.approx(666.7, abs=0.1)
    assert res.step_hazard_controlled is False
    assert res.touch_hazard_controlled is False
    assert res.step_safety_margin_v < 0.0

    # Independent sweep: D(x) decreasing, maximum at x=0 equals engine value.
    gpr, r_e = 1000.0, 0.5

    def v(x: float) -> float:
        return gpr * r_e / (r_e + x)

    diffs = [v(x) - v(x + 1.0) for x in (0.0, 0.25, 0.5, 1.0, 2.0, 5.0)]
    assert diffs == sorted(diffs, reverse=True)
    assert diffs[0] == pytest.approx(res.prospective_step_voltage_v, abs=0.1)
    # Old (wrong) convention value for contrast:
    assert v(1.0) - v(2.0) == pytest.approx(133.3, abs=0.1)


def test_mitigation_warning_exact_text_in_all_results():
    """5.9: Exact mitigation warning string appears in every result."""
    engine = TouchStepEngine()
    for barrier, fence in itertools.product([False, True], repeat=2):
        res = engine.evaluate(
            TouchStepAssessmentInput(
                **_BASE_TS_KWARGS,
                has_physical_insulation_barrier=barrier,
                has_restricted_access_perimeter=fence,
                earth_potential_rise_v=10000.0,
                electrode_equivalent_radius_m=2.0,
            )
        )
        assert res.mitigation_warning == EXPECTED_MITIGATION_WARNING


def test_cs_clamp_is_disclosed_never_silent():
    """KNOWN_ISSUES H9-a: the C_s engineering guards must disclose, not silently substitute.

    IEEE Std 80-2013 Clause 7.4: Eq. (27) applies where the surface layer is MORE
    resistive than the soil (C_s < 1). Where the surface is more CONDUCTIVE
    (rho_s < rho) the reflection factor is positive and Eq. (27) yields C_s > 1,
    but the clause states the equation "is not applicable for top layer
    resistivity lower than the bottom layer resistivity". The engine caps C_s at
    1.0 (the safe direction) and must SAY so.
    """
    engine = TouchStepEngine()

    def run(material: str, rho_surface: float | None) -> object:
        return engine.evaluate(
            TouchStepAssessmentInput(
                lps_class="I",
                soil_resistivity_ohm_m=100.0,
                surface_layer_material=material,
                surface_layer_resistivity_ohm_m=rho_surface,
                surface_layer_thickness_m=0.1,
                fault_duration_s=0.5,
                body_weight_kg=70.0,
                peak_impulse_current_ka=100.0,
                down_conductor_radius_m=0.01,
                earth_potential_rise_v=1000.0,
                electrode_equivalent_radius_m=0.5,
            )
        )

    # Conductive layer: raw C_s = 1 - 0.09*(1 - 100/50)/(2*0.1+0.09) = 1.3103 -> clamped.
    clamped = run("concrete", 50.0)
    raw = 1.0 - 0.09 * (1.0 - 100.0 / 50.0) / (2.0 * 0.1 + 0.09)
    assert raw == pytest.approx(1.3103, abs=1e-4)
    assert clamped.surface_derating_factor_cs == 1.0
    assert clamped.cs_clamp_note is not None
    assert "clamped from 1.3103 to 1.000" in clamped.cs_clamp_note
    assert "not applicable for top layer resistivity lower" in clamped.cs_clamp_note
    assert any(t.startswith("C_s guard:") for t in clamped.formula_trace)
    assert any("not applicable" in t for t in clamped.formula_trace)

    # Resistive layer: legitimate derating, no clamp, no note.
    derated = run("gravel_5cm", 3000.0)
    assert derated.surface_derating_factor_cs == pytest.approx(0.7, abs=1e-3)
    assert derated.cs_clamp_note is None
    assert not any(t.startswith("C_s guard:") for t in derated.formula_trace)

    # Slightly conductive but still C_s < 1: no clamp.
    mild = run("concrete", 200.0)
    assert mild.surface_derating_factor_cs == pytest.approx(0.845, abs=1e-3)
    assert mild.cs_clamp_note is None

    # Bare soil: C_s = 1 identically, no clamp note.
    bare = run("bare_soil", None)
    assert bare.surface_derating_factor_cs == 1.0
    assert bare.cs_clamp_note is None

    # The clamp must never RAISE C_s above 1 nor lower a valid derating below it.
    for rho_s in (10.0, 50.0, 99.0, 200.0, 1000.0, 10000.0):
        res = run("concrete", rho_s)
        assert 0.1 <= res.surface_derating_factor_cs <= 1.0
        if res.surface_derating_factor_cs < 1.0:
            # A genuine derating must equal the raw Eq. (27) value (unclamped).
            # The result field is reported to 3 dp, hence the 5e-4 tolerance.
            expected = 1.0 - 0.09 * (1.0 - 100.0 / rho_s) / (2.0 * 0.1 + 0.09)
            assert res.surface_derating_factor_cs == pytest.approx(expected, abs=5e-4)


def test_cs_lower_clamp_note_mechanism():
    """The 0.1 lower bound is unreachable for Eq. (27) but its disclosure path works."""
    clamped, note = TouchStepEngine._clamp_cs(0.05, 100.0, 5000.0, 0.1)
    assert clamped == 0.1
    assert note is not None and "0.05" in note and "0.100" in note
    # Normal values pass through untouched with no note.
    assert TouchStepEngine._clamp_cs(0.7, 100.0, 3000.0, 0.1) == (0.7, None)
    assert TouchStepEngine._clamp_cs(1.0, 100.0, 100.0, 0.1) == (1.0, None)


def test_f01_declared_conventions_make_touch_and_step_distinct():
    """Audit F-01: touch/step are computed from their own declared endpoints,
    not aliased. Hemisphere oracle GPR=10000, r_e=2: V(x)=10000*2/(2+x).
    Touch feet at 1 m: 10000 - V(1) = 3333.33. Step stride [3,4] m:
    V(3)-V(4) = 4000 - 3333.33 = 666.67 (audit's independent check class)."""
    engine = TouchStepEngine()
    res = engine.evaluate(
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            earth_potential_rise_v=10000.0,
            electrode_equivalent_radius_m=2.0,
            step_stride_start_m=3.0,
        )
    )
    assert res.prospective_touch_voltage_v == pytest.approx(3333.3, abs=0.1)
    assert res.prospective_step_voltage_v == pytest.approx(666.7, abs=0.1)
    assert res.prospective_step_voltage_v != res.prospective_touch_voltage_v
    assert "3" in res.prospective_step_basis
    # Non-default conventions: no coincidence disclosure line.
    assert not any("Declared-convention coincidence" in line for line in res.formula_trace)


def test_f01_gpr_computed_from_fault_current_and_resistance():
    """Audit F-01: GPR = I * R_earth path. 500 A * 20 ohm = 10000 V; same
    prospective values as the declared-GPR oracle above."""
    engine = TouchStepEngine()
    res = engine.evaluate(
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            fault_current_a=500.0,
            earth_resistance_ohm=20.0,
            electrode_equivalent_radius_m=2.0,
        )
    )
    assert res.gpr_source == "computed_I_times_R"
    assert res.prospective_touch_voltage_v == pytest.approx(3333.3, abs=0.1)


def test_f01_declared_gpr_wins_and_ir_crosscheck_disclosed():
    """Both paths supplied: declared GPR used, I*R disclosed, no silent pick."""
    engine = TouchStepEngine()
    res = engine.evaluate(
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            earth_potential_rise_v=10000.0,
            fault_current_a=500.0,
            earth_resistance_ohm=10.0,
            electrode_equivalent_radius_m=2.0,
        )
    )
    assert res.gpr_source == "declared_input"
    assert res.prospective_touch_voltage_v == pytest.approx(3333.3, abs=0.1)
    assert any("Cross-check" in line and "5000" in line for line in res.formula_trace)


def test_f01_incomplete_gpr_paths_rejected():
    """Neither GPR nor the full I/R pair: rejected, never a silent zero."""
    with pytest.raises(ValueError, match="fault_current_a"):
        TouchStepAssessmentInput(
            **_BASE_TS_KWARGS,
            fault_current_a=500.0,
            electrode_equivalent_radius_m=2.0,
        )


def test_f08_cs_applicability_flag_distinguishes_cap_from_evaluation():
    """Audit F-08: rho_s < rho -> Eq. (27) inapplicable per IEEE 80 Cl. 7.4;
    reported C_s = 1.0 must be flagged as the cap, not an evaluation."""
    engine = TouchStepEngine()
    capped_kwargs = {
        **_BASE_TS_KWARGS,
        "surface_layer_material": "concrete",
        "surface_layer_resistivity_ohm_m": 50.0,
        "surface_layer_thickness_m": 0.1,
        "earth_potential_rise_v": 1000.0,
        "electrode_equivalent_radius_m": 1.0,
    }
    capped = engine.evaluate(TouchStepAssessmentInput(**capped_kwargs))
    assert capped.cs_eq27_applicable is False
    assert capped.surface_derating_factor_cs == 1.0
    assert capped.cs_clamp_note is not None
    assert any("cs_eq27_applicable = False" in line for line in capped.formula_trace)

    evaluated_kwargs = {
        **_BASE_TS_KWARGS,
        "surface_layer_material": "gravel_5cm",
        "surface_layer_resistivity_ohm_m": 3000.0,
        "surface_layer_thickness_m": 0.1,
        "earth_potential_rise_v": 1000.0,
        "electrode_equivalent_radius_m": 1.0,
    }
    evaluated = engine.evaluate(TouchStepAssessmentInput(**evaluated_kwargs))
    assert evaluated.cs_eq27_applicable is True
    assert evaluated.surface_derating_factor_cs < 1.0
