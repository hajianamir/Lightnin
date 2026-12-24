"""Step 2.3 (H4): Pairwise uniform-leakage mutual coupling tests for vertical rod arrays."""

import math

import pytest
from aegislps_engine.earth_rod_sizing import EarthRodSizingEngine, EarthRodSizingInput
from aegislps_engine.earthing import (
    MULTI_ROD_METHOD_LABEL,
    EarthingAssessmentInput,
    EarthingEngine,
    SoilLayerModel,
    array_resistance_identical_rods,
    mutual_resistance_rods,
    single_vertical_rod_resistance,
)

# IEEE Std 142-2007, Table 4-6 (p. 167): Multiplying factors F for N rods at s = L
IEEE_142_TABLE_4_6 = {
    2: 1.16,
    3: 1.29,
    4: 1.36,
    8: 1.68,
    12: 1.80,
    16: 1.92,
    20: 2.00,
    24: 2.16,
}


def test_single_rod_formula_rejects_inputs_outside_the_thin_rod_domain():
    """D-028: the thin-rod asymptote gave -5.88 ohm for a stub shorter than its radius."""
    with pytest.raises(ValueError, match="Thin-rod formula"):
        single_vertical_rod_resistance(rho=100.0, L=0.005, a=0.01)
    # L/a = 0.7 is just above the sign change (e/4), so the old value was positive (~1 ohm)
    # but far below the enclosing hemisphere rho / (2 pi sqrt(L^2 + a^2)) = 1304 ohm.
    with pytest.raises(ValueError, match="Thin-rod formula"):
        single_vertical_rod_resistance(rho=100.0, L=0.007, a=0.01)
    with pytest.raises(ValueError, match="Thin-rod formula"):
        array_resistance_identical_rods(rho=100.0, L=0.005, a=0.01, n=2, s=1.0)


@pytest.mark.parametrize("ratio", [1.6, 2.0, 5.0, 100.0, 1000.0])
def test_single_rod_resistance_is_never_below_the_enclosing_hemisphere(ratio):
    radius = 0.01
    length = ratio * radius
    hemisphere = 100.0 / (2.0 * math.pi * math.hypot(length, radius))
    assert single_vertical_rod_resistance(100.0, length, radius) >= hemisphere


def test_resistance_functions_retain_length_keyword_compatibility():
    assert single_vertical_rod_resistance(rho=100.0, L=10.0, a=0.01) == pytest.approx(
        single_vertical_rod_resistance(100.0, 10.0, 0.01)
    )
    assert mutual_resistance_rods(rho=100.0, L=10.0, s=10.0) == pytest.approx(
        mutual_resistance_rods(100.0, 10.0, 10.0)
    )
    assert array_resistance_identical_rods(rho=100.0, L=10.0, a=0.01, n=2, s=10.0) == pytest.approx(
        array_resistance_identical_rods(100.0, 10.0, 0.01, 2, 10.0)
    )


def test_r_m_reference_values():
    """
    Reference check at rho=100, L=10, a=0.01 against the independent erdep
    closed-form pair coefficient (quoted in the original test notes):
      R1      = 11.608841 (erdep: 11.573)
      R_m(10) = 1.313986  (erdep: 1.3027)  -> +0.87 %  (was 1.487017, +14.1 %)
      R_m(100)= 0.158631  (erdep: 0.1586)  -> -0.02 %  (was 0.159023, +0.26 %)
      R_2(10) = 6.461413  (erdep: 6.4378)  -> +0.37 %  (was 6.547929, +1.71 %)

    The image-corrected mutual term (ground-plane image included) brings the
    uniform-leakage model within 1 % of the independent reference at s = L, where
    the previous image-free form was 14 % high. R_m(100) is unchanged to four
    decimals because the image term vanishes as s >> L.
    """
    rho, L, a = 100.0, 10.0, 0.01
    r1 = single_vertical_rod_resistance(rho, L, a)
    rm_10 = mutual_resistance_rods(rho, L, 10.0)
    rm_100 = mutual_resistance_rods(rho, L, 100.0)
    r2_10 = array_resistance_identical_rods(rho, L, a, 2, 10.0)

    assert abs(r1 - 11.608841) <= 1e-4
    assert abs(rm_10 - 1.313986) <= 1e-5
    assert abs(rm_100 - 0.158631) <= 1e-5
    assert abs(r2_10 - 6.461413) <= 1e-5
    # Against the independent reference, the image-corrected form must be closer
    # than the image-free value it replaces at every spacing where they differ.
    assert abs(rm_10 - 1.3027) / 1.3027 < 0.01
    assert abs(r2_10 - 6.4378) / 6.4378 < 0.005


def test_r_m_far_field_asymptote():
    """At s=100, L=10, rho=100, R_m(s) is within 1% of far-field asymptote rho/(2*pi*s)."""
    rho, L, s = 100.0, 10.0, 100.0
    asym = rho / (2.0 * math.pi * s)  # 0.159154943...
    rm_val = mutual_resistance_rods(rho, L, s)
    assert abs(rm_val - asym) / asym < 0.01


def test_type_a_vertical_rejects_single_rod_per_clause_5_4_2_2():
    """array_resistance_identical_rods(N=1) equals R1, while EarthingAssessmentInput rejects 1-rod Type A."""
    rho, L, a, s = 100.0, 3.0, 0.005, 5.0
    r1 = single_vertical_rod_resistance(rho, L, a)
    rn1 = array_resistance_identical_rods(rho, L, a, 1, s)
    assert abs(rn1 - r1) <= 1e-12 * r1

    with pytest.raises(ValueError, match="vertical_rod_count"):
        EarthingAssessmentInput(
            lps_class="I",
            soil=SoilLayerModel(rho_upper_ohm_m=100.0),
            electrode_type="type_a_vertical",
            conductor_diameter_m=0.01,
            vertical_rod_count=1,
            vertical_rod_length_m=3.0,
            vertical_rod_spacing_m=5.0,
            peak_impulse_current_ka=100.0,
        )


def test_n2_at_spacing_length_within_ieee142_band():
    """
    IEEE 142-2007 Table 4-6: F(2) = 1.16 at s = L; erdep secondary reference: F(2) ≈ 1.113.
    Uniform-leakage equal-current formula gives F(2) ≈ 1.1281 inside [1.10, 1.20].
    """
    rho, L, a = 100.0, 10.0, 0.01
    r1 = single_vertical_rod_resistance(rho, L, a)
    r2 = array_resistance_identical_rods(rho, L, a, 2, L)
    f2 = r2 / (r1 / 2.0)
    assert 1.10 <= f2 <= 1.20


def test_table_report_only(capsys):
    """
    Report-only table of F_new(N) and F_old(N) at s = 2*L alongside IEEE 142-2007 Table 4-6.
    Does NOT assert equality for N >= 3.
    """
    rho, L, a = 120.0, 3.0, 0.008
    s = 2.0 * L
    r1 = single_vertical_rod_resistance(rho, L, a)
    c_old = (L / (2.0 * math.pi * s)) * math.log(1.0 + s / L)

    lines = ["N | F_new(s=2L) | F_old(s=2L) | IEEE142_F(s=L)"]
    for n in (2, 3, 4, 8, 12, 16, 20, 24):
        r_new = array_resistance_identical_rods(rho, L, a, n, s)
        f_new = r_new / (r1 / n)
        f_old = 1.0 + (n - 1) * c_old
        # Bounded by the IEEE Std 142-2007 Table 4-6 multiplying factor (p. 167, docs L5675-5684).
        # Two independent physical bounds, replacing the previous trivial f_new >= 1.0 check:
        #  (1) F >= 1 for any real array: mutual coupling can only RAISE the resistance above
        #      the ideal parallel value R1/n (F = 1 would mean zero coupling).
        #  (2) F(s = 2L) <= F_IEEE142(s = L): "F" in Table 4-6 is tabulated for rods spaced at
        #      s = L. At the wider s = 2L the coupling is strictly weaker, so the multiplying
        #      factor at 2L cannot exceed the tabulated s = L value. This is a genuine
        #      standard-derived upper bound, not a self-referential range check.
        assert math.isfinite(f_new)
        assert f_new >= 1.0, f"F must be >= 1 (coupling raises R above R1/n); got {f_new}"
        assert f_new <= IEEE_142_TABLE_4_6[n], (
            f"F(s=2L) must not exceed the IEEE 142 Table 4-6 value at s=L; "
            f"got {f_new} > {IEEE_142_TABLE_4_6[n]} for n={n}"
        )
        lines.append(f"{n:2d} | {f_new:11.4f} | {f_old:11.4f} | {IEEE_142_TABLE_4_6[n]:14.2f}")

    print("\n" + "\n".join(lines))
    captured = capsys.readouterr()
    assert "IEEE142_F" in captured.out


def test_old_formula_overestimate_documented():
    """
    Documents the old coupling defect: at s = L, literal old c(s) = (L/(2*pi*s))*ln(1+s/L)
    yields F_old(24) = 1 + 23 * ln(2)/(2*pi) ≈ 3.537 > 1.5 * 2.16 = 3.24.
    """
    L = 10.0
    s = L
    c_old = (L / (2.0 * math.pi * s)) * math.log(1.0 + s / L)
    f_old_24 = 1.0 + (24 - 1) * c_old
    assert f_old_24 > 1.5 * IEEE_142_TABLE_4_6[24]


def test_earthing_engine_vertical_multi_rod_uses_pairwise_mutual():
    """Exercises EarthingEngine type_a_vertical multi-rod path (guards M1)."""
    res = EarthingEngine().evaluate_earthing_system(
        EarthingAssessmentInput(
            lps_class="I",
            electrode_type="type_a_vertical",
            soil=SoilLayerModel(rho_upper_ohm_m=100.0),
            vertical_rod_count=4,
            vertical_rod_length_m=3.0,
            vertical_rod_spacing_m=5.0,
            conductor_diameter_m=0.01,
            peak_impulse_current_ka=100.0,
        )
    )
    assert abs(res.stationary_resistance_r_ohm - 10.60) < 0.01  # s=5 m, >> a
    assert MULTI_ROD_METHOD_LABEL in res.method_details


def test_earth_rod_sizing_engine_uses_pairwise_mutual():
    """Exercises EarthRodSizingEngine multi-rod sizing loop (guards M2)."""
    res = EarthRodSizingEngine().size_earth_rod_system(
        EarthRodSizingInput(
            lps_class="I",
            soil_resistivity_ohm_m=120.0,
            target_resistance_ohm=10.0,
            electrode_material="copper_bonded_steel",
            rod_length_per_unit_m=3.0,
            min_distance_to_building_foundation_m=1.0,
            site_boundary_length_m=40.0,
            site_boundary_width_m=25.0,
        )
    )
    assert res.required_number_of_rods == 5
    assert abs(res.total_array_resistance_ohm - 9.60) < 0.01
    assert len(res.recommended_rod_coordinates) == 5


@pytest.mark.parametrize(
    "rho,length_m,a,n,s",
    [
        (0.0, 3.0, 0.008, 2, 6.0),
        (-10.0, 3.0, 0.008, 2, 6.0),
        (100.0, 0.0, 0.008, 2, 6.0),
        (100.0, 3.0, 0.0, 2, 6.0),
        (100.0, 3.0, 0.008, 0, 6.0),
        (100.0, 3.0, 0.008, 2.5, 6.0),
        (100.0, 3.0, 0.008, True, 6.0),
        (100.0, 3.0, 0.008, 2, 0.0),
        (100.0, 3.0, 0.008, 2, -5.0),
    ],
)
def test_validation_raises_on_invalid_inputs(rho, length_m, a, n, s):
    with pytest.raises(ValueError):
        array_resistance_identical_rods(rho, length_m, a, n, s)


def test_array_resistance_never_exceeds_single_rod_and_never_rises_with_n():
    """Audit D4 oracle: adding identical parallel rods can never increase R.

    Parallel-combination monotonicity (passive network theorem): R_n must be
    non-increasing in n and bounded above by R_1 for every spacing, including
    spacings far below the rod radius where the uncapped line-source mutual
    resistance diverges. Sweep n=1..20 over spacings 0.001..20 m (L=3 m,
    rho=100 ohm.m, a=0.008 m, R_1=33.49 ohm).
    """
    rho, L, a = 100.0, 3.0, 0.008
    r1 = single_vertical_rod_resistance(rho, L, a)
    assert r1 == pytest.approx(33.49, abs=0.01)
    for s in (0.001, 0.01, 0.05, 0.1, 0.5, 1.0, 3.0, 6.0, 20.0):
        prev = math.inf
        for n in range(1, 21):
            r_n = array_resistance_identical_rods(rho, L, a, n, s)
            assert r_n <= r1 + 1e-9
            assert r_n <= prev + 1e-9
            prev = r_n


def test_array_small_spacing_saturates_at_single_rod_not_above():
    """Audit D4 reference values (L=3 m, rho=100, a=0.008): pre-fix the array
    returned 31.73/47.74/64.00 ohm at s=0.1/0.01/0.001 m for n=3 (above the
    2-rod 17.99 ohm baseline at 6 m; image-corrected). Post-fix the coincident-rod limit
    R_n -> R_1 = 33.49 ohm applies; normal-spacing values are unchanged."""
    rho, L, a = 100.0, 3.0, 0.008
    assert array_resistance_identical_rods(rho, L, a, 2, 6.0) == pytest.approx(17.99, abs=0.01)
    assert array_resistance_identical_rods(rho, L, a, 3, 6.0) == pytest.approx(12.55, abs=0.01)
    assert array_resistance_identical_rods(rho, L, a, 3, 1.0) == pytest.approx(16.34, abs=0.01)
    # The cap binds only when the rods effectively touch, s <~ 1 rod radius:
    assert array_resistance_identical_rods(rho, L, a, 3, 0.004) == pytest.approx(33.49, abs=0.01)
    assert array_resistance_identical_rods(rho, L, a, 3, 0.001) == pytest.approx(33.49, abs=0.01)
    # At s = 0.01 m (1.25 radii) the image-corrected mutual term no longer exceeds
    # R1, so the cap is inactive and the array sits just below R1 (31.89 ohm).
    assert array_resistance_identical_rods(rho, L, a, 3, 0.01) == pytest.approx(31.89, abs=0.01)
    # The uncapped pairwise helper still exposes the raw line-source divergence
    # (documented s >> a domain); the cap lives in the array combination.
    assert mutual_resistance_rods(rho, L, 0.001) > single_vertical_rod_resistance(rho, L, a)
    # Crossover: the uncapped mutual term exceeds R1 only below s ~ 1 rod radius.
    assert mutual_resistance_rods(rho, L, 0.004) > single_vertical_rod_resistance(rho, L, a)
    assert mutual_resistance_rods(rho, L, 0.02) < single_vertical_rod_resistance(rho, L, a)


def test_engine_warns_when_mutual_cap_active_at_close_spacing():
    """EarthingEngine must disclose the R_m <= R_1 cap when it is active."""
    eng = EarthingEngine()
    close = eng.evaluate_earthing_system(
        EarthingAssessmentInput(
            lps_class="III",
            soil=SoilLayerModel(rho_upper_ohm_m=100.0),
            electrode_type="type_a_vertical",
            conductor_diameter_m=0.016,
            vertical_rod_length_m=3.0,
            vertical_rod_count=3,
            vertical_rod_spacing_m=0.004,  # half a rod radius: cap binds
        )
    )
    assert any("mutual resistance is capped" in w for w in close.warnings)
    assert close.stationary_resistance_r_ohm <= 33.49 + 1e-9

    normal = eng.evaluate_earthing_system(
        EarthingAssessmentInput(
            lps_class="III",
            soil=SoilLayerModel(rho_upper_ohm_m=100.0),
            electrode_type="type_a_vertical",
            conductor_diameter_m=0.016,
            vertical_rod_length_m=3.0,
            vertical_rod_count=3,
            vertical_rod_spacing_m=6.0,
        )
    )
    assert not any("mutual resistance is capped" in w for w in normal.warnings)
    assert normal.stationary_resistance_r_ohm == pytest.approx(12.55, abs=0.01)


def test_image_term_is_numerically_stable_across_all_spacings():
    """The image term must not lose precision (or go negative) at large spacing.

    I_img = 2L[asinh(2L/s) - asinh(L/s)] - (sqrt(s^2+4L^2) - 2 sqrt(s^2+L^2) + s).
    The radical group is O(L^2/s) for s >> L, so a naive difference of three O(s)
    terms cancels catastrophically (it gave -1e-7 relative errors near s = 1e6 and
    could cross zero). The implementation groups the radicals as
    (sqrt(s^2+4L^2)-s) - 2(sqrt(s^2+L^2)-s) with the stable identity
    sqrt(x^2+k)-x = k/(sqrt(x^2+k)+x).

    Oracle: independent adaptive quadrature of the inner integral.
    """
    from scipy import integrate

    L, rho = 3.0, 100.0
    for s in (0.5, 3.0, 30.0, 300.0, 3e3, 3e4, 1e5, 1e6, 1e7):
        # Stable closed form for I_dir as well (the naive difference of O(s) terms
        # loses digits for s >> L; sqrt(s^2+L^2)-s = L^2/(sqrt(s^2+L^2)+s)):
        i_dir = 2.0 * (L * math.asinh(L / s) - (L * L) / (math.sqrt(s * s + L * L) + s))
        i_img_quad = integrate.quad(
            lambda z1, spacing_m=s: math.asinh((z1 + L) / spacing_m) - math.asinh(z1 / spacing_m),
            0.0,
            L,
            limit=400,
        )[0]
        i_img_impl = mutual_resistance_rods(rho, L, s) * 4.0 * math.pi * L * L / rho - i_dir
        assert i_img_impl > 0.0, f"image term went negative at s={s}"
        assert i_img_impl == pytest.approx(i_img_quad, rel=1e-9), f"s={s}"
        # The image term is always of the same order as the direct term (both tend
        # to L^2/s as s -> inf, so they approach 1:1; each is <= the other within
        # quadrature error). What must NEVER happen is I_img >> I_dir or I_img < 0.
        assert 0.0 < i_img_impl <= i_dir * (1.0 + 1e-3)

    # Far-field: R_m -> rho/(2 pi s) (mutual of two distant electrodes). The
    # approach is O((L/s)^2) - e.g. 3e-8 low at s/L = 3.3e3, 3e-10 at 3.3e4 -
    # so the tolerance must scale with (L/s)^2, not be fixed.
    for s in (1e4, 1e5, 1e6, 1e7):
        assert mutual_resistance_rods(rho, L, s) == pytest.approx(
            rho / (2.0 * math.pi * s), rel=max(1e-12, 10.0 * (L / s) ** 2)
        )


# ---------------------------------------------------------------------------
# Asymptotic shares quoted in the mutual_resistance_rods docstring.
# These pin the DOCUMENTED numbers to the function itself so the prose cannot
# drift from the code again (it previously had the s-direction inverted).
# ---------------------------------------------------------------------------
def _share_of_total(s: float, length_m: float = 10.0) -> float:
    """I_img / (I_dir + I_img) for the closed forms used by the implementation."""
    i_dir = 2.0 * (
        length_m * math.asinh(length_m / s)
        - length_m * length_m / (math.sqrt(s * s + length_m * length_m) + s)
    )
    i_img = 2.0 * length_m * (math.asinh(2.0 * length_m / s) - math.asinh(length_m / s)) - (
        4.0 * length_m * length_m / (math.sqrt(s * s + 4.0 * length_m * length_m) + s)
        - 2.0 * length_m * length_m / (math.sqrt(s * s + length_m * length_m) + s)
    )
    return i_img / (i_dir + i_img)


def test_docstring_share_at_0_01_length_is_14_percent():
    assert _share_of_total(0.01 * 10.0) == pytest.approx(0.1377, abs=5e-4)


def test_docstring_share_at_0_05_length_is_20_percent():
    assert _share_of_total(0.05 * 10.0) == pytest.approx(0.1963, abs=5e-4)


def test_docstring_share_at_0_1_length_is_24_percent():
    assert _share_of_total(0.1 * 10.0) == pytest.approx(0.2356, abs=5e-4)


def test_docstring_share_at_length_is_43_percent():
    assert _share_of_total(10.0) == pytest.approx(0.4342, abs=5e-4)


def test_docstring_share_tends_to_one_half_in_far_field():
    # Docstring: "exactly 50 % as s -> inf". Verify the trend, not just one point.
    shares = [_share_of_total(10.0 * 10.0**k) for k in range(5)]
    assert all(b > a for a, b in zip(shares, shares[1:], strict=False)), "share must rise with s"
    assert shares[-1] == pytest.approx(0.5, abs=1e-3)


def test_docstring_share_is_monotone_increasing_with_s():
    # The documented direction: 14 % -> 20 % -> 24 % -> 43 % -> 50 %. The
    # previous docstring had this backwards (it claimed the share rose as s -> 0).
    assert (
        _share_of_total(0.1)
        < _share_of_total(0.5)
        < _share_of_total(1.0)
        < _share_of_total(10.0)
        < _share_of_total(1e4)
    )


def test_docstring_image_free_overshoot_figures():
    """Docstring: the old shipped form was +14.15 % on R_m and +1.34 % on R_2 at s = L.

    The old shipped expression was ``rho/(2 pi L^2) * I_dir`` — equivalent to
    ``I_img := I_dir`` in the ``rho/(4 pi L^2)`` prefactor. Reproducing it exactly
    (rather than assuming a rho/(pi L^2) prefactor) is what makes this a
    regression test for the DOCUMENTED figures.
    """
    from aegislps_engine.earthing import (
        array_resistance_identical_rods,
        mutual_resistance_rods,
        single_vertical_rod_resistance,
    )

    rho, L, a = 100.0, 10.0, 0.01
    i_dir = 2.0 * (L * math.asinh(1.0) - L * L / (math.sqrt(2.0) * L + L))
    rm_old = rho / (2.0 * math.pi * L * L) * i_dir
    rm = mutual_resistance_rods(rho, L, L)
    assert rm_old == pytest.approx(1.487017, abs=1e-6)
    assert rm_old / 1.3027 - 1.0 == pytest.approx(0.1415, abs=5e-4)  # vs erdep reference
    assert rm_old / rm - 1.0 == pytest.approx(0.1317, abs=5e-4)  # vs corrected value

    r1 = single_vertical_rod_resistance(rho, L, a)
    r2_old = 0.25 * (2.0 * r1 + 2.0 * rm_old)
    r2 = array_resistance_identical_rods(rho, L, a, 2, L)
    assert r2_old == pytest.approx(6.547929, abs=1e-6)
    assert r2_old / 6.4378 - 1.0 == pytest.approx(0.0171, abs=5e-4)  # vs erdep reference
    assert r2_old / r2 - 1.0 == pytest.approx(0.0134, abs=5e-4)  # vs corrected value

    # And the pair coefficient the docstring quotes for the old form.
    assert 1.0 + rm_old / r1 == pytest.approx(1.1281, abs=5e-4)
