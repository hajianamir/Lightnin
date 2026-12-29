"""IEC 62305-4:2024 Annex H induced-voltage tests (Clause C.2.3.5 automation).

Every expected value below is recomputed by hand from the formulas in the bundled
primary source (docs/62305-4-2024.md, Annex H, lines 4331-4500):

  h     = 0,8 * ln[(d + w)/d] * I                              [kV/m]
  l'    = l_o * w * ln[(d + l_o)/d] / [l_o * ln[(d + w)/d]]
  l_eq  = l_p + l'
  H.1   U_i1 = 0,7 * h * k_c * k_s2 * l_eq                     (S1)
  H.2   U_i2 = k_s1 * k_s2 * S * q,  S = (l_p + l_o) * w       (S2)
  H.3   U_i3 = 0,7 * k_s1 * k_s2 * h * l_eq_s3                 (S3)

Audit F-09 oracle change: H.4 prints l_eq = l_p + l_o (its symbol list still
defines l_o'), while H.2 defines l_eq = l_p + l'. U_i3 therefore uses
l_eq_s3 = l_p + l_o; the pre-audit test used l_p + l' for both. Original
H.2-based expectations are preserved in test_eq_h1_* (U_i1 unchanged).

with Table H.1 q = 10 / 7,5 / 5 / 5 kV/m^2 for LPL I / II / III / IV,
Table H.2 k_c = 1 / 0,66 / 0,44 for 1 / 2 / >=3 down conductors and Table H.3
k_s = 1 (none) / 0,12 w (mesh) / 1e-4 (solid >= 1 mm), multiplied per shield.
"""

import math

import pytest
from aegislps_engine.induced_voltage import (
    TABLE_H1_Q_KV_PER_M2,
    InducedVoltageEngine,
    InducedVoltageInput,
    kc_from_down_conductors,
    ks_coefficient,
)
from aegislps_engine.spd_coordination import EquipmentWithstand

# Reference geometry used throughout: 10 m vertical, 20 m horizontal, 5 m mesh,
# 1 m to the down conductor, 50 kA subsequent stroke.
BASE = {
    "lps_class": "I",
    "circuit_vertical_length_m": 10.0,
    "circuit_horizontal_length_m": 20.0,
    "mesh_width_m": 5.0,
    "distance_to_down_conductor_m": 1.0,
    "inducing_current_ka": 50.0,
}


def _h(d: float, w: float, i_ka: float) -> float:
    """Eq. (H.1) induced voltage per metre, kV/m."""
    return 0.8 * math.log((d + w) / d) * i_ka


def _l_prime(d: float, w: float, l_o: float) -> float:
    return w * math.log((d + l_o) / d) / math.log((d + w) / d)


# ----------------------------------------------------------------------------------
# Table lookups
# ----------------------------------------------------------------------------------


def test_table_h1_q_values():
    """Table H.1 (p. 127): q = 10 / 7,5 / 5 kV/m^2, III and IV sharing 5."""
    assert TABLE_H1_Q_KV_PER_M2 == {"I": 10.0, "II": 7.5, "III": 5.0, "IV": 5.0}


@pytest.mark.parametrize("n,expected", [(1, 1.0), (2, 0.66), (3, 0.44), (4, 0.44), (12, 0.44)])
def test_table_h2_kc(n, expected):
    """Table H.2 (p. 127): k_c = 1 / 0,66 / 0,44."""
    assert kc_from_down_conductors(n) == pytest.approx(expected)


def test_table_h2_kc_rejects_invalid():
    for bad in (0, -1, True, 1.5, "3", None):
        with pytest.raises(ValueError):
            kc_from_down_conductors(bad)


@pytest.mark.parametrize(
    "shield,mesh,expected",
    [
        ("none", None, 1.0),
        ("solid", None, 1e-4),
        ("mesh", 5.0, 0.6),  # 0,12 * 5
        ("mesh", 0.1, 0.012),  # 0,12 * 0,1
    ],
)
def test_table_h3_ks_single(shield, mesh, expected):
    """Table H.3 (p. 127): k_s1 = k_s2."""
    assert ks_coefficient(shield, mesh) == pytest.approx(expected)


def test_table_h3_ks_multiple_shields_is_product():
    """Table H.3 NOTE: for two or more shields k_s is the product of each k_s."""
    assert ks_coefficient("solid", n_shields=2) == pytest.approx(1e-8)
    assert ks_coefficient("mesh", 0.5, n_shields=2) == pytest.approx((0.12 * 0.5) ** 2)


def test_table_h3_invalid():
    with pytest.raises(ValueError):
        ks_coefficient("mesh")  # mesh width required
    with pytest.raises(ValueError):
        ks_coefficient("bogus")
    with pytest.raises(ValueError):
        ks_coefficient("mesh", 0.0)


# ----------------------------------------------------------------------------------
# The three equations, against hand calculations
# ----------------------------------------------------------------------------------


def test_eq_h1_direct_flash_hand_calculation():
    """Eq. (H.1), k_c = 0,44 for 4 down conductors, no shield (k_s2 = 1)."""
    res = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE, n_down_conductors=4))
    d, w, l_o, l_p, i_ka = 1.0, 5.0, 20.0, 10.0, 50.0
    h = _h(d, w, i_ka)
    lp = _l_prime(d, w, l_o)
    l_eq = l_p + lp
    assert res.h_kv_per_m == pytest.approx(h, rel=1e-12)
    assert res.l_prime_m == pytest.approx(lp, rel=1e-12)
    assert res.l_eq_m == pytest.approx(l_eq, rel=1e-12)
    assert res.u_i1_kv == pytest.approx(0.7 * h * 0.44 * 1.0 * l_eq, rel=1e-12)
    assert res.u_i1_kv == pytest.approx(408.287349, abs=1e-5)


def test_eq_h2_near_flash_hand_calculation():
    """Eq. (H.2): U_i2 = k_s1 k_s2 S q with S = (l_p + l_o) w, q = 10 for LPL I."""
    res = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE))
    s_area = (10.0 + 20.0) * 5.0
    assert res.loop_area_m2 == pytest.approx(s_area)
    assert res.u_i2_kv == pytest.approx(1.0 * 1.0 * s_area * 10.0, rel=1e-12)
    assert res.u_i2_kv == pytest.approx(1500.0)


def test_eq_h3_service_flash_hand_calculation():
    """Eq. (H.3): U_i3 = 0,7 k_s1 k_s2 h l_eq with H.4's printed l_eq = l_p + l_o
    (audit F-09; previously the H.2 length l_p + l' was reused for U_i3)."""
    res = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE))
    h = _h(1.0, 5.0, 50.0)
    l_eq_s3 = 10.0 + 20.0
    assert res.l_eq_s3_m == pytest.approx(l_eq_s3, rel=1e-12)
    assert res.u_i3_kv == pytest.approx(0.7 * 1.0 * 1.0 * h * l_eq_s3, rel=1e-12)
    # The printed-text inconsistency must be disclosed when the lengths differ.
    assert res.l_eq_m != pytest.approx(res.l_eq_s3_m)
    assert any("printed inconsistency" in note for note in res.notes)


@pytest.mark.parametrize("lpl,q", [("I", 10.0), ("II", 7.5), ("III", 5.0), ("IV", 5.0)])
def test_h2_scales_with_lpl_through_q(lpl, q):
    """Table H.1 q drives U_i2 only; U_i1/U_i3 are LPL-independent."""
    res = InducedVoltageEngine.evaluate(InducedVoltageInput(**{**BASE, "lps_class": lpl}))
    assert res.u_i2_kv == pytest.approx(30.0 * 5.0 * q)
    ref = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE))
    assert res.u_i1_kv == pytest.approx(ref.u_i1_kv, rel=1e-12)
    assert res.u_i3_kv == pytest.approx(ref.u_i3_kv, rel=1e-12)


def test_u_i1_scales_linearly_with_down_conductor_coefficient():
    """U_i1 is proportional to k_c; U_i2/U_i3 are not."""
    a = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE, n_down_conductors=1))
    b = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE, n_down_conductors=4))
    assert a.kc == 1.0 and b.kc == 0.44
    assert b.u_i1_kv / a.u_i1_kv == pytest.approx(0.44, rel=1e-12)
    assert a.u_i2_kv == pytest.approx(b.u_i2_kv, rel=1e-12)


def test_shielding_reduces_all_three_components():
    """A mesh shield k_s = 0,12 w must attenuate U_i1, U_i2 and U_i3."""
    open_r = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE))
    shielded = InducedVoltageEngine.evaluate(
        InducedVoltageInput(**BASE, shield_type="mesh", shield_mesh_width_m=0.5)
    )
    ks = 0.12 * 0.5
    assert shielded.ks1 == pytest.approx(ks)
    assert shielded.ks2 == pytest.approx(ks)
    assert shielded.u_i2_kv / open_r.u_i2_kv == pytest.approx(ks * ks, rel=1e-12)
    assert shielded.u_i3_kv / open_r.u_i3_kv == pytest.approx(ks * ks, rel=1e-12)
    # U_i1 carries k_c (which itself becomes K_S1 for a shielded structure) and k_s2.
    assert shielded.u_i1_kv < open_r.u_i1_kv


def test_shielded_structure_kc_is_half_ks1():
    """D-005 oracle: Table H.2 gives k_c = K_S1/2 for a shielded structure.

    docs/62305-4-2024.md L4456-4468: shielded-structure column is 'k_c = K_S1/2'.
    The pre-fix build used K_S1 (no /2) — original assertion retained in
    DEFECT_REGISTER D-005.
    """
    res = InducedVoltageEngine.evaluate(
        InducedVoltageInput(**BASE, shield_type="mesh", shield_mesh_width_m=0.5)
    )
    ks1_single = 0.12 * 0.5
    assert res.kc == pytest.approx(ks1_single / 2.0, rel=1e-12)
    # Hand calculation: U_i1 = 0.7 * h * (K_S1/2) * k_s2 * l_eq
    d, w, l_o, l_p, i_ka = 1.0, 5.0, 20.0, 10.0, 50.0
    h = 0.8 * math.log((d + w) / d) * i_ka
    l_eq = l_p + w * math.log((d + l_o) / d) / math.log((d + w) / d)
    assert res.u_i1_kv == pytest.approx(0.7 * h * (ks1_single / 2.0) * ks1_single * l_eq, rel=1e-12)


def test_kc_follows_the_resolved_structure_shield():
    """D-023: Table H.2 selects k_c from the structure shield, however it was declared."""
    explicit = InducedVoltageEngine.evaluate(
        InducedVoltageInput(
            **BASE,
            n_down_conductors=1,
            structure_shield_type="mesh",
            structure_shield_mesh_width_m=0.5,
        )
    )
    # Hand calculation: K_S1 = 0.12 * 0.5 = 0.06, k_c = 0.03 (the defect returned 1.0).
    assert explicit.kc == pytest.approx(0.03, rel=1e-12)
    # A shielded circuit inside an unshielded structure keeps the down-conductor value.
    unshielded = InducedVoltageEngine.evaluate(
        InducedVoltageInput(
            **BASE, n_down_conductors=2, structure_shield_type="none", shield_type="solid"
        )
    )
    assert unshielded.kc == pytest.approx(0.66)


def test_n_shields_multiplies_k_s2_only():
    """D-024: the Table H.3 NOTE product rule covers k_s2, not k_s1."""
    shield = {"shield_type": "mesh", "shield_mesh_width_m": 0.5}
    one = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE, **shield))
    two = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE, **shield, n_shields=2))
    k = 0.12 * 0.5
    assert two.ks1 == pytest.approx(k, rel=1e-12)
    assert two.ks2 == pytest.approx(k**2, rel=1e-12)
    # Eqs. (H.2)/(H.3) are proportional to k_s1 * k_s2: one extra factor k, not k**2.
    assert two.u_i2_kv / one.u_i2_kv == pytest.approx(k, rel=1e-12)
    assert two.u_i3_kv / one.u_i3_kv == pytest.approx(k, rel=1e-12)


def test_structure_and_circuit_shields_are_independent():
    """D-007 oracle: k_s1 (structure shield) and k_s2 (circuit shield) are
    distinct roles — Eqs (H.2)/(H.3) multiply BOTH, Eq. (H.1) uses k_s2 only.

    A solid circuit shield (1e-4) with NO structure shield must give
    ks1=1, ks2=1e-4: U_i2 scaled by 1e-4, U_i1 by 1e-4, kc unchanged (unshielded
    structure keeps its down-conductor value).
    """
    open_r = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE))
    split = InducedVoltageEngine.evaluate(
        InducedVoltageInput(
            **BASE,
            structure_shield_type="none",
            circuit_shield_type="solid",
        )
    )
    assert split.ks1 == 1.0
    assert split.ks2 == pytest.approx(1e-4)
    assert split.kc == open_r.kc  # structure unshielded -> Table H.2 n-value
    assert split.u_i2_kv == pytest.approx(open_r.u_i2_kv * 1e-4, rel=1e-12)
    assert split.u_i1_kv == pytest.approx(open_r.u_i1_kv * 1e-4, rel=1e-12)
    assert split.u_i3_kv == pytest.approx(open_r.u_i3_kv * 1e-4, rel=1e-12)
    # Legacy fallback disclosure when no separate roles declared:
    assert any("BOTH k_s1 and k_s2" in n for n in split.notes) is False
    legacy = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE, shield_type="solid"))
    assert any("BOTH k_s1 and k_s2" in n for n in legacy.notes)


def test_environment_factor_applies_to_h2_only():
    """Annex H NOTE: U_i2 may be multiplied by the environment factor C_e."""
    base = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE))
    doubled = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE, environment_factor_ce=2.0))
    assert doubled.u_i2_kv == pytest.approx(2.0 * base.u_i2_kv, rel=1e-12)
    assert doubled.u_i1_kv == pytest.approx(base.u_i1_kv, rel=1e-12)
    assert doubled.u_i3_kv == pytest.approx(base.u_i3_kv, rel=1e-12)


# ----------------------------------------------------------------------------------
# Annex H zeroing conditions (quoted in the source)
# ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs",
    [
        {"zone_mesh_width_m": 0.1},  # mesh <= 0,1 m
        {"zone_mesh_width_m": 0.05},
        {"circuit_shielded_bonded_both_ends": True},
        {"fibre_without_metal": True},
        {"live_and_pe_twisted": True},
    ],
)
def test_h_zero_conditions_zero_all_components(kwargs):
    """'It is possible to assume h = 0 ...' -> U_i1 = U_i3 = 0, and q = 0 -> U_i2 = 0.

    All five shielding conditions appear in BOTH the h = 0 list (H.2/H.4) and
    the q = 0 list (H.3).
    """
    res = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE, **kwargs))
    assert res.h_zeroed is True
    assert res.q_zeroed is True
    assert res.h_kv_per_m == 0.0
    assert res.u_i1_kv == 0.0
    assert res.u_i2_kv == 0.0
    assert res.u_i3_kv == 0.0
    assert any("taken as 0" in n for n in res.notes)


def test_no_lps_condition_zeroes_h_but_not_q():
    """D-006 oracle: 'the risk assessment does not require an LPS' appears ONLY
    in the h = 0 list of Annex H, not in the q = 0 list (docs/62305-4-2024.md
    L4405-4425).  Therefore U_i1 = U_i3 = 0 but U_i2 must still be computed.

    (The pre-fix test asserted q_zeroed=True here — original assertion retained
    in DEFECT_REGISTER D-006.)
    """
    res = InducedVoltageEngine.evaluate(
        InducedVoltageInput(**BASE, lps_required_by_risk_assessment=False)
    )
    assert res.h_zeroed is True
    assert res.q_zeroed is False
    assert res.u_i1_kv == 0.0
    assert res.u_i3_kv == 0.0
    assert res.u_i2_kv == pytest.approx(1500.0)  # k_s1*k_s2*S*q = 1*1*150*10


def test_zone_mesh_above_limit_does_not_zero():
    """Only a mesh <= 0,1 m qualifies; 0,2 m must not silently zero the result."""
    res = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE, zone_mesh_width_m=0.2))
    assert res.h_zeroed is False and res.q_zeroed is False
    assert res.u_i1_kv > 0.0


def test_active_conductors_same_cable_zeroes_only_q():
    """'It is possible to assume q = 0' includes 'active conductors in the same cable'.

    That condition is NOT in the h = 0 list, so U_i1/U_i3 must remain non-zero.
    """
    res = InducedVoltageEngine.evaluate(
        InducedVoltageInput(**BASE, active_conductors_same_cable=True)
    )
    assert res.q_zeroed is True
    assert res.h_zeroed is False
    assert res.u_i2_kv == 0.0
    assert res.u_i1_kv > 0.0
    assert res.u_i3_kv > 0.0


# ----------------------------------------------------------------------------------
# Integration with Clause C.2.3.5 / C.1
# ----------------------------------------------------------------------------------


def test_equipment_withstand_from_annex_h_selects_max_by_default():
    box = []
    eq = EquipmentWithstand.from_annex_h(
        uw_kv=4.0, induced_voltage_result=box, **BASE, n_down_conductors=4
    )
    res = box[0]
    assert eq.induced_voltage_kv == pytest.approx(max(res.u_i1_kv, res.u_i2_kv, res.u_i3_kv))
    # Audit F-09 consequence: with H.4's printed l_eq = l_p + l_o = 30 m, U_i3
    # (approx 1505 kV) now exceeds U_i2 (1500 kV) for this geometry; under the
    # pre-audit H.2-length reuse U_i2 dominated. The max-selection assertion
    # above is unchanged; only which component attains the max moved.
    assert eq.induced_voltage_kv == pytest.approx(res.u_i3_kv)


@pytest.mark.parametrize("src,attr", [("S1", "u_i1_kv"), ("S2", "u_i2_kv"), ("S3", "u_i3_kv")])
def test_equipment_withstand_source_selection(src, attr):
    box = []
    eq = EquipmentWithstand.from_annex_h(
        uw_kv=4.0, which_source=src, induced_voltage_result=box, **BASE
    )
    assert eq.induced_voltage_kv == pytest.approx(getattr(box[0], attr))


def test_equipment_withstand_rejects_bad_source():
    with pytest.raises(ValueError, match="which_source"):
        EquipmentWithstand.from_annex_h(uw_kv=4.0, which_source="S9", **BASE)


def test_u_i_feeds_clause_c1_requirement():
    """U_i from Annex H must reduce the required U_p/f per Eq. (C.1).

    D-044/O-2 (2026-12-23 audit): this case has U_i (~408 kV) >> U_w (4 kV).
    Pre-fix the helper returned the raw Eq. (C.1) difference,
    (4.0 - U_i) / 2 = -202.14 kV (original oracle, preserved here); the
    helper now clamps to 0.0 — no permissible SPD level remains."""
    from aegislps_engine.spd_coordination import SPDCoordinationEngine

    eq = EquipmentWithstand.from_annex_h(uw_kv=4.0, which_source="S1", **BASE, n_down_conductors=4)
    assert eq.induced_voltage_kv > eq.uw_kv
    assert (4.0 - eq.induced_voltage_kv) / 2.0 == pytest.approx(-202.14, abs=0.01)
    u_req = SPDCoordinationEngine.calculate_required_upf_c1(
        eq.uw_kv, eq.induced_voltage_kv, eq.reflection_coefficient_kr
    )
    assert u_req == 0.0


def test_shielded_installation_yields_zero_and_restores_full_withstand():
    """With U_i = 0 (Annex H shielding conditions) Eq. (C.1) reduces to U_w / k_r."""
    from aegislps_engine.spd_coordination import SPDCoordinationEngine

    eq = EquipmentWithstand.from_annex_h(
        uw_kv=4.0, which_source="max", **BASE, live_and_pe_twisted=True
    )
    assert eq.induced_voltage_kv == 0.0
    assert SPDCoordinationEngine.calculate_required_upf_c1(4.0, 0.0, 2.0) == pytest.approx(2.0)


# ----------------------------------------------------------------------------------
# Domain validation
# ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad",
    [
        {"circuit_vertical_length_m": 0.0},
        {"circuit_horizontal_length_m": -1.0},
        {"mesh_width_m": 0.0},
        {"distance_to_down_conductor_m": 0.0},
        {"inducing_current_ka": 0.0},
        {"environment_factor_ce": 0.0},
        {"lps_class": "V"},
        {"shield_type": "mesh"},  # width missing
        {"shield_type": "bogus"},
        {"zone_mesh_width_m": 0.0},
        {"circuit_vertical_length_m": float("nan")},
    ],
)
def test_input_validation(bad):
    with pytest.raises(ValueError):
        InducedVoltageInput(**{**BASE, **bad})


def test_zeroing_notes_are_disclosed():
    """The result must state WHY the voltage was zeroed, never zero it silently."""
    res = InducedVoltageEngine.evaluate(InducedVoltageInput(**BASE, zone_mesh_width_m=0.05))
    joined = " ".join(res.notes)
    assert "mesh width 0.05 m" in joined
    assert "Annex H is INFORMATIVE" in joined
