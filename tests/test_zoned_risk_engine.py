"""Zoned risk engine: paths the Annex F case studies do not exercise, validation and API.

Expected numbers are hand calculations from IEC 62305-2:2024 Annex A/B, not engine output.
"""

import copy
import json
import math
from pathlib import Path

import pytest
from aegislps_engine.zoned_risk import ZonedRiskEngine, ZonedRiskInput
from fastapi.testclient import TestClient
from pydantic import ValidationError

PRESETS = Path(__file__).resolve().parents[1] / "apps" / "web" / "src" / "calculationPresets.json"
ENDPOINT = "/api/v1/calculations/zoned-risk-2024"


@pytest.fixture()
def house() -> dict:
    """GUI preset: the Annex F.2 house."""
    presets = json.loads(PRESETS.read_text(encoding="utf-8"))["presets"]
    return copy.deepcopy(next(p["payload"] for p in presets if p["id"] == "zoned-risk-2024"))


@pytest.fixture()
def critical(house: dict) -> dict:
    """House with one power line and life-critical internal systems."""
    house["lines"] = house["lines"][:1]
    zone = house["zones"][0]
    zone["internal_systems"] = zone["internal_systems"][:1]
    zone["internal_failure_endangers_life"] = True
    return house


def _evaluate(payload: dict):
    return ZonedRiskEngine().evaluate(ZonedRiskInput(**payload))


def _components(payload: dict) -> dict[str, float]:
    return _evaluate(payload).zones[0].components.model_dump()


def test_adjacent_structure_adds_n_dj_to_line_events(critical: dict):
    before = _evaluate(critical)
    critical["lines"][0]["adjacent_structure"] = {
        "length_m": 10.0,
        "width_m": 20.0,
        "height_m": 5.0,
        "location": "surrounded_by_same_height_or_smaller",
        "installation": "hv_with_separate_winding_transformer",
    }
    after = _evaluate(critical)
    # Eq. (A.3): A_DJ = 200 + 30*30 + 9*pi*25; Eq. (A.6): N_SG * A_DJ * 0.5 * 0.2 * 1e-6.
    n_dj = 8.0 * (200.0 + 900.0 + 225.0 * math.pi) * 0.5 * 0.2 * 1e-6
    assert after.line_events[0].n_dj == pytest.approx(n_dj, rel=1e-12)
    ratio = (0.32 + n_dj) / 0.32  # Table 3: R_U, R_V, R_W use N_L + N_DJ
    old, new = before.zones[0].components, after.zones[0].components
    for name in ("r_u", "r_v1", "r_v2", "r_w1"):
        assert getattr(new, name) == pytest.approx(getattr(old, name) * ratio, rel=1e-9)
    assert new.r_z1 == pytest.approx(old.r_z1, rel=1e-12)
    assert new.r_b1 == pytest.approx(old.r_b1, rel=1e-12)


def test_bonded_shield_uses_tables_b9_and_b11(critical: dict):
    base = _components(critical)
    critical["lines"][0].update(
        shielding="shielded_aerial",
        shield_bonded_to_equipment_bar=True,
        shield_resistance_ohm_per_km=3.0,
    )
    shielded = _components(critical)
    # Table B.11, U_w = 2.5 kV, 1 < R_S <= 5: P_LD = 0.6. Table B.9: C_LD = 1, C_LI = 0.
    assert shielded["r_w1"] == pytest.approx(0.6 * base["r_w1"], rel=1e-12)
    assert shielded["r_v2"] == pytest.approx(0.6 * base["r_v2"], rel=1e-12)
    assert shielded["r_z1"] == 0.0


def test_high_soil_resistivity_enlarges_buried_line_collection_area(critical: dict):
    section = critical["lines"][0]["sections"][0]
    section["routing"] = "buried"
    critical["lines"][0]["shielding"] = "buried_unshielded"
    # A.4 NOTE 3: 40 * 0.3 * L = 0.6 * sqrt(400) * L at the 400 ohm.m reference.
    assert _evaluate(critical).line_events[0].n_l == pytest.approx(8.0 * 12.0 * 1000.0 * 1e-6)
    section["soil_resistivity_ohm_m"] = 1600.0
    assert _evaluate(critical).line_events[0].n_l == pytest.approx(8.0 * 24.0 * 1000.0 * 1e-6)


def test_unknown_section_length_is_1000_m_and_disclosed(critical: dict):
    critical["lines"][0]["sections"][0]["length_m"] = None
    result = _evaluate(critical)
    assert result.line_events[0].n_l == pytest.approx(0.32)
    assert any("1000 m assumed" in note for note in result.calculation_notes)


def test_coordinated_spd_reduces_p_c_only_with_an_lps(critical: dict):
    """B.5 NOTE 1: without an LPS the SPD helps for S2-S4 but not for S1."""
    base = _components(critical)
    critical["zones"][0]["internal_systems"][0]["coordinated_spd_lpl"] = "II"
    with_spd = _components(critical)
    assert with_spd["r_c1"] == pytest.approx(base["r_c1"], rel=1e-12)
    for name in ("r_m1", "r_w1", "r_z1"):
        assert with_spd[name] == pytest.approx(0.02 * base[name], rel=1e-12)
    critical["lps_class"] = "IV"
    assert _components(critical)["r_c1"] == pytest.approx(0.02 * base["r_c1"], rel=1e-12)


def test_spatial_shields_reduce_p_ms_quadratically(critical: dict):
    base = _components(critical)
    critical["structure_shield_mesh_width_m"] = 5.0  # K_S1 = 0.6
    critical["zones"][0]["shield_mesh_widths_m"] = [2.0, 1.0]  # K_S2 = 0.24 * 0.12
    expected = base["r_m1"] * (0.6 * 0.24 * 0.12) ** 2
    assert _components(critical)["r_m1"] == pytest.approx(expected, rel=1e-9)


def test_c_ld_note_7_for_systems_without_a_conducted_path(critical: dict):
    """Table B.9 NOTE 7: C_LD = 0 needs a shielded system or demonstrated U_i <= U_w."""
    critical["lines"] = []
    system = critical["zones"][0]["internal_systems"][0]
    system["line_id"] = None
    exposed = _components(critical)
    assert exposed["r_c1"] > 0.0
    assert exposed["r_u"] == exposed["r_v2"] == exposed["r_w1"] == exposed["r_z1"] == 0.0
    system["induced_voltage_below_u_w_demonstrated"] = True
    assert _components(critical)["r_c1"] == 0.0
    system["induced_voltage_below_u_w_demonstrated"] = False
    system["wiring"] = "bonded_shield_or_metal_conduit"
    assert _components(critical)["r_c1"] == 0.0


def test_explosion_zone_includes_both_loss_types(critical: dict):
    zone = critical["zones"][0]
    zone.update(
        fire_risk_level="explosion_zone_1_21",
        loss_category="very_high",
        persons_hours_per_year=876.0,
        internal_failure_causes_physical_damage=True,
    )
    values = _components(critical)
    # Table 3: L1 and L2 differ only by P_P = 0.1 when L_O1 = L_O2 and L_F1 = L_F2.
    for l1, l2 in (("r_b1", "r_b2"), ("r_c1", "r_c2"), ("r_w1", "r_w2"), ("r_z1", "r_z2")):
        assert values[l2] > 0.0
        assert values[l1] == pytest.approx(0.1 * values[l2], rel=1e-12)


def test_zone_total_adds_loss_types_l1_and_l2(house: dict):
    """Eqs. (6)-(8): the value compared with R_T is R_L1 + R_L2, not R_L1 alone."""
    zone = _evaluate(house).zones[0]
    assert zone.risk_l1 < 1e-5 < zone.risk_total
    assert zone.risk_total == pytest.approx(zone.risk_l1 + zone.risk_l2)
    assert zone.risk_within_tolerable is False
    assert zone.dominant_component == "r_v2"


def test_surroundings_risk_withholds_a_favourable_verdict_only(house: dict):
    house["surroundings_can_be_endangered"] = True
    exceeded = _evaluate(house)
    assert exceeded.risk_assessment_complete is False
    assert exceeded.protection_required is True  # already above R_T without Annex E
    for line in house["lines"]:
        line["bonding_spd_lpl"] = "I"
    below = _evaluate(house)
    assert below.zones[0].risk_total < below.tolerable_risk_rt
    assert below.protection_required is None
    assert below.zones[0].risk_within_tolerable is None
    assert below.status.startswith("INCOMPLETE")


def test_loss_override_is_applied_and_disclosed(house: dict):
    base = _components(house)
    house["zones"][0]["loss_override"] = {"basis": "site study 7", "l_f2": 0.01}
    result = _evaluate(house)
    assert result.zones[0].components.r_b2 == pytest.approx(base["r_b2"] * 0.5, rel=1e-12)
    assert result.zones[0].components.r_b1 == pytest.approx(base["r_b1"], rel=1e-12)
    assert any("site study 7" in note for note in result.calculation_notes)


def _set(path: str, value):
    def mutate(payload: dict) -> None:
        *parents, last = path.split("/")
        node = payload
        for key in parents:
            node = node[int(key)] if isinstance(node, list) else node[key]
        node[last] = value

    return mutate


def _drop(path: str):
    def mutate(payload: dict) -> None:
        *parents, last = path.split("/")
        node = payload
        for key in parents:
            node = node[int(key)] if isinstance(node, list) else node[key]
        del node[last]

    return mutate


SYSTEM = "zones/0/internal_systems/0"
INVALID = {
    # Omissions that would silently remove a component.
    "missing adjacent structure": _drop("lines/0/adjacent_structure"),
    "missing direct-strike exposure": _drop("zones/0/persons_exposed_to_direct_strike"),
    "missing life-safety flag": _drop("zones/0/internal_failure_endangers_life"),
    "missing internal systems": _drop("zones/0/internal_systems"),
    "missing surroundings statement": _drop("surroundings_can_be_endangered"),
    "line feeding no system": _set("zones/0/internal_systems", []),
    "misspelt field": _set("zones/0/fire_provision", "automatic"),
    # Credits without their precondition.
    "LPS-protected area without LPS": _set("zones/0/exposed_area_protected_by_lps", True),
    "natural LPS measure without framework": _set("zones/0/protection_measures", ["natural_lps"]),
    "natural LPS on masonry": _set("natural_lps_bonded", True),
    "class I variant without class I": _set("protection_variant", "metal_roof_full_protection"),
    "bonded shield without resistance": lambda p: p["lines"][0].update(
        shielding="shielded_aerial", shield_bonded_to_equipment_bar=True
    ),
    "resistance on unshielded line": _set("lines/0/shield_resistance_ohm_per_km", 1.0),
    "fire provisions in explosion zone": lambda p: p["zones"][0].update(
        fire_risk_level="explosion_zone_1_21",
        fire_provisions="automatic",
        internal_failure_endangers_life=True,
        internal_failure_causes_physical_damage=True,
    ),
    "explosion zone without footnote a/b": _set("zones/0/fire_risk_level", "explosion_zone_1_21"),
    "P_SPD override without basis": _set(
        f"{SYSTEM}/p_spd_override", dict.fromkeys(("S1", "S2", "S3", "S4"), 0.002)
    ),
    "partial P_SPD override": lambda p: p["zones"][0]["internal_systems"][0].update(
        p_spd_override={"S1": 0.002}, p_spd_override_basis="study"
    ),
    # Inconsistent or non-physical data.
    "unknown line": _set(f"{SYSTEM}/line_id", "gas"),
    "system weaker than its line": _set(f"{SYSTEM}/u_w_kv", 1.0),
    "duplicate line ids": _set("lines/1/id", "power"),
    "boolean as number": _set("nsg_per_km2_year", True),
    "non-finite number": _set("structure_height_m", float("inf")),
    "zero height": _set("structure_height_m", 0.0),
    "hours above a year": _set("zones/0/persons_hours_per_year", 9000.0),
}


@pytest.mark.parametrize("case", INVALID)
def test_invalid_or_incomplete_inputs_are_rejected(house: dict, case: str):
    INVALID[case](house)
    with pytest.raises(ValidationError):
        ZonedRiskInput(**house)


def test_api_round_trip_and_validation(house: dict):
    from aegislps_api.main import app

    client = TestClient(app)
    response = client.post(ENDPOINT, json=house)
    assert response.status_code == 200
    body = response.json()
    assert body["zones"][0]["risk_total"] == pytest.approx(1.793e-5, rel=1e-3)  # Table F.8
    assert body["protection_required"] is True
    assert "do not certify" in body["scope_note"]

    del house["lines"][0]["adjacent_structure"]
    rejected = client.post(ENDPOINT, json=house)
    assert rejected.status_code == 422
    assert "adjacent_structure" in rejected.text


def test_benchmark_oracles_stay_in_step_with_the_engines(capsys: pytest.CaptureFixture[str]):
    """bench_core.py once kept an oracle the engine had deliberately withdrawn (D-026)."""
    import importlib.util

    path = Path(__file__).resolve().parents[1] / "benchmarks" / "bench_core.py"
    spec = importlib.util.spec_from_file_location("bench_core", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    exit_code = module.main(["--iterations", "1"])
    assert exit_code == 0, capsys.readouterr().out
