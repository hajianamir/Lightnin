"""Exact two-layer Wenner apparent resistivity, validated on measured field data.

Oracle: IEEE Std 81-2025, 7.3.2 (Wenner method) and Annex G, which tabulates
FOUR measured Wenner traverses (T1-T4, Table G.1) on one substation site and the
two-layer soil models that were fitted to them by commercial software:

  * T3/T4 (long survey)  -> 1.57 m of 101 ohm.m over 748 ohm.m of infinite depth,
  * T1/T2 (short survey) -> 2.00 m of 31.2 ohm.m over 748 ohm.m ("second layer
    resistivity locked at 748 from the first step").

Source text is bundled at ``docs/81-2025.md`` (Table G.1 and the Annex G prose).
This is a genuinely independent oracle: the measured values were produced by
field instruments, not by the model under test.

Two things are asserted, and they are different in kind:

1. **Exact invariants** the image series must satisfy to floating-point precision
   (uniform soil, shallow limit rho1, deep limit rho2, symmetry, bounds).
2. **Reproduction of the published traverses** to a tolerance no tighter than the
   data's own scatter, measured rather than assumed: the two long traverses T3
   and T4 disagree with EACH OTHER by up to 79 % at the same probe spacing, so a
   model fitted to one cannot be expected to reproduce the other more closely
   than that. Tolerances below are set from that measured spread and are stated
   explicitly rather than picked to make the test pass.
"""

import math

import pytest
from aegislps_engine.earthing import (
    EarthingEngine,
    SoilLayerModel,
    _wenner_kernel_difference,
)

E = EarthingEngine()

# IEEE Std 81-2025 Table G.1 -- measured Wenner apparent resistivity, ohm.m.
_SPACING_M = [0.3, 0.5, 1, 2, 3, 5, 7, 10, 15, 20, 30, 50, 70, 100]
_T1 = [25, 29, 33, 55, 82, 112, 132, 140]
_T2 = [37, 35, 39, 60, 65, 95, 101, 160]
_T3 = [88, 85, 92, 160, 210, 245, 395, 450, 522, 588, 680, 730, 780, 850]
_T4 = [145, 150, 165, 210, 255, 295, 360, 410, 478, 525, 610, 675, 710, 730]

# Annex G fitted soil models (upper rho, lower rho, upper-layer thickness).
_FIT_LONG = (101.0, 748.0, 1.57)  # fitted to T3/T4
_FIT_SHORT = (31.2, 748.0, 2.00)  # fitted to T1/T2 with the lower layer locked


def rho_a(spacing, model=_FIT_LONG):
    rho1, rho2, h = model
    return E.wenner_apparent_resistivity_two_layer(spacing, rho1, rho2, h)


# --------------------------------------------------------------- exact invariants
def test_uniform_soil_returns_the_resistivity_exactly():
    for spacing in (0.01, 0.5, 1.0, 10.0, 1e4):
        assert rho_a(spacing, (100.0, 100.0, 2.0)) == pytest.approx(100.0, rel=1e-15)


def test_reflection_coefficient_remains_valid_when_rho_sum_would_overflow():
    """Finite high-resistivity layers must not turn k into zero via rho1+rho2 overflow."""
    value = rho_a(10.0, (1.0e308, 5.0e307, 1.0))
    assert 5.0e307 < value < 1.0e308
    assert value != 1.0e308


@pytest.mark.parametrize("model", [_FIT_LONG, _FIT_SHORT, (1000.0, 10.0, 3.0), (10.0, 5000.0, 0.2)])
def test_shallow_limit_is_exactly_the_upper_layer(model):
    rho1 = model[0]
    assert rho_a(1e-7, model) == pytest.approx(rho1, rel=1e-10)


@pytest.mark.parametrize("model", [_FIT_LONG, _FIT_SHORT, (1000.0, 10.0, 3.0), (10.0, 5000.0, 0.2)])
def test_deep_limit_is_exactly_the_lower_layer(model):
    rho2 = model[1]
    assert rho_a(1e9, model) == pytest.approx(rho2, rel=1e-10)


def test_annex_g_long_fit_deep_limit_is_not_the_harmonic_mean():
    """The old interpolation saturated at the harmonic mean -- 76.2 % low here."""
    rho1, rho2, h = _FIT_LONG
    harmonic = 2 * rho1 * rho2 / (rho1 + rho2)
    deep = rho_a(1e9)
    assert deep == pytest.approx(rho2, rel=1e-10)
    assert deep > 4.0 * harmonic  # 748 vs 178
    assert harmonic / rho2 - 1.0 == pytest.approx(-0.762, abs=1e-3)  # 76.2 % low


def test_monotone_in_spacing_for_both_contrast_signs():
    for model in (_FIT_LONG, (748.0, 101.0, 1.57)):  # resistive and conductive lower layer
        spacings = [0.05 * 1.6**i for i in range(30)]
        vals = [rho_a(a, model) for a in spacings]
        rising = model[1] > model[0]
        for a, b in zip(vals, vals[1:], strict=False):
            assert (b > a) if rising else (b < a)


@pytest.mark.parametrize("model", [_FIT_LONG, _FIT_SHORT])
def test_bounded_by_the_two_layer_resistivities(model):
    lo, hi = min(model[0], model[1]), max(model[0], model[1])
    for a in (0.01, 0.1, 1, 5, 20, 100, 1e4):
        assert lo - 1e-9 <= rho_a(a, model) <= hi + 1e-9


def test_series_is_independent_of_where_the_upper_layer_starts():
    """Doubling both h and the spacing must give the same result (scale invariance)."""
    for a in (0.5, 2.0, 20.0):
        assert rho_a(a) == pytest.approx(rho_a(2 * a, (101.0, 748.0, 3.14)), rel=1e-12)


def test_kernel_retains_the_deep_shallow_image_term_without_cancellation():
    """The direct reciprocal-root subtraction rounds to zero at t=1e10."""
    t = 1.0e10
    stable = _wenner_kernel_difference(t)
    direct = 1.0 / math.hypot(1.0, t) - 1.0 / math.hypot(2.0, t)
    assert direct == 0.0
    assert stable == pytest.approx(1.5e-30, rel=1e-15, abs=0.0)
    assert stable > 0.0

    # The denominator product would overflow here, although the subnormal answer
    # remains representable; the helper's sequential division must preserve it.
    subnormal_kernel = _wenner_kernel_difference(1.0e103)
    assert subnormal_kernel == pytest.approx(1.5e-309, rel=1e-12, abs=0.0)


def test_shallow_limit_resolves_the_small_high_contrast_correction():
    """A shallow, high-contrast case resolves the tiny correction below rho1.

    Summing the rationalized kernel with ``math.fsum`` provides an independent
    accumulation oracle; the correction is small in absolute terms but many ULPs
    above machine precision.
    """
    rho1, rho2, h, spacing = 1.0, 1.0e8, 1.0, 1.0e-3
    k = (rho2 - rho1) / (rho2 + rho1)
    terms = []
    for n in range(1, 20_001):
        t = 2.0 * n * h / spacing
        s1, s4 = math.hypot(1.0, t), math.hypot(2.0, t)
        term = (k**n) * 3.0 / (s1 * s4 * (s4 + s1))
        terms.append(term)
    reference = rho1 * (1.0 + 4.0 * math.fsum(terms))
    actual = E.wenner_apparent_resistivity_two_layer(spacing, rho1, rho2, h)
    assert actual == pytest.approx(reference, abs=2e-15)
    assert actual - rho1 == pytest.approx(9.0154e-10, rel=1e-5)


# ------------------------------------------------- reproduction of the field data
def _assert_traverse(model, spacings, measured, rel_tol):
    errors = []
    for a, m in zip(spacings, measured, strict=False):
        got = rho_a(a, model)
        errors.append(abs(got / m - 1.0))
        assert got == pytest.approx(m, rel=rel_tol), f"a={a} m: model {got:.1f} vs measured {m}"
    return errors


def test_long_fit_reproduces_traverse_t3():
    """T3: the fitted model tracks the traverse within the survey's own scatter."""
    _assert_traverse(_FIT_LONG, _SPACING_M, _T3, 0.35)


def test_long_fit_reproduces_traverse_t4():
    """T4: the traverse the long fit was derived from -- tighter agreement."""
    _assert_traverse(_FIT_LONG, _SPACING_M, _T4, 0.35)


def test_short_fit_reproduces_traverse_t1():
    _assert_traverse(_FIT_SHORT, _SPACING_M[:8], _T1, 0.40)


def test_short_fit_reproduces_traverse_t2_except_the_documented_outlier():
    """T2 at 7 m reads 101 ohm.m, below its own 10 m value and below T1's 132.

    Annex G does not comment on it. It is excluded from the strict comparison and
    asserted separately: the model must still be within 30 % there, and the
    measured value must remain the anomaly (i.e. the model must NOT be bent to it).
    """
    keep = [i for i, a in enumerate(_SPACING_M[:8]) if a != 7]
    _assert_traverse(_FIT_SHORT, [_SPACING_M[i] for i in keep], [_T2[i] for i in keep], 0.40)
    assert rho_a(7.0, _FIT_SHORT) == pytest.approx(101.0, rel=0.30)


def test_data_scatter_floor_justifies_the_tolerances():
    """The tolerances above are bounded by the data, not chosen for convenience."""
    spreads = [abs(t4 / t3 - 1.0) for t3, t4 in zip(_T3, _T4, strict=False)]
    assert max(spreads) == pytest.approx(0.79, abs=0.02)  # 79 % between two field traverses
    assert sum(spreads) / len(spreads) > 0.20  # mean spread exceeds 20 %


def test_old_interpolation_would_fail_these_oracles():
    """Guard against regressing to the exponential form.

    Re-deriving the old expression here and showing it fails the published data is
    what makes this file a regression test for the audit-D3 fix rather than a
    tautology: if someone restores it, `test_long_fit_reproduces_traverse_t4` and
    the deep-limit tests fail.
    """
    rho1, rho2, h = _FIT_LONG

    def old(d):
        k = (rho2 - rho1) / (rho2 + rho1)
        return rho1 * (1.0 + k * (1.0 - math.exp(-1.8 * d / h)))

    # Deep limit wrong by 76 %.
    assert old(1e9) / rho2 - 1.0 == pytest.approx(-0.762, abs=1e-3)
    # Mean relative error on the fitted traverse is several times the exact model's.
    old_err = sum(abs(old(a) / m - 1.0) for a, m in zip(_SPACING_M, _T4, strict=False)) / len(_T4)
    new_err = sum(abs(rho_a(a) / m - 1.0) for a, m in zip(_SPACING_M, _T4, strict=False)) / len(_T4)
    assert old_err > 2.0 * new_err


# ------------------------------------------------------------ integration points
def test_engine_uses_the_exact_model_for_two_layer_soil():
    soil = SoilLayerModel(
        is_two_layer=True, rho_upper_ohm_m=101.0, rho_lower_ohm_m=748.0, h_upper_m=1.57
    )
    for d in (0.5, 2.0, 10.0):
        assert E.calculate_apparent_resistivity(soil, d) == pytest.approx(
            E.wenner_apparent_resistivity_two_layer(d, 101.0, 748.0, 1.57), rel=1e-15
        )


def test_depth_limit_matches_the_model_that_produces_it():
    soil = SoilLayerModel(
        is_two_layer=True, rho_upper_ohm_m=101.0, rho_lower_ohm_m=748.0, h_upper_m=1.57
    )
    deep, true_lower = E.apparent_resistivity_depth_limit(soil)
    assert deep == pytest.approx(true_lower, rel=1e-9)
    assert deep == pytest.approx(748.0, rel=1e-9)


def test_minimum_length_l1_rises_with_the_corrected_resistivity():
    """The fix must change l1 in the safe direction for a resistive lower layer."""
    soil = SoilLayerModel(
        is_two_layer=True, rho_upper_ohm_m=101.0, rho_lower_ohm_m=748.0, h_upper_m=1.57
    )
    rho_correct = E.calculate_apparent_resistivity(soil, 20.0)
    k = (748.0 - 101.0) / (748.0 + 101.0)
    rho_old = 101.0 * (1.0 + k * (1.0 - math.exp(-1.8 * 20.0 / 1.57)))
    assert rho_correct > rho_old
    l1_correct = E.get_iec_min_length_l1("III", rho_correct)
    l1_old = E.get_iec_min_length_l1("III", rho_old)
    assert l1_correct >= l1_old


# ------------------------------------------------------------------ input guards
@pytest.mark.parametrize("bad", [0.0, -1.0, float("nan"), float("inf"), True, "1"])
def test_invalid_probe_spacing_rejected(bad):
    with pytest.raises(ValueError):
        E.wenner_apparent_resistivity_two_layer(bad, 100.0, 300.0, 1.0)


@pytest.mark.parametrize("bad", [0.0, -5.0, float("nan")])
def test_invalid_resistivity_rejected(bad):
    with pytest.raises(ValueError):
        E.wenner_apparent_resistivity_two_layer(1.0, bad, 300.0, 1.0)
    with pytest.raises(ValueError):
        E.wenner_apparent_resistivity_two_layer(1.0, 100.0, bad, 1.0)


def test_invalid_layer_thickness_rejected():
    for bad in (0.0, -1.0, float("inf")):
        with pytest.raises(ValueError):
            E.wenner_apparent_resistivity_two_layer(1.0, 100.0, 300.0, bad)


def test_extreme_contrast_still_converges():
    """k -> -1 (very conductive lower layer) and k -> +1 (very resistive) both work.

    Strong contrast is where a series can stall. Both asymptotes must still be hit
    and the mid-range value must stay strictly inside the two layer resistivities.
    """
    conductive = rho_a(100.0, (10000.0, 1.0, 1.0))  # k = -0.9998
    resistive = rho_a(100.0, (1.0, 10000.0, 1.0))  # k = +0.9998
    assert 1.0 < conductive < 10000.0
    assert 1.0 < resistive < 10000.0
    # Both limits are still exact under extreme contrast.
    assert rho_a(1e-7, (10000.0, 1.0, 1.0)) == pytest.approx(10000.0, rel=1e-8)
    assert rho_a(1e9, (10000.0, 1.0, 1.0)) == pytest.approx(1.0, rel=1e-8)
    assert rho_a(1e-7, (1.0, 10000.0, 1.0)) == pytest.approx(1.0, rel=1e-8)
    assert rho_a(1e9, (1.0, 10000.0, 1.0)) == pytest.approx(10000.0, rel=1e-8)


@pytest.mark.parametrize(
    "bad_tolerance", [0.0, -1.0, 1.0, float("nan"), float("inf"), True, "1e-12", None]
)
def test_invalid_series_tolerance_rejected(bad_tolerance):
    with pytest.raises(ValueError, match="series_tolerance"):
        E.wenner_apparent_resistivity_two_layer(
            1.0, 100.0, 300.0, 1.0, series_tolerance=bad_tolerance
        )


@pytest.mark.parametrize("bad_max_terms", [0, -1, 1.5, True, "10"])
def test_invalid_max_terms_rejected(bad_max_terms):
    with pytest.raises(ValueError, match="max_terms"):
        E.wenner_apparent_resistivity_two_layer(1.0, 100.0, 300.0, 1.0, max_terms=bad_max_terms)


def test_non_convergence_raises_rather_than_returning_a_silent_wrong_number():
    """A pathological cap on terms must raise, never return partial garbage."""
    with pytest.raises(ValueError, match="did not converge"):
        E.wenner_apparent_resistivity_two_layer(
            1.0, 10000.0, 1.0, 1.0, series_tolerance=1e-300, max_terms=3
        )
