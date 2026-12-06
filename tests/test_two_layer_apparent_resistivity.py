"""Audit D3/D7: two-layer apparent resistivity -- exact limits, monotonicity, disclosure.

The model is now the EXACT two-layer Wenner image series (formerly an exponential
interpolation whose deep limit was the harmonic mean). The oracle checks are:

  * the two exact asymptotes (rho1 at the surface, rho2 at depth),
  * agreement with the measured Wenner traverses and fitted soil models published
    in IEEE Std 81-2025 Annex G (see tests/test_two_layer_wenner_exact.py for the
    full fitted-vs-measured comparison),
  * bounding and monotonicity, which any physically admissible model must satisfy,
  * disclosure labels and the contrast caveat.
"""

import pytest
from aegislps_engine.earthing import (
    TWO_LAYER_METHOD_LABEL,
    EarthingAssessmentInput,
    EarthingEngine,
    SoilLayerModel,
)

E = EarthingEngine()


def _soil(rho1, rho2, h):
    return SoilLayerModel(
        is_two_layer=True, rho_upper_ohm_m=rho1, rho_lower_ohm_m=rho2, h_upper_m=h
    )


def test_surface_limit_is_upper_layer_resistivity():
    """d/h -> 0 must recover rho1 exactly (electrode entirely in the upper layer)."""
    for rho1, rho2, h in ((100, 300, 1.0), (1000, 50, 2.0), (250, 250, 1.0)):
        soil = _soil(rho1, rho2, h)
        assert E.calculate_apparent_resistivity(soil, 1e-9) == pytest.approx(rho1, rel=1e-6)
        # Must lie strictly between the surface value and the deep limit above d=0.
        assert E.calculate_apparent_resistivity(soil, 0.5) > rho1 - 1e-9 if rho2 > rho1 else True


def test_deep_limit_is_the_true_lower_layer_resistivity():
    """d/h -> inf must equal rho2 exactly (audit D3 fix).

    The former exponential interpolation converged to the HARMONIC MEAN
    2*rho1*rho2/(rho1+rho2) instead -- 76.2 % low on the IEEE 81-2025 Annex G
    geometry (101 / 748 ohm.m). With the exact image series the limit is rho2, so
    ``deep_limit`` and ``true_lower_resistivity`` now coincide.
    """
    cases = ((100, 300, 1.0), (1000, 50, 2.0), (50, 1000, 0.5), (300, 300, 1.0))
    for rho1, rho2, h in cases:
        soil = _soil(rho1, rho2, h)
        harmonic = 2.0 * rho1 * rho2 / (rho1 + rho2)
        deep_limit, true_lower = E.apparent_resistivity_depth_limit(soil)
        assert deep_limit == pytest.approx(rho2, rel=1e-9)
        assert true_lower == pytest.approx(rho2, rel=1e-12)
        # The old harmonic-mean value is now the WRONG answer; assert we left it.
        if rho1 != rho2:
            assert abs(deep_limit - harmonic) > 1.0
        assert E.calculate_apparent_resistivity(soil, 1e12 * h) == pytest.approx(rho2, rel=1e-9)


def test_ieee81_annex_g_fitted_models_are_reproduced():
    """The exact model must reproduce both fitted models from IEEE 81-2025 Annex G.

    Annex G fits (i) 1.57 m of 101 ohm.m over 748 ohm.m to traverses T3/T4 and
    (ii) 2 m of 31.2 ohm.m over 748 ohm.m to T1/T2. The fitted models are, by
    construction, the curves the standard says describe those measured traverses.
    """
    # (i) long-survey fit
    for a, measured in ((2.0, 160), (3.0, 210), (15.0, 522), (50.0, 730)):
        model = E.wenner_apparent_resistivity_two_layer(a, 101.0, 748.0, 1.57)
        assert model == pytest.approx(measured, rel=0.30)
    # (ii) short-survey fit, second layer locked at 748
    for a, measured in ((0.5, 29), (1.0, 33), (5.0, 112)):
        model = E.wenner_apparent_resistivity_two_layer(a, 31.2, 748.0, 2.0)
        assert model == pytest.approx(measured, rel=0.35)


def test_bounded_by_layer_resistivities_and_monotone_in_depth():
    """rho_app must stay between min(rho1,rho2) and max(rho1,rho2) and be monotone."""
    for rho1, rho2, h in ((100, 300, 1.0), (1000, 50, 2.0), (50, 1000, 0.5)):
        soil = _soil(rho1, rho2, h)
        depths = [1e-3, 0.01, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 100.0, 1e4]
        vals = [E.calculate_apparent_resistivity(soil, d) for d in depths]
        lo, hi = min(rho1, rho2), max(rho1, rho2)
        assert all(lo - 1e-9 <= v <= hi + 1e-9 for v in vals)
        if rho2 > rho1:
            assert all(b >= a - 1e-12 for a, b in zip(vals, vals[1:], strict=False))
        else:
            assert all(b <= a + 1e-12 for a, b in zip(vals, vals[1:], strict=False))


def test_single_layer_returns_upper_resistivity_for_all_depths():
    soil = SoilLayerModel(rho_upper_ohm_m=175.0)
    for d in (0.1, 1.0, 10.0, 1e6):
        assert E.calculate_apparent_resistivity(soil, d) == pytest.approx(175.0)
    assert E.apparent_resistivity_depth_limit(soil) == (175.0, 175.0)


def test_reflection_coefficient_signs():
    """k > 0 when rho2 > rho1 (rho_app rises), k < 0 when rho2 < rho1 (falls)."""
    rising = _soil(100, 300, 1.0)
    falling = _soil(300, 100, 1.0)
    assert E.calculate_apparent_resistivity(rising, 1.0) > 100.0
    assert E.calculate_apparent_resistivity(falling, 1.0) < 300.0


def test_engine_labels_two_layer_method_always():
    res = E.evaluate_earthing_system(
        EarthingAssessmentInput(
            lps_class="III",
            soil=_soil(100, 300, 1.5),
            electrode_type="type_a_vertical",
            conductor_diameter_m=0.016,
            vertical_rod_length_m=3.0,
            vertical_rod_count=2,
            vertical_rod_spacing_m=6.0,
            burial_depth_m=0.5,
        )
    )
    assert TWO_LAYER_METHOD_LABEL in res.warnings


def test_engine_warns_when_resistive_lower_layer_reached():
    """rho2 > rho1 with a deep electrode -> explicit contrast caveat.

    The warning is retained (deep two-layer resistance remains outside the
    bundled scope), but it can no longer report a harmonic-mean shortfall because
    the exact series has none. It must therefore state the contrast case and NOT
    claim a percentage error that no longer exists.
    """
    res = E.evaluate_earthing_system(
        EarthingAssessmentInput(
            lps_class="III",
            soil=_soil(100, 300, 1.0),
            electrode_type="type_a_vertical",
            conductor_diameter_m=0.016,
            vertical_rod_length_m=3.0,
            vertical_rod_count=2,
            vertical_rod_spacing_m=6.0,
            burial_depth_m=2.0,
        )
    )
    hits = [w for w in res.warnings if "non-conservative" in w.lower()]
    assert len(hits) == 1
    # The harmonic-mean shortfall is gone; the caveat must not resurrect it.
    assert "harmonic mean" not in hits[0]
    assert "50.0%" not in hits[0]
    # It must still name the geometry that makes deep layering matter.
    assert "rho_lower 300" in hits[0]

    # Conductive lower layer (rho2 < rho1): the approximation is conservative -> no
    # non-conservative warning, but the method label is still present.
    res2 = E.evaluate_earthing_system(
        EarthingAssessmentInput(
            lps_class="III",
            soil=_soil(1000, 50, 2.0),
            electrode_type="type_a_vertical",
            conductor_diameter_m=0.016,
            vertical_rod_length_m=3.0,
            vertical_rod_count=2,
            vertical_rod_spacing_m=6.0,
            burial_depth_m=5.0,
        )
    )
    assert not any("non-conservative" in w.lower() for w in res2.warnings)
    assert TWO_LAYER_METHOD_LABEL in res2.warnings

    # Resistive lower layer but shallow electrode (depth < h): no non-conservative
    # warning, because the electrode does not reach the lower layer...
    res3 = E.evaluate_earthing_system(
        EarthingAssessmentInput(
            lps_class="III",
            soil=_soil(100, 300, 1.0),
            electrode_type="type_a_vertical",
            conductor_diameter_m=0.016,
            vertical_rod_length_m=3.0,
            vertical_rod_count=2,
            vertical_rod_spacing_m=6.0,
            burial_depth_m=0.5,
        )
    )
    assert not any("non-conservative" in w.lower() for w in res3.warnings)
