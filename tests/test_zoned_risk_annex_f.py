"""IEC 62305-2:2024 Annex F case studies as published oracles for the zoned risk engine.

Inputs come from Tables F.1-F.3/F.7 (house), F.10-F.12/F.16-F.20 (office building) and
F.25-F.26/F.30-F.34 (hospital). Expected values are the published results, not values
taken from this software. Annex F prints three decimals (Table F.38: four) and
says that rounded intermediate values cause small differences.
"""

import pytest
from aegislps_engine.zoned_risk import ZonedRiskEngine, ZonedRiskInput, ZonedRiskResult

POWER_WIRING = "same_conduit_0_1m_or_10m2"  # Table B.10, K_S3 = 0,2
COMPONENTS = {
    "R_AT": ("r_at",),
    "R_AD": ("r_ad",),
    "R_B": ("r_b1", "r_b2"),
    "R_C": ("r_c1", "r_c2"),
    "R_M": ("r_m1", "r_m2"),
    "R_U": ("r_u",),
    "R_V": ("r_v1", "r_v2"),
    "R_W": ("r_w1", "r_w2"),
    "R_Z": ("r_z1", "r_z2"),
}


def _evaluate(**kwargs) -> ZonedRiskResult:
    return ZonedRiskEngine().evaluate(ZonedRiskInput(**kwargs))


def _assert_table(actual: float, published: float, digits: int = 3) -> None:
    """Match a printed value: half a unit in the last place, plus 0.5 % for rounded inputs."""
    assert actual == pytest.approx(published, abs=0.5 * 10**-digits + 0.005 * published)


def _assert_risk(result: ZonedRiskResult, zone_id: str, published: dict[str, float]) -> None:
    zone = next(z for z in result.zones if z.zone_id == zone_id)
    values = zone.components.model_dump()
    for name, fields in COMPONENTS.items():
        _assert_table(sum(values[field] for field in fields) * 1e5, published.get(name, 0.0))
    _assert_table(zone.risk_total * 1e5, published["R"])
    assert zone.risk_total == pytest.approx(sum(values.values()))
    assert zone.risk_within_tolerable is (published["R"] <= 1.0)


# --------------------------------------------------------------------------- house


def _house(bonding_spd_lpl: str = "none") -> ZonedRiskResult:
    def line(line_id: str, length: float, u_w: float) -> dict:
        return {
            "id": line_id,
            "sections": [
                {
                    "length_m": length,
                    "routing": "aerial",
                    "installation": "lv_telecom_or_data",
                    "environment": "rural",
                }
            ],
            "adjacent_structure": None,
            "u_w_kv": u_w,
            "shielding": "aerial_unshielded",
            "bonding_spd_lpl": bonding_spd_lpl,
        }

    return _evaluate(
        structure_length_m=15.0,
        structure_width_m=20.0,
        structure_height_m=6.0,
        nsg_per_km2_year=8.0,
        structure_location="isolated",
        structure_type="wood_masonry",
        lps_class="none",
        surroundings_can_be_endangered=False,
        lines=[line("power", 1000.0, 2.5), line("telecom", 800.0, 1.5)],
        zones=[
            {
                "id": "Z2",
                "surface_type": "asphalt_linoleum_wood",
                "persons_exposed_to_direct_strike": False,
                "fire_risk_level": "fire_low",
                "internal_systems": [
                    {"id": "power", "line_id": "power", "u_w_kv": 2.5, "wiring": POWER_WIRING},
                    {
                        "id": "telecom",
                        "line_id": "telecom",
                        "u_w_kv": 1.5,
                        "wiring": "unshielded_uncontrolled_loops",
                    },
                ],
                "loss_category": "low",
                "internal_failure_endangers_life": False,
                "internal_failure_causes_physical_damage": False,
                "persons_hours_per_year": 4380.0,
            }
        ],
    )


def test_house_event_rates_match_tables_f4_and_f5():
    result = _house()
    assert result.collection_area_ad_m2 == pytest.approx(2.58e3, rel=2e-3)
    assert result.annual_events_nd == pytest.approx(2.06e-2, rel=5e-3)
    assert result.annual_events_nm == pytest.approx(7.5e-1, rel=5e-3)
    power, telecom = result.line_events
    assert power.n_l == pytest.approx(3.2e-1)
    assert power.n_i == pytest.approx(3.07, rel=5e-3)
    assert telecom.n_l == pytest.approx(2.56e-1)
    assert telecom.n_i == pytest.approx(6.17, rel=5e-3)
    assert power.n_dj == telecom.n_dj == 0.0


def test_house_unprotected_risk_matches_table_f8():
    result = _house()
    _assert_risk(result, "Z2", {"R_B": 0.062, "R_U": 0.003, "R_V": 1.728, "R": 1.793})
    assert result.protection_required is True
    assert result.risk_assessment_complete is True


def test_house_with_bonding_spds_matches_table_f9():
    result = _house("IV")
    _assert_risk(result, "Z2", {"R_B": 0.062, "R_V": 0.086, "R": 0.149})
    assert result.protection_required is False


# ------------------------------------------------------------------ office building


def _power_line(lv_length_m: float, bonding_spd_lpl: str) -> dict:
    def section(length: float, installation: str) -> dict:
        return {
            "length_m": length,
            "routing": "buried",
            "installation": installation,
            "environment": "suburban",
        }

    return {
        "id": "power",
        "sections": [
            section(1000.0, "hv_with_separate_winding_transformer"),
            section(lv_length_m, "lv_telecom_or_data"),
        ],
        "adjacent_structure": None,
        "u_w_kv": 2.5,
        "shielding": "buried_unshielded",
        "bonding_spd_lpl": bonding_spd_lpl,
    }


def _outdoor_zone(zone_id: str, surface: str, hours: float, *, roof: bool, **extra) -> dict:
    return {
        "id": zone_id,
        "surface_type": surface,
        "persons_exposed_to_direct_strike": roof,
        "fire_risk_level": "none",
        "internal_systems": [],
        "loss_category": "low",
        "internal_failure_endangers_life": False,
        "internal_failure_causes_physical_damage": False,
        "persons_hours_per_year": hours,
        **extra,
    }


def _office(*, protected: bool) -> ZonedRiskResult:
    spd = "II" if protected else "none"
    systems = [
        {
            "id": "power",
            "line_id": "power",
            "u_w_kv": 2.5,
            "wiring": POWER_WIRING,
            "coordinated_spd_lpl": spd,
        },
        # Fed by metal-free optical fibre; unshielded copper inside the building.
        {
            "id": "telecom",
            "line_id": None,
            "u_w_kv": 1.5,
            "wiring": "unshielded_uncontrolled_loops",
            "coordinated_spd_lpl": spd,
        },
    ]

    def indoor(zone_id: str, fire: str, provisions: str, hours: float, category: str) -> dict:
        return {
            "id": zone_id,
            "surface_type": "asphalt_linoleum_wood",
            "persons_exposed_to_direct_strike": False,
            "fire_risk_level": fire,
            "fire_provisions": provisions,
            "internal_systems": systems,
            "loss_category": category,
            "internal_failure_endangers_life": False,
            "internal_failure_causes_physical_damage": False,
            "persons_hours_per_year": hours,
            "tolerable_frequency_ft": 0.05,
        }

    return _evaluate(
        structure_length_m=20.0,
        structure_width_m=40.0,
        structure_height_m=25.0,
        nsg_per_km2_year=4.0,
        structure_location="isolated",
        structure_type="continuous_rc_or_metal_framework",
        lps_class=spd,
        surroundings_can_be_endangered=False,
        lines=[_power_line(100.0, spd)],
        zones=[
            _outdoor_zone("Z1", "marble_ceramic", 175.0, roof=False),
            _outdoor_zone(
                "Z2",
                "asphalt_linoleum_wood",
                18.0,
                roof=True,
                exposed_area_protected_by_lps=protected,
            ),
            indoor("Z3", "fire_high", "automatic", 440.0, "normal"),
            indoor("Z4", "fire_low", "passive_or_manual", 2630.0, "normal"),
            indoor("Z5", "fire_low", "automatic", 2200.0, "high"),
        ],
    )


def test_office_event_rates_match_table_f14():
    result = _office(protected=False)
    assert result.collection_area_ad_m2 == pytest.approx(2.75e4, rel=2e-3)
    assert result.annual_events_nd == pytest.approx(1.1e-1, rel=5e-3)
    assert result.annual_events_nm == pytest.approx(3.98e-1, rel=5e-3)
    line = result.line_events[0]
    assert line.n_l == pytest.approx(4.8e-3 + 2.4e-3)
    assert line.n_i == pytest.approx(4.61e-2 + 2.31e-2, rel=5e-3)


@pytest.mark.parametrize(
    ("zone", "published"),
    [
        ("Z1", {"R_AT": 0.002, "R": 0.002}),
        ("Z2", {"R_AD": 2.259, "R": 2.259}),
        ("Z3", {"R_B": 5.770, "R_V": 0.756, "R": 6.526}),
        ("Z4", {"R_B": 0.179, "R_V": 0.023, "R": 0.202}),
        ("Z5", {"R_B": 0.137, "R_V": 0.018, "R": 0.156}),
    ],
)
def test_office_unprotected_risk_matches_table_f21(zone: str, published: dict[str, float]):
    _assert_risk(_office(protected=False), zone, published)


@pytest.mark.parametrize(
    ("zone", "published"),
    [
        ("Z1", {"R": 0.0}),
        ("Z2", {"R_AD": 0.113, "R": 0.113}),
        ("Z3", {"R_B": 0.577, "R_V": 0.015, "R": 0.592}),
        ("Z4", {"R_B": 0.018, "R": 0.018}),
        ("Z5", {"R_B": 0.014, "R": 0.014}),
    ],
)
def test_office_protected_risk_matches_table_f23(zone: str, published: dict[str, float]):
    result = _office(protected=True)
    _assert_risk(result, zone, published)
    assert result.governing_zone_id == "Z3"
    assert result.protection_required is False


@pytest.mark.parametrize("zone", ["Z3", "Z4", "Z5"])
@pytest.mark.parametrize(
    ("protected", "published"),
    [
        # Table F.22
        (False, {"f_c": 0.11, "f_m": 0.398, "f_w": 0.007, "f_z": 0.0692, "F": 0.584}),
        # Table F.24
        (True, {"f_c": 0.004, "f_m": 0.008, "f_w": 0.0, "f_z": 0.001, "F": 0.014}),
    ],
)
def test_office_damage_frequency_matches_tables_f22_and_f24(
    zone: str, protected: bool, published: dict[str, float]
):
    result = next(z for z in _office(protected=protected).zones if z.zone_id == zone)
    for name, value in result.frequency.model_dump().items():
        _assert_table(value, published[name])
    _assert_table(result.frequency_total, published["F"])
    assert result.frequency_within_tolerable is protected


# ------------------------------------------------------------------------- hospital


def _hospital(*, protected: bool) -> ZonedRiskResult:
    def indoor(
        zone_id: str, fire: str, hours: float, category: str, wiring: str, f_t: float, p_spd: float
    ) -> dict:
        system = {"id": "power", "line_id": "power", "u_w_kv": 2.5, "wiring": wiring}
        if protected:
            system["p_spd_override"] = dict.fromkeys(("S1", "S2", "S3", "S4"), p_spd)
            system["p_spd_override_basis"] = "Annex F.4.7"
        return {
            "id": zone_id,
            "surface_type": "asphalt_linoleum_wood",
            "persons_exposed_to_direct_strike": False,
            "fire_risk_level": fire,
            "fire_provisions": "automatic",
            "internal_systems": [system],
            "loss_category": category,
            "internal_failure_endangers_life": True,
            "internal_failure_causes_physical_damage": False,
            "persons_hours_per_year": hours,
            "tolerable_frequency_ft": f_t,
        }

    lpl = "II" if protected else "none"
    very_high = ("very_high", "same_cable_or_0_5m2", 0.01, 0.002)
    return _evaluate(
        structure_length_m=50.0,
        structure_width_m=150.0,
        structure_height_m=10.0,
        nsg_per_km2_year=8.0,
        structure_location="isolated",
        structure_type="continuous_rc_or_metal_framework",
        lps_class=lpl,
        surroundings_can_be_endangered=False,
        lines=[_power_line(50.0, lpl)],
        zones=[
            _outdoor_zone("Z1", "agricultural_concrete", 175.0, roof=False),
            _outdoor_zone(
                "Z2",
                "asphalt_linoleum_wood",
                90.0,
                roof=True,
                exposed_area_protected_by_lps=protected,
                protection_measures=["warning_notice"] if protected else [],
            ),
            indoor("Z3", "fire_ordinary", 8760.0, "high", POWER_WIRING, 0.05, 0.01),
            indoor("Z4", "fire_low", 3100.0, *very_high),
            indoor("Z5", "fire_low", 8760.0, *very_high),
        ],
    )


def test_hospital_event_rates_match_tables_f27_and_f28():
    result = _hospital(protected=False)
    assert result.collection_area_ad_m2 == pytest.approx(2.23e4, rel=2e-3)
    assert result.annual_events_nd == pytest.approx(1.79e-1, rel=5e-3)
    assert result.annual_events_nm == pytest.approx(4.70e-1, rel=5e-3)
    assert result.line_events[0].n_l == pytest.approx(1.2e-2)
    assert result.line_events[0].n_i == pytest.approx(1.15e-1, rel=5e-3)


HOSPITAL_F35 = {
    "Z1": {"R_AT": 0.036, "R": 0.036},
    "Z2": {"R_AD": 18.357, "R": 18.357},
    "Z3": {
        "R_AT": 0.002,
        "R_B": 3.572,
        "R_C": 17.862,
        "R_M": 1.881,
        "R_V": 0.480,
        "R_W": 1.200,
        "R_Z": 11.531,
        "R": 36.528,
    },
    "Z4": {
        "R_AT": 0.001,
        "R_B": 0.484,
        "R_C": 63.213,
        "R_M": 0.017,
        "R_V": 0.065,
        "R_W": 4.247,
        "R_Z": 40.807,
        "R": 108.834,
    },
    "Z5": {
        "R_AT": 0.002,
        "R_B": 0.714,
        "R_C": 178.619,
        "R_M": 0.047,
        "R_V": 0.096,
        "R_W": 12.000,
        "R_Z": 115.308,
        "R": 306.787,
    },
}
HOSPITAL_F37 = {
    "Z1": {"R_AT": 0.002, "R": 0.002},
    "Z2": {"R_AD": 0.092, "R": 0.092},
    "Z3": {
        "R_B": 0.357,
        "R_C": 0.179,
        "R_M": 0.019,
        "R_V": 0.010,
        "R_W": 0.012,
        "R_Z": 0.115,
        "R": 0.692,
    },
    "Z4": {
        "R_B": 0.048,
        "R_C": 0.126,
        "R_V": 0.001,
        "R_W": 0.008,
        "R_Z": 0.082,
        "R": 0.266,
    },
    "Z5": {
        "R_B": 0.071,
        "R_C": 0.357,
        "R_V": 0.002,
        "R_W": 0.024,
        "R_Z": 0.231,
        "R": 0.685,
    },
}


@pytest.mark.parametrize("zone", HOSPITAL_F35)
def test_hospital_unprotected_risk_matches_table_f35(zone: str):
    _assert_risk(_hospital(protected=False), zone, HOSPITAL_F35[zone])


@pytest.mark.parametrize("zone", HOSPITAL_F37)
def test_hospital_protected_risk_matches_table_f37(zone: str):
    result = _hospital(protected=True)
    _assert_risk(result, zone, HOSPITAL_F37[zone])
    assert result.protection_required is False


@pytest.mark.parametrize(
    ("protected", "zone", "published", "digits"),
    [
        # Table F.36
        (False, "Z3", (0.179, 0.019, 0.012, 0.115, 0.325), 3),
        (False, "Z4", (0.179, 0.0, 0.012, 0.115, 0.306), 3),
        (False, "Z5", (0.179, 0.0, 0.012, 0.115, 0.306), 3),
        # Table F.38
        (True, "Z3", (0.0018, 0.0002, 0.0001, 0.0011, 0.0032), 4),
        (True, "Z4", (0.0004, 0.0, 0.0, 0.0002, 0.0006), 4),
        (True, "Z5", (0.0004, 0.0, 0.0, 0.0002, 0.0006), 4),
    ],
)
def test_hospital_damage_frequency_matches_tables_f36_and_f38(
    protected: bool, zone: str, published: tuple[float, ...], digits: int
):
    result = next(z for z in _hospital(protected=protected).zones if z.zone_id == zone)
    actual = (*result.frequency.model_dump().values(), result.frequency_total)
    for value, expected in zip(actual, published, strict=True):
        _assert_table(value, expected, digits)
    assert result.frequency_within_tolerable is protected
