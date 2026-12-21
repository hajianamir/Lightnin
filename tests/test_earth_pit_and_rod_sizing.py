import pytest
from aegislps_engine.earth_pit import EarthPitEngine, EarthPitSizingInput
from aegislps_engine.earth_rod_sizing import EarthRodSizingEngine, EarthRodSizingInput


def test_earth_pit_sizing_and_gem_backfill():
    engine = EarthPitEngine()
    inp = EarthPitSizingInput(
        is_disconnect_testing_required=True,
        traffic_loading_area="car_park",  # IEC 62561-5 class M use case
        electrode_rod_diameter_mm=16.0,
        auger_hole_diameter_mm=100.0,
        treatment_depth_m=3.0,
        enhancement_material="carbon_gem",
        native_soil_resistivity_ohm_m=150.0,
        backfill_resistivity_ohm_m=0.05,  # explicit fixture input, not a standard default
        backfill_bulk_density_kg_m3=1200.0,  # explicit fixture input, not a standard default
    )
    res = engine.evaluate_earth_pit_and_backfill(inp)
    assert res.is_pit_required is True
    assert res.iec_62561_5_load_class == "Class M"
    assert res.iec_62561_5_type_test_load_kn == 15.0
    assert res.verification_load_kn == res.iec_62561_5_type_test_load_kn
    assert res.en124_load_class == "Not assessed (EN 124 is not applied)"
    assert any(
        "confirm the manufacturer's declared load rating" in s
        for s in res.engineering_specifications
    )
    # Dimensions remain indicative; IEC 62561-5 load classes do not prescribe them.
    assert res.pit_inner_diameter_mm >= 250.0
    # Cylindrical annulus volume V = pi * (r_hole^2 - r_rod^2) * L = pi * (0.05^2 - 0.008^2) * 3.0 = 0.022959 m^3:
    assert res.backfill_volume_m3 == pytest.approx(0.023, abs=1e-3)
    # Dwight single vertical rod R_1 = (150 / (2*pi*3)) * (ln(12 / 0.008) - 1) = 50.2400 ohm:
    assert res.unconditioned_resistance_single_rod_ohm == pytest.approx(50.24, abs=0.01)
    # Explicit fixture-only bulk density gives 27.551 kg (rounded in result to 0.1 kg) and 2 bags.
    assert res.backfill_mass_kg == pytest.approx(27.6, abs=0.05)
    assert res.number_of_25kg_bags == 2
    # Two-cylinder estimate uses the explicit fixture rho_c=0.05 ohm.m and native rho=150 ohm.m:
    # R=(rho_c/(2*pi*L))*ln(r_hole/r_rod)+(rho/(2*pi*L))*(ln(4L/r_hole)-1).
    assert res.conditioned_resistance_single_rod_ohm == pytest.approx(35.66, abs=0.01)
    assert res.resistance_reduction_percentage == pytest.approx(29.0, abs=0.1)
    # Product conformity, selected housing and site performance are not verified.
    assert res.status == "SIZED_INDICATIVE_NOT_VERIFIED"


@pytest.mark.parametrize(
    "field, value",
    [
        ("backfill_resistivity_ohm_m", 0.0),
        ("backfill_resistivity_ohm_m", float("inf")),
        ("backfill_bulk_density_kg_m3", -1.0),
        ("backfill_bulk_density_kg_m3", True),
    ],
)
def test_earth_pit_optional_backfill_properties_are_validated(field: str, value: object):
    kwargs = {
        "is_disconnect_testing_required": True,
        "traffic_loading_area": "pedestrian",
        "electrode_rod_diameter_mm": 16.0,
        "auger_hole_diameter_mm": 100.0,
        "treatment_depth_m": 3.0,
        "enhancement_material": "carbon_gem",
        "native_soil_resistivity_ohm_m": 150.0,
        field: value,
    }
    with pytest.raises(ValueError):
        EarthPitSizingInput(**kwargs)


def test_earth_pit_does_not_invent_backfill_properties():
    result = EarthPitEngine().evaluate_earth_pit_and_backfill(
        EarthPitSizingInput(
            is_disconnect_testing_required=True,
            traffic_loading_area="pedestrian",
            electrode_rod_diameter_mm=16.0,
            auger_hole_diameter_mm=100.0,
            treatment_depth_m=3.0,
            enhancement_material="carbon_gem",
            native_soil_resistivity_ohm_m=150.0,
        )
    )
    assert result.backfill_volume_m3 > 0.0
    assert result.backfill_mass_kg is None
    assert result.number_of_25kg_bags is None
    assert result.conditioned_resistance_single_rod_ohm is None
    assert result.resistance_reduction_percentage is None
    assert any("NOT CALCULABLE" in s for s in result.engineering_specifications)


@pytest.mark.parametrize(
    ("traffic_area", "expected_class", "expected_load_kn"),
    [
        ("pedestrian", "Class L", 4.0),
        ("car_park", "Class M", 15.0),
        ("roadway_heavy", "Class H", 30.0),
    ],
)
def test_earth_pit_maps_use_case_to_iec_62561_5_load_test(
    traffic_area: str, expected_class: str, expected_load_kn: float
):
    result = EarthPitEngine().evaluate_earth_pit_and_backfill(
        EarthPitSizingInput(
            is_disconnect_testing_required=True,
            traffic_loading_area=traffic_area,
            electrode_rod_diameter_mm=16.0,
            auger_hole_diameter_mm=100.0,
            treatment_depth_m=3.0,
            enhancement_material="native_backfill",
            native_soil_resistivity_ohm_m=150.0,
        )
    )
    assert result.iec_62561_5_load_class == expected_class
    assert result.iec_62561_5_type_test_load_kn == expected_load_kn
    assert "EN 124 is not applied" in result.en124_load_class
    assert any(
        "does not prescribe these dimensions" in s for s in result.engineering_specifications
    )


def test_earth_rod_sizing_multi_material():
    engine = EarthRodSizingEngine()

    # 1. Copper bonded steel (5/8" / 16mm)
    inp_cu_bond = EarthRodSizingInput(
        soil_resistivity_ohm_m=120.0,
        target_resistance_ohm=10.0,
        electrode_material="copper_bonded_steel",
        rod_length_per_unit_m=3.0,
        site_boundary_length_m=40.0,
        site_boundary_width_m=25.0,
    )
    res_cu = engine.size_earth_rod_system(inp_cu_bond)
    assert res_cu.nominal_diameter_mm == 16.0
    # IEC 62561-2:2025 Table 3 footnote e: minimum radial copper coating criterion.
    assert res_cu.coating_minimum_criterion_um == 70.0
    assert res_cu.coating_thickness_um == 70.0  # deprecated criterion-only API alias
    assert any("does not measure or certify" in s for s in res_cu.material_compliance_notes)
    # Table 8 (IEC 62305-3:2024) minimum solid-round rod diameter = 14 mm:
    assert res_cu.nominal_diameter_mm >= 14.0
    assert res_cu.inter_rod_spacing_rule_m == 6.0  # 2 * 3m = 6m rule
    # Dwight single rod: R_1 = (120 / (6*pi)) * (ln(12/0.008) - 1) = 40.1912 ohm;
    # even with zero mutual resistance, R_1 / 4 = 10.0478 > 10.0 ohm requires N >= 5 rods:
    assert res_cu.single_rod_resistance_ohm == pytest.approx(40.19, abs=0.01)
    assert res_cu.required_number_of_rods == 5
    # Sanity check only (multi-rod array mutual-coupling primary source pending per H4; checks target <= 10 ohm):
    assert res_cu.total_array_resistance_ohm <= 10.0
    assert res_cu.target_achieved is True
    assert len(res_cu.recommended_rod_coordinates) == res_cu.required_number_of_rods

    # 2. Galvanized steel (min 20mm per IEC 62561-2)
    inp_galv = EarthRodSizingInput(
        soil_resistivity_ohm_m=80.0,
        target_resistance_ohm=10.0,
        electrode_material="galvanized_steel",
        rod_length_per_unit_m=3.0,
        site_boundary_length_m=40.0,
        site_boundary_width_m=25.0,
    )
    res_galv = engine.size_earth_rod_system(inp_galv)
    assert res_galv.nominal_diameter_mm == 20.0
    # IEC 62561-2:2025 5.2.2.3.2.2: hot-dip galvanized solid-round minimum thickness.
    assert res_galv.coating_minimum_criterion_um == 50.0
    assert res_galv.coating_thickness_um == 50.0  # deprecated criterion-only API alias
    # Dwight single rod: R_1 = (80 / (6*pi)) * (ln(12/0.010) - 1) = 25.8471 ohm:
    assert res_galv.single_rod_resistance_ohm == pytest.approx(25.85, abs=0.01)
    # Sanity check only (multi-rod array mutual-coupling primary source pending per H4; checks target <= 10 ohm):
    assert res_galv.total_array_resistance_ohm <= 10.0
