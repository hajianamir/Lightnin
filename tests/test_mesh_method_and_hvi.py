import pytest
from aegislps_engine.bom_engine import BOMAndLifecycleEngine
from aegislps_engine.hvi_conductor import (
    HVIConductorAssistant,
    HVIConductorSelectionInput,
)
from aegislps_geometry.mesh_method import (
    MeshMethodEngine,
    MeshMethodInput,
    RoofProtrusion,
)


def test_mesh_method_dimensions_class_one():
    engine = MeshMethodEngine()

    # Compliant 5x5m mesh on flat roof with perimeter conductor
    inp_ok = MeshMethodInput(
        lps_class="I",
        roof_length_m=30.0,
        roof_width_m=20.0,
        mesh_grid_dx_m=5.0,
        mesh_grid_dy_m=5.0,
        has_perimeter_conductor=True,
        protrusions=[],
    )
    res_ok = engine.validate_mesh_design(inp_ok)
    assert res_ok.mesh_size_compliant is True
    assert res_ok.perimeter_conductor_compliant is True
    assert res_ok.is_fully_compliant is True
    # D-013: scoped status vocabulary + disclosed unevaluated §5.2.2.4 conditions
    assert res_ok.status == "PASS"
    assert any("§5.2.2.4 c)" in c for c in res_ok.unevaluated_criteria)

    # Table 2 NOTE (+25 % on ONE dimension, cell perimeter not increased):
    # Class I: one side up to 6.25 m, perimeter 2*(6.25+3.75) = 20 m = 4*5 m.
    inp_25 = MeshMethodInput(
        lps_class="I",
        roof_length_m=30.0,
        roof_width_m=20.0,
        mesh_grid_dx_m=6.25,
        mesh_grid_dy_m=3.75,
        has_perimeter_conductor=True,
        protrusions=[],
    )
    res_25 = engine.validate_mesh_design(inp_25)
    assert res_25.mesh_size_compliant is True
    assert any("+25 %" in w for w in res_25.warnings)

    # Perimeter INCREASES with the +25 % side -> still fails (NOTE violated).
    inp_25_bad = MeshMethodInput(
        lps_class="I",
        roof_length_m=30.0,
        roof_width_m=20.0,
        mesh_grid_dx_m=6.25,
        mesh_grid_dy_m=5.0,
        has_perimeter_conductor=True,
        protrusions=[],
    )
    res_25_bad = engine.validate_mesh_design(inp_25_bad)
    assert res_25_bad.mesh_size_compliant is False

    # Non-compliant 10x10m mesh for Class I (max 5x5m)
    inp_bad = MeshMethodInput(
        lps_class="I",
        roof_length_m=30.0,
        roof_width_m=20.0,
        mesh_grid_dx_m=10.0,
        mesh_grid_dy_m=10.0,
        has_perimeter_conductor=True,
        protrusions=[RoofProtrusion(id="chimney", x=10, y=10, z=15, height_above_roof_m=1.2)],
    )
    res_bad = engine.validate_mesh_design(inp_bad)
    assert res_bad.mesh_size_compliant is False
    assert res_bad.unprotected_protrusions_count == 1
    assert res_bad.is_fully_compliant is False
    assert res_bad.status == "FAIL"


def test_hvi_conductor_selection_and_clearance():
    hvi_assistant = HVIConductorAssistant()

    # Adequate model: HVI_standard_90 (s_equiv=0.9m) for required s=0.75m
    inp_good = HVIConductorSelectionInput(
        lps_class="I",
        required_equivalent_separation_s_air_m=0.75,
        down_conductor_route_length_m=20.0,
        hvi_conductor_model="HVI_standard_90",
        ambient_installation_type="outdoor_façade",
        rated_equivalent_separation_s_air_m=0.90,
        maximum_permitted_route_length_m=35.0,
        required_lightning_impulse_current_ka=200.0,
        rated_lightning_impulse_current_ka=200.0,
        manufacturer_datasheet_source="test fixture user-entered product data",
        requires_capacitive_sealing_ground=True,
    )
    res_good = hvi_assistant.evaluate_hvi_selection(inp_good)
    assert res_good.is_adequate_insulation is True
    assert res_good.length_limit_exceeded is False
    assert res_good.status == "SCREENING_PASS_USER_SUPPLIED_DATA"
    assert res_good.requires_capacitive_sealing_ground is True

    # Inadequate model: HVI_light_75 (s_equiv=0.75m) for required s=0.90m
    inp_inadequate = HVIConductorSelectionInput(
        lps_class="I",
        required_equivalent_separation_s_air_m=0.90,
        down_conductor_route_length_m=20.0,
        hvi_conductor_model="HVI_light_75",
        ambient_installation_type="outdoor_façade",
        rated_equivalent_separation_s_air_m=0.75,
        maximum_permitted_route_length_m=25.0,
        required_lightning_impulse_current_ka=200.0,
        rated_lightning_impulse_current_ka=150.0,
        manufacturer_datasheet_source="test fixture user-entered product data",
        requires_capacitive_sealing_ground=True,
    )
    res_inad = hvi_assistant.evaluate_hvi_selection(inp_inadequate)
    assert res_inad.is_adequate_insulation is False
    assert res_inad.status == "SCREENING_FAIL_USER_SUPPLIED_DATA"


def test_bom_takeoff_and_lifecycle_schedule():
    bom_engine = BOMAndLifecycleEngine()
    bom = bom_engine.generate_project_bom(
        project_name="Data Center LPS",
        lps_class="I",
        building_length_m=40.0,
        building_width_m=25.0,
        building_height_m=12.0,
        rod_count=4,
        down_conductor_count=4,
    )
    # M3 verified: the BOM catalogue for this fixture is fully derivable from the engine contract -
    # 2 air-termination entries (rod + tip), 2 down-conductor entries, 1 fasteners entry,
    # 2 earthing entries (strip + rod set) = 7 line items. SPD entries were removed
    # 2026-12-23 (D-012 follow-up): counts/ratings are not derivable from BOM inputs.
    _categories = [item.category for item in bom.items]
    assert bom.total_components_count == 7
    assert _categories.count("air_termination") == 2
    assert _categories.count("down_conductor") == 2
    assert _categories.count("fasteners") == 1
    assert _categories.count("earthing") == 2
    assert _categories.count("spd") == 0
    # Type B earthing strip length must follow IEC 62305-3:2024 Clause 5.4.3 (ring ~1 m from wall):
    #   perimeter = 2*(L + W + 4) = 2*(40+25+4) = 138 m, * 1.05 waste = 144.9 m
    _strip = [i.quantity for i in bom.items if i.item_code == "EARTH-STRIP-CU"][0]
    assert _strip == pytest.approx(2.0 * (40.0 + 25.0 + 4.0) * 1.05, rel=1e-9)
    assert any(i.category == "air_termination" for i in bom.items)
    assert any(i.category == "down_conductor" for i in bom.items)
    assert any(i.category == "earthing" for i in bom.items)
    assert not any(i.category == "spd" for i in bom.items)
    # Class I inspection frequency is visual 1 yr, electrical 2 yr
    # D-012: §D.7.2.2 defaults are 1 yr visual / 3 yr complete (all classes)
    assert bom.inspection_schedule[0].frequency_years == 1
    assert bom.inspection_schedule[1].frequency_years == 3
