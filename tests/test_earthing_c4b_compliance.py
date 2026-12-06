"""C4-b regression tests: IEC 62305-3:2024 earthing length-compliance rules.

Primary sources (bundled text in `docs/62305-3-2024.md`):

- Clause 5.4.2.2 (p. 34-35), L1258-1263:
    "The minimum length of each earth electrode at the base of each down conductor is
     - l1 for horizontal electrodes, or
     - 0,5 l1 for vertical (or inclined) electrodes,
     where l1 is the minimum length of each earth electrode shown in the relevant part
     of Figure 5."
  => The l1 test is PER ELECTRODE, not on the summed array length.

- Clause 5.4.2.2 (p. 35), L1268:
    "For combined (vertical or horizontal) electrodes, the total length shall be considered."

- Clause 5.4.2.2 (p. 35), L1269-1271:
    "The minimum lengths stated in Figure 5 can be disregarded provided that an earthing
     resistance of the Type A arrangement less than 10 ohm ... is achieved."
  => A Type A arrangement that fails l1 but measures R < 10 ohm is compliant by resistance,
     with an explanatory warning.

- Clause 5.4.2.3, Eq (1) (p. 36), L1293:
    "r_e >= l1" where r_e is the equivalent radius of the AREA enclosed by the ring
    earth electrode (NOT the ring circumference).

These tests use only the public API (EarthingEngine / EarthingAssessmentInput /
SoilLayerModel) plus an independent pure-Python re-implementation of the resistance
formulae, so they do not depend on internals of the module under test.
"""

import math

import pytest

from aegislps_engine.earthing import (
    EarthingAssessmentInput,
    EarthingEngine,
    SoilLayerModel,
)

CONDUCTOR_DIAMETER_M = 0.01
BURIAL_DEPTH_M = 0.5
PEAK_CURRENT_KA = 100.0


# ---------------------------------------------------------------------------
# Independent pure-Python oracles (do not import the module under test)
#
# Dwight single vertical rod:
#     R1 = (rho / (2*pi*L)) * [ln(4*L/a) - 1],            a = d/2
# Pairwise mutual (uniform-leakage, equal-current), INCLUDING the ground-plane
# image (both rods' tops flush with the surface):
#     Rm(s) = rho/(4*pi*L^2) * (I_dir + I_img)
#     I_dir = 2*[L*asinh(L/s) - sqrt(L^2+s^2) + s]
#     I_img = 2*L*asinh(2L/s) - sqrt(s^2+4L^2) - 2*L*asinh(L/s)
#             + 2*sqrt(s^2+L^2) - s
# (The image-free form rho/(pi L^2)[...] over-stated mutual by up to 14 % at s=L.)
# Linear array under equal current:
#     Rn = (1/n^2) * [n*R1 + 2 * sum_{k=1}^{n-1} (n-k) * Rm(k*s)]
# ---------------------------------------------------------------------------


def _oracle_vertical_rod_resistance(rho: float, length_m: float, n_rods: int, spacing_m: float) -> float:
    a = CONDUCTOR_DIAMETER_M / 2.0
    r1 = (rho / (2.0 * math.pi * length_m)) * (math.log((4.0 * length_m) / a) - 1.0)
    if n_rods == 1:
        return r1
    pair_sum = 0.0
    for k in range(1, n_rods):
        s = k * spacing_m
        i_dir = 2.0 * (
            length_m * math.asinh(length_m / s)
            - math.sqrt(length_m ** 2 + s ** 2)
            + s
        )
        i_img = (
            2.0 * length_m * math.asinh(2.0 * length_m / s)
            - math.sqrt(s ** 2 + 4.0 * length_m ** 2)
            - 2.0 * length_m * math.asinh(length_m / s)
            + 2.0 * math.sqrt(s ** 2 + length_m ** 2)
            - s
        )
        rm = (rho / (4.0 * math.pi * length_m ** 2)) * (i_dir + i_img)
        pair_sum += (n_rods - k) * rm
    return (n_rods * r1 + 2.0 * pair_sum) / float(n_rods ** 2)


def _oracle_strip_resistance(rho: float, length_m: float) -> float:
    a = CONDUCTOR_DIAMETER_M / 2.0
    equiv_radius = math.sqrt(2.0 * a * BURIAL_DEPTH_M)
    return (rho / (math.pi * length_m)) * (math.log(2.0 * length_m / equiv_radius) - 1.0)


def _oracle_ring_resistance(rho: float, radius_m: float) -> float:
    a = CONDUCTOR_DIAMETER_M / 2.0
    d_ring = 2.0 * radius_m
    equiv_radius = math.sqrt(2.0 * a * BURIAL_DEPTH_M)
    return (rho / ((math.pi ** 2) * d_ring)) * math.log((4.0 * d_ring) / equiv_radius)


def _run(**kwargs):
    return EarthingEngine().evaluate_earthing_system(
        EarthingAssessmentInput(**kwargs)
    )


def _vertical(rod_length_m: float, n_rods: int, rho: float, spacing_m: float = 5.0):
    return _run(
        lps_class="I",
        soil=SoilLayerModel(rho_upper_ohm_m=rho),
        electrode_type="type_a_vertical",
        conductor_diameter_m=CONDUCTOR_DIAMETER_M,
        vertical_rod_length_m=rod_length_m,
        vertical_rod_count=n_rods,
        vertical_rod_spacing_m=spacing_m,
        peak_impulse_current_ka=PEAK_CURRENT_KA,
    )


def _horizontal(strip_length_m: float, rho: float):
    return _run(
        lps_class="I",
        soil=SoilLayerModel(rho_upper_ohm_m=rho),
        electrode_type="type_a_horizontal",
        strip_length_m=strip_length_m,
        conductor_diameter_m=CONDUCTOR_DIAMETER_M,
        burial_depth_m=BURIAL_DEPTH_M,
        peak_impulse_current_ka=PEAK_CURRENT_KA,
    )


def _ring(radius_m: float, rho: float):
    return _run(
        lps_class="I",
        soil=SoilLayerModel(rho_upper_ohm_m=rho),
        electrode_type="type_b_ring",
        ring_radius_m=radius_m,
        conductor_diameter_m=CONDUCTOR_DIAMETER_M,
        burial_depth_m=BURIAL_DEPTH_M,
        peak_impulse_current_ka=PEAK_CURRENT_KA,
    )


# ---------------------------------------------------------------------------
# 1. Vertical Type A: each electrode must reach 0,5*l1
# ---------------------------------------------------------------------------


def test_c4b_vertical_per_electrode_passes_when_rod_reaches_half_l1():
    """IEC 62305-3:2024 Clause 5.4.2.2 (L1258-1261): vertical electrode needs 0,5*l1.

    Class I at rho = 100 ohm.m -> l1 = 5.0 m (Figure 5), so 0,5*l1 = 2.5 m.
    A 3.0 m rod (2 rods) satisfies the per-electrode rule.
    """
    res = _vertical(rod_length_m=3.0, n_rods=2, rho=100.0)

    assert res.minimum_length_l1_m == pytest.approx(5.0)
    assert res.meets_iec_l1_requirement is True
    # 3.0 m > 0.5 * 5.0 m = 2.5 m per electrode.
    assert res.actual_effective_length_m == pytest.approx(6.0)
    # Independent check on the reported stationary resistance (Dwight + mutual).
    assert res.stationary_resistance_r_ohm == pytest.approx(
        _oracle_vertical_rod_resistance(100.0, 3.0, 2, 5.0), abs=0.01
    )
    # R = 19.45 ohm > 10 ohm, hence WARNING rather than PASS.
    assert res.meets_recommended_10_ohm is False
    assert res.status == "WARNING"


def test_c4b_vertical_per_electrode_fails_when_rod_below_half_l1():
    """IEC 62305-3:2024 Clause 5.4.2.2 (L1258-1261): 2.0 m rod < 0,5*l1 = 2.5 m fails.

    Six 2.0 m rods at rho = 500 ohm.m: R ~ 49.9 ohm (> 10 ohm) so the Clause 5.4.2.2
    (L1269-1271) 10-ohm disregard cannot rescue compliance.
    """
    res = _vertical(rod_length_m=2.0, n_rods=6, rho=500.0)

    assert res.minimum_length_l1_m == pytest.approx(5.0)
    assert res.meets_iec_l1_requirement is False
    assert res.meets_recommended_10_ohm is False
    assert res.status == "NON_COMPLIANT"
    # Failure is reported against the per-electrode length, citing Clause 5.4.2.2.
    assert any("Clause 5.4.2.2" in w for w in res.warnings)
    assert any("2.50 m" in w and "2.00 m" in w for w in res.warnings)
    # Independent check that R is indeed far above the 10 ohm exemption threshold.
    oracle_r = _oracle_vertical_rod_resistance(500.0, 2.0, 6, 5.0)
    assert oracle_r > 10.0
    assert res.stationary_resistance_r_ohm == pytest.approx(oracle_r, abs=0.01)


@pytest.mark.parametrize("n_rods", [3, 4, 6, 8])
def test_c4b_vertical_summed_length_no_longer_satisfies_l1(n_rods: int):
    """Regression guard for the C4-b defect: summed length must NOT satisfy Clause 5.4.2.2.

    IEC 62305-3:2024 Clause 5.4.2.2 (L1258-1263) states the minimum length of EACH
    earth electrode, not of the array. With 2.0 m rods, the summed length n*2.0 m is
    >= l1 = 5.0 m for every n >= 3, so the pre-fix summed-length test would have
    reported compliance. The per-electrode rule must reject it (R > 10 ohm, rho = 500).
    """
    res = _vertical(rod_length_m=2.0, n_rods=n_rods, rho=500.0)

    # The reported total length is the summed array length ...
    assert res.actual_effective_length_m == pytest.approx(2.0 * n_rods)
    # ... and it is NOT below l1, which is exactly why the old test passed incorrectly.
    assert res.actual_effective_length_m >= res.minimum_length_l1_m
    # The per-electrode rule must nevertheless reject the arrangement.
    assert res.meets_iec_l1_requirement is False
    assert res.status == "NON_COMPLIANT"


def test_c4b_vertical_boundary_exactly_half_l1_is_inclusive():
    """IEC 62305-3:2024 Clause 5.4.2.2: ">= 0,5*l1" is inclusive.

    A 2.5 m rod equals 0,5*l1 = 2.5 m exactly. rho = 500 ohm.m keeps R ~ 42.6 ohm
    (> 10 ohm) so the 10-ohm disregard does not mask the boundary comparison.
    """
    res = _vertical(rod_length_m=2.5, n_rods=6, rho=500.0)
    assert res.minimum_length_l1_m == pytest.approx(5.0)
    assert res.meets_recommended_10_ohm is False
    assert res.meets_iec_l1_requirement is True
    assert res.status == "WARNING"

    # Just below the boundary the same arrangement must fail.
    res_below = _vertical(rod_length_m=2.4, n_rods=6, rho=500.0)
    assert res_below.meets_iec_l1_requirement is False
    assert res_below.status == "NON_COMPLIANT"


# ---------------------------------------------------------------------------
# 2. Horizontal Type A: each electrode must reach l1
# ---------------------------------------------------------------------------


def test_c4b_horizontal_per_electrode_below_l1_fails():
    """IEC 62305-3:2024 Clause 5.4.2.2 (L1258-1259): horizontal electrode needs l1.

    l1 = 5.0 m (Class I, rho = 100 ohm.m); a 4.0 m strip is short -> non-compliant.
    """
    res = _horizontal(strip_length_m=4.0, rho=100.0)

    assert res.minimum_length_l1_m == pytest.approx(5.0)
    assert res.actual_effective_length_m == pytest.approx(4.0)
    assert res.meets_iec_l1_requirement is False
    assert res.status == "NON_COMPLIANT"
    assert any("Clause 5.4.2.2" in w for w in res.warnings)
    # Independent resistance oracle (Sunde strip form).
    assert res.stationary_resistance_r_ohm == pytest.approx(
        _oracle_strip_resistance(100.0, 4.0), rel=1e-9
    )


def test_c4b_horizontal_per_electrode_at_or_above_l1_passes():
    """IEC 62305-3:2024 Clause 5.4.2.2 (L1258-1259): horizontal electrode >= l1 passes.

    l1 = 5.0 m; a 6.0 m strip satisfies the length rule (R ~ 21.9 ohm so WARNING).
    """
    res = _horizontal(strip_length_m=6.0, rho=100.0)

    assert res.minimum_length_l1_m == pytest.approx(5.0)
    assert res.actual_effective_length_m == pytest.approx(6.0)
    assert res.meets_iec_l1_requirement is True
    assert res.meets_recommended_10_ohm is False
    assert res.status == "WARNING"
    assert res.stationary_resistance_r_ohm == pytest.approx(
        _oracle_strip_resistance(100.0, 6.0), rel=1e-9
    )


# ---------------------------------------------------------------------------
# 3. Clause 5.4.2.2 (L1269-1271): 10-ohm disregard
# ---------------------------------------------------------------------------


def test_c4b_type_a_ten_ohm_disregard_applies_below_10_ohm():
    """IEC 62305-3:2024 Clause 5.4.2.2 (L1269-1271): minimum lengths may be disregarded
    provided the Type A earthing resistance is less than 10 ohm.

    Six 2.0 m rods (per-electrode 2.0 m < 0,5*l1 = 2.5 m) at rho = 80 ohm.m give
    R ~ 7.99 ohm < 10 ohm, so the arrangement is compliant by resistance and a
    clause-cited warning explains the exemption.
    """
    oracle_r = _oracle_vertical_rod_resistance(80.0, 2.0, 6, 5.0)
    assert oracle_r < 10.0  # margin for the exemption branch
    res = _vertical(rod_length_m=2.0, n_rods=6, rho=80.0)

    assert res.minimum_length_l1_m == pytest.approx(5.0)
    assert res.stationary_resistance_r_ohm == pytest.approx(oracle_r, abs=0.01)
    assert res.meets_recommended_10_ohm is True
    # 2.0 m < 0.5*l1, yet the 10-ohm disregard makes it compliant.
    assert res.meets_iec_l1_requirement is True
    assert res.status == "PASS"
    # The exemption must be explained, not silent.
    assert any("disregarded" in w for w in res.warnings)
    assert any("5.4.2.2" in w for w in res.warnings)
    assert any("10 ohm" in w for w in res.warnings)


@pytest.mark.parametrize("rho", [200.0, 500.0, 800.0])
def test_c4b_type_a_ten_ohm_disregard_does_not_apply_above_10_ohm(rho: float):
    """IEC 62305-3:2024 Clause 5.4.2.2 (L1269-1271): disregard requires R < 10 ohm.

    The same 2.0 m rods (below 0,5*l1) at higher resistivity exceed 10 ohm, so the
    length rule stands and the arrangement is non-compliant.
    """
    oracle_r = _oracle_vertical_rod_resistance(rho, 2.0, 6, 5.0)
    assert oracle_r > 10.0
    res = _vertical(rod_length_m=2.0, n_rods=6, rho=rho)

    assert res.meets_recommended_10_ohm is False
    assert res.meets_iec_l1_requirement is False
    assert res.status == "NON_COMPLIANT"
    # No "disregarded" exemption note may be emitted for a non-exempt case.
    assert not any("disregarded" in w for w in res.warnings)


def test_c4b_ten_ohm_disregard_does_not_apply_to_type_b_ring():
    """IEC 62305-3:2024 Clause 5.4.2.2 (L1269-1271) is a Type A provision.

    Clause 5.4.2.3 Eq (1) (L1288-1293) states the ring requirement r_e >= l1 without
    such a disregard, so a small ring must stay non-compliant even when R < 10 ohm.
    Ring r = 4.5 m at rho = 100 ohm.m has R ~ 7.02 ohm (< 10 ohm) but r_e < l1 = 5.0 m.
    """
    oracle_r = _oracle_ring_resistance(100.0, 4.5)
    assert oracle_r < 10.0
    res = _ring(radius_m=4.5, rho=100.0)

    assert res.meets_recommended_10_ohm is True
    assert res.meets_iec_l1_requirement is False
    assert res.status == "NON_COMPLIANT"
    assert not any("disregarded" in w for w in res.warnings)


# ---------------------------------------------------------------------------
# 4. Type B ring: r_e >= l1 (Clause 5.4.2.3 Eq (1)) - must not regress
# ---------------------------------------------------------------------------


def test_c4b_type_b_ring_equivalent_radius_below_l1_fails():
    """IEC 62305-3:2024 Clause 5.4.2.3 Eq (1) (L1288-1293): r_e >= l1.

    r_e is the equivalent radius of the enclosed AREA, i.e. r = 2.0 m here, which is
    below l1 = 5.0 m. The ring circumference (2*pi*r = 12.57 m) exceeds l1, so a
    circumference-based test (the pre-fix behaviour) would wrongly report compliance.
    """
    res = _ring(radius_m=2.0, rho=100.0)

    assert res.minimum_length_l1_m == pytest.approx(5.0)
    # Reported circumference: 2*pi*2.0 = 12.57 m (field is rounded to 2 decimals),
    # well above l1 ...
    assert res.actual_effective_length_m == pytest.approx(round(2.0 * math.pi * 2.0, 2), abs=1e-9)
    assert res.actual_effective_length_m > res.minimum_length_l1_m
    # ... yet the enclosed-area equivalent radius rule must reject it.
    assert res.meets_iec_l1_requirement is False
    assert res.status == "NON_COMPLIANT"
    assert any("5.4.2.3" in w and "Eq (1)" in w for w in res.warnings)
    assert res.stationary_resistance_r_ohm == pytest.approx(
        _oracle_ring_resistance(100.0, 2.0), rel=1e-9
    )


def test_c4b_type_b_ring_equivalent_radius_at_or_above_l1_passes():
    """IEC 62305-3:2024 Clause 5.4.2.3 Eq (1) (L1288-1293): r_e = 10.0 m >= l1 = 5.0 m.

    rho = 100 ohm.m also gives R ~ 3.56 ohm < 10 ohm, so the overall status is PASS.
    """
    res = _ring(radius_m=10.0, rho=100.0)

    assert res.minimum_length_l1_m == pytest.approx(5.0)
    assert res.meets_iec_l1_requirement is True
    assert res.meets_recommended_10_ohm is True
    assert res.status == "PASS"
    assert res.stationary_resistance_r_ohm == pytest.approx(
        _oracle_ring_resistance(100.0, 10.0), rel=1e-9
    )


def test_c4b_type_b_ring_boundary_exactly_l1_is_inclusive():
    """IEC 62305-3:2024 Clause 5.4.2.3 Eq (1): "r_e >= l1" is inclusive.

    r_e = 5.0 m equals l1 = 5.0 m exactly -> compliant. r_e = 4.99 m -> not compliant.
    """
    res_at = _ring(radius_m=5.0, rho=100.0)
    assert res_at.meets_iec_l1_requirement is True

    res_below = _ring(radius_m=4.99, rho=100.0)
    assert res_below.meets_iec_l1_requirement is False
    assert res_below.status == "NON_COMPLIANT"


# ---------------------------------------------------------------------------
# 5. Regression guard across all electrode types: the l1 test never uses the
#    summed length where the standard requires a per-electrode or r_e test.
# ---------------------------------------------------------------------------


def test_c4b_result_fields_stay_backward_compatible():
    """The fix must not remove pre-existing result fields or change their meaning."""
    res = _vertical(rod_length_m=3.0, n_rods=2, rho=100.0)
    payload = res.model_dump()

    for field in (
        "lps_class",
        "effective_soil_resistivity_ohm_m",
        "minimum_length_l1_m",
        "actual_effective_length_m",
        "stationary_resistance_r_ohm",
        "impulse_impedance_z_ohm",
        "impulse_efficiency_factor",
        "meets_iec_l1_requirement",
        "meets_recommended_10_ohm",
        "status",
        "method_details",
        "warnings",
    ):
        assert field in payload

    # actual_effective_length_m keeps its documented meaning (total length).
    assert res.actual_effective_length_m == pytest.approx(6.0)
