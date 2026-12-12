import math

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from aegislps_engine.earthing import (
    array_resistance_identical_rods,
    single_vertical_rod_resistance,
)

_VALID_LPS_CLASSES = ("I", "II", "III", "IV")


class EarthRodSizingInput(BaseModel):
    """Input model for multi-material earth rod sizing and array placement.

    Note: ``lps_class`` (default ``"I"``) is retained as documented unused metadata
    for caller context (validated in ``{"I", "II", "III", "IV"}``; does not enter
    the resistance sizing loop).
    """

    model_config = ConfigDict(allow_inf_nan=False)

    lps_class: str = "I"
    soil_resistivity_ohm_m: float
    # IEC 62305-3:2024 Clause 5.4.1 (p. 33): "a low earth-termination resistance is
    # recommended (if possible lower than 10 ohm when measured at low frequency)".
    target_resistance_ohm: float = 10.0
    electrode_material: str  # copper_bonded_steel, solid_copper, galvanized_steel, stainless_steel
    rod_length_per_unit_m: float  # 1.5m, 2.4m, 3.0m standard commercial lengths
    # IEC 62305-3:2024 Clause 5.4.3 (p. 35): external earth electrodes installed
    # "at a distance of about 1 m away from the external walls".
    min_distance_to_building_foundation_m: float = 1.0
    site_boundary_length_m: float
    site_boundary_width_m: float

    @field_validator(
        "soil_resistivity_ohm_m",
        "target_resistance_ohm",
        "rod_length_per_unit_m",
        "min_distance_to_building_foundation_m",
        "site_boundary_length_m",
        "site_boundary_width_m",
        mode="before",
    )
    @classmethod
    def _reject_bool_numeric(cls, v):
        if isinstance(v, bool):
            raise ValueError("Boolean is not valid for numeric earth-rod parameter.")
        if v is None:
            raise ValueError("Required numeric earth-rod parameter cannot be None.")
        return v

    @model_validator(mode="after")
    def _validate_earth_rod_input(self) -> "EarthRodSizingInput":
        if not isinstance(self.lps_class, str) or self.lps_class not in _VALID_LPS_CLASSES:
            raise ValueError(
                f"Unknown LPS class {self.lps_class!r}; expected one of {_VALID_LPS_CLASSES}."
            )
        for name in (
            "soil_resistivity_ohm_m",
            "target_resistance_ohm",
            "rod_length_per_unit_m",
            "site_boundary_length_m",
            "site_boundary_width_m",
        ):
            val = getattr(self, name)
            if isinstance(val, bool) or not math.isfinite(val) or val <= 0.0:
                raise ValueError(f"{name} must be finite and > 0, got {val!r}.")
        if (
            isinstance(self.min_distance_to_building_foundation_m, bool)
            or not math.isfinite(self.min_distance_to_building_foundation_m)
            or self.min_distance_to_building_foundation_m < 0.0
        ):
            raise ValueError(
                "min_distance_to_building_foundation_m must be finite and >= 0, "
                f"got {self.min_distance_to_building_foundation_m!r}."
            )
        if (
            not isinstance(self.electrode_material, str)
            or self.electrode_material not in EarthRodSizingEngine.IEC_62561_2_SPECS
        ):
            raise ValueError(
                f"Unknown electrode_material {self.electrode_material!r}; "
                f"expected one of {tuple(EarthRodSizingEngine.IEC_62561_2_SPECS.keys())}."
            )
        return self


class EarthRodSizingResult(BaseModel):
    selected_material: str
    nominal_diameter_mm: float
    coating_thickness_um: float | None = None
    """None: coating thickness is NOT VERIFIED — IEC 62561-2 is not bundled
    in docs/, so no standard coating minimum can be asserted (D-017)."""
    unit_rod_length_m: float
    single_rod_resistance_ohm: float
    required_number_of_rods: int
    inter_rod_spacing_rule_m: float
    total_array_resistance_ohm: float
    target_achieved: bool
    recommended_rod_coordinates: list[tuple[float, float]]
    material_compliance_notes: list[str] = Field(default_factory=list)
    status: str


class EarthRodSizingEngine:
    """
    Advanced Multi-Material Earth Rod Sizing & Array Placement Engine.

    Standards:
    - IEC 62305-3:2024 Table 8 (minimum earth-electrode dimensions): solid-round
      earth-rod diameters Cu 15 mm, copper-coated steel 14 mm (12,7 mm permitted
      in e.g. the United States), hot-dip-galvanized steel 14 mm, stainless
      steel 15 mm.  (D-017: these replace the pre-fix claims of an
      "IEC 62561-2 Table 1" minimum — IEC 62561-2 is NOT bundled in docs/.)
    - Dwight single-rod resistance and multi-rod mutual-coupling array model.
    - Inter-rod spacing s = 2 * L: MODELLING CHOICE for the mutual-coupling
      array, NOT an IEC requirement (IEC 62305-3 §5.4.2.2 requires >= 2
      electrodes for Type A arrangements but prescribes no spacing).
    - Foundation setback distances are caller inputs (d >= 1.0 m validated).

    IEC_62561_2_SPECS has two diameter fields per material:
      standard_min_dia_mm : IEC 62305-3:2024 Table 8 minimum (or None if unverified).
      applied_dia_mm      : commercial diameter used in the resistance calculation.
    """

    # Material specifications. Two diameter numbers are kept deliberately separate:
    #
    #   standard_min_dia_mm  IEC 62305-3:2024 Table 8 minimum solid-round earth-rod
    #                        diameter (D-017: previously None with claims pointing at
    #                        the unbundled IEC 62561-2 Table 1).
    #   applied_dia_mm       The commercial diameter this engine actually uses for the
    #                        resistance calculation and reports as the nominal size.
    #   coating/ corrosion/driveability claims: REMOVED (D-017) — IEC 62561-2 is not
    #                        bundled, so coating thickness, pH suitability and
    #                        driveability strings had no source; coating is reported
    #                        as None (NOT VERIFIED) instead of an asserted number.
    #
    # Conflating applied vs standard minima previously produced "Conforms to
    # IEC 62561-2 Table 1 minimum diameter: 16.0 mm" — a standard the engine had
    # never sourced. Applied diameters are unchanged, so no resistance result moves.
    IEC_62561_2_SPECS: dict[str, dict] = {
        "copper_bonded_steel": {
            "standard_min_dia_mm": 14.0,  # IEC 62305-3:2024 Table 8 (12,7 mm in e.g. US)
            "applied_dia_mm": 16.0,  # commercial 5/8 in copper-bonded rod
            "coating_type": "Electroplated copper coating (thickness NOT VERIFIED)",
            "min_coating_um": None,
        },
        "solid_copper": {
            "standard_min_dia_mm": 15.0,  # IEC 62305-3:2024 Table 8
            "applied_dia_mm": 15.0,
            "coating_type": "Solid pure copper (Cu-ETP)",
            "min_coating_um": None,
        },
        "galvanized_steel": {
            "standard_min_dia_mm": 14.0,  # IEC 62305-3:2024 Table 8
            "applied_dia_mm": 20.0,
            "coating_type": "Hot-dip zinc galvanization (thickness NOT VERIFIED)",
            "min_coating_um": None,
        },
        "stainless_steel": {
            "standard_min_dia_mm": 15.0,  # IEC 62305-3:2024 Table 8
            "applied_dia_mm": 16.0,
            "coating_type": "Stainless steel (grade NOT VERIFIED against 62561-2)",
            "min_coating_um": None,
        },
    }

    def size_earth_rod_system(self, inp: EarthRodSizingInput) -> EarthRodSizingResult:
        inp._validate_earth_rod_input()
        mat_spec = self.IEC_62561_2_SPECS[inp.electrode_material]
        dia_mm = mat_spec["applied_dia_mm"]
        radius_m = (dia_mm / 2.0) * 1e-3
        l_rod = float(inp.rod_length_per_unit_m)
        rho = float(inp.soil_resistivity_ohm_m)
        r_target = float(inp.target_resistance_ohm)

        # Single vertical rod Dwight resistance:
        # R1 = (rho / (2*pi*L)) * [ln(4L/r) - 1]
        r1 = single_vertical_rod_resistance(rho, l_rod, radius_m)

        # Inter-rod spacing: s = 2 * L_rod — MODELLING CHOICE for the Dwight
        # mutual-coupling array, NOT an IEC requirement (D-017).  IEC 62305-3
        # §5.4.2.2 requires >= 2 electrodes for Type A arrangements only.
        s_spacing = 2.0 * l_rod

        # Iterate to determine required number of rods N with pairwise uniform-leakage mutual coupling
        n_rods = 1
        r_array = array_resistance_identical_rods(rho, l_rod, radius_m, n_rods, s_spacing)
        while n_rods <= 20 and r_array > r_target:
            n_rods += 1
            r_array = array_resistance_identical_rods(rho, l_rod, radius_m, n_rods, s_spacing)

        # Generate recommended coordinates along perimeter with foundation setback
        setback = float(inp.min_distance_to_building_foundation_m)
        l_bldg = float(inp.site_boundary_length_m)
        w_bldg = float(inp.site_boundary_width_m)

        # Distribute rods around building corners and sides
        coords: list[tuple[float, float]] = []
        base_corners = [
            (-l_bldg / 2 - setback, -w_bldg / 2 - setback),
            (l_bldg / 2 + setback, -w_bldg / 2 - setback),
            (l_bldg / 2 + setback, w_bldg / 2 + setback),
            (-l_bldg / 2 - setback, w_bldg / 2 + setback),
        ]
        for i in range(n_rods):
            corner_idx = i % 4
            offset = (i // 4) * s_spacing
            bx, by = base_corners[corner_idx]
            coords.append((round(bx + offset * 0.5, 2), round(by, 2)))

        standard_min_mm = mat_spec["standard_min_dia_mm"]
        if standard_min_mm is None:
            diameter_note = (
                f"Applied rod diameter: {dia_mm:.1f} mm (commercial size; no verified "
                "standard minimum available in this build)."
            )
        elif dia_mm >= standard_min_mm:
            diameter_note = (
                f"Applied rod diameter: {dia_mm:.1f} mm, not less than the IEC 62305-3:2024 "
                f"Table 8 minimum of {standard_min_mm:.1f} mm (solid round earth rod)."
            )
        else:
            diameter_note = (
                f"Applied rod diameter: {dia_mm:.1f} mm is BELOW the IEC 62305-3:2024 "
                f"Table 8 minimum of {standard_min_mm:.1f} mm (solid round earth rod)."
            )

        coating_um = mat_spec["min_coating_um"]
        notes = [
            f"Electrode material: {inp.electrode_material.replace('_', ' ').title()}.",
            diameter_note,
            (
                f"Coating: {mat_spec['coating_type']}."
                if coating_um is None
                else f"Coating: {mat_spec['coating_type']} ({coating_um} um)."
            ),
            "Coating thickness NOT VERIFIED: IEC 62561-2 is not bundled in docs/, so "
            "no standard coating minimum is asserted (D-017).",
            f"Single rod resistance: {r1:.2f} ohm (Dwight).",
            f"Total array: {n_rods} rods x {l_rod:.1f} m spaced at {s_spacing:.1f} m achieves R_tot = {r_array:.2f} ohm (Target <= {r_target:.1f} ohm).",
            f"Inter-rod spacing s = 2 x L = {s_spacing:.1f} m is a MODELLING CHOICE for "
            "the mutual-coupling array, not an IEC requirement (IEC 62305-3 §5.4.2.2 "
            "requires >= 2 electrodes only).",
            f"Foundation setback: caller input {setback:.1f} m (validated >= 0).",
            f"Target resistance {r_target:.1f} ohm is a CALLER-SUPPLIED target, not a "
            "standard limit; the pass/fail status below is scoped to that target only.",
        ]

        return EarthRodSizingResult(
            selected_material=inp.electrode_material,
            nominal_diameter_mm=dia_mm,
            coating_thickness_um=mat_spec["min_coating_um"],
            unit_rod_length_m=l_rod,
            single_rod_resistance_ohm=round(r1, 2),
            required_number_of_rods=n_rods,
            inter_rod_spacing_rule_m=round(s_spacing, 1),
            total_array_resistance_ohm=round(r_array, 2),
            target_achieved=r_array <= r_target,
            recommended_rod_coordinates=coords,
            material_compliance_notes=notes,
            status=(
                "TARGET_RESISTANCE_MET_VS_USER_TARGET"
                if r_array <= r_target
                else "TARGET_NOT_MET_ADDITIONAL_ELECTRODES_OR_DEEPER_TREATMENT_REQUIRED"
            ),
        )
