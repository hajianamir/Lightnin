import math

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_VALID_TRAFFIC_LOADING_AREAS = ("pedestrian", "car_park", "roadway_heavy")


class EarthPitSizingInput(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    # IEC 62305-3:2024 Clause 5.3.6 (p. 33): "At the connection of the earth termination,
    # a test joint should be fitted on each down conductor, except in the case of natural
    # down conductors combined with foundation earth electrodes."
    is_disconnect_testing_required: bool = True
    traffic_loading_area: (
        str  # pedestrian -> IEC 62561-5 class L, car_park -> M, roadway_heavy -> H
    )
    electrode_rod_diameter_mm: float
    auger_hole_diameter_mm: (
        float  # Borehole diameter if backfill used (> electrode_rod_diameter_mm)
    )
    treatment_depth_m: float  # Depth of backfill column
    enhancement_material: str  # carbon_gem (GEM), sodium_bentonite, chemical_salts, native_backfill
    native_soil_resistivity_ohm_m: float
    backfill_resistivity_ohm_m: float | None = (
        None  # product resistivity from a test report/datasheet (IEC 62561-7 Clause 5.4)
    )
    backfill_bulk_density_kg_m3: float | None = (
        None  # product datasheet value for mass/bag estimate
    )

    @field_validator("is_disconnect_testing_required", mode="before")
    @classmethod
    def _require_strict_bool(cls, v):
        if not isinstance(v, bool):
            raise ValueError(f"is_disconnect_testing_required must be a strict boolean, got {v!r}.")
        return v

    @field_validator(
        "electrode_rod_diameter_mm",
        "auger_hole_diameter_mm",
        "treatment_depth_m",
        "native_soil_resistivity_ohm_m",
        "backfill_resistivity_ohm_m",
        "backfill_bulk_density_kg_m3",
        mode="before",
    )
    @classmethod
    def _reject_bool_numeric(cls, v, info):
        if isinstance(v, bool):
            raise ValueError("Boolean is not valid for numeric earth-pit parameter.")
        if v is None and info.field_name in {
            "backfill_resistivity_ohm_m",
            "backfill_bulk_density_kg_m3",
        }:
            return None
        if v is None:
            raise ValueError("Required numeric earth-pit parameter cannot be None.")
        return v

    @model_validator(mode="after")
    def _validate_earth_pit_input(self) -> "EarthPitSizingInput":
        if not isinstance(self.is_disconnect_testing_required, bool):
            raise ValueError(
                f"is_disconnect_testing_required must be a strict boolean, got {self.is_disconnect_testing_required!r}."
            )
        if (
            not isinstance(self.traffic_loading_area, str)
            or self.traffic_loading_area not in _VALID_TRAFFIC_LOADING_AREAS
        ):
            raise ValueError(
                f"Unknown traffic_loading_area {self.traffic_loading_area!r}; "
                f"expected one of {_VALID_TRAFFIC_LOADING_AREAS}."
            )
        for name in (
            "electrode_rod_diameter_mm",
            "auger_hole_diameter_mm",
            "treatment_depth_m",
            "native_soil_resistivity_ohm_m",
        ):
            val = getattr(self, name)
            if isinstance(val, bool) or not math.isfinite(val) or val <= 0.0:
                raise ValueError(f"{name} must be finite and > 0, got {val!r}.")
        for name in ("backfill_resistivity_ohm_m", "backfill_bulk_density_kg_m3"):
            val = getattr(self, name)
            if val is not None and (not math.isfinite(val) or val <= 0.0):
                raise ValueError(f"{name} must be finite and > 0 when provided, got {val!r}.")
        if self.auger_hole_diameter_mm <= self.electrode_rod_diameter_mm:
            raise ValueError(
                f"auger_hole_diameter_mm ({self.auger_hole_diameter_mm}) must be > "
                f"electrode_rod_diameter_mm ({self.electrode_rod_diameter_mm})."
            )
        if (
            not isinstance(self.enhancement_material, str)
            or self.enhancement_material not in EarthPitEngine.BACKFILL_PROPERTIES
        ):
            raise ValueError(
                f"Unknown enhancement_material {self.enhancement_material!r}; "
                f"expected one of {tuple(EarthPitEngine.BACKFILL_PROPERTIES.keys())}."
            )
        return self


class EarthPitSizingResult(BaseModel):
    is_pit_required: bool
    pit_type: str
    pit_inner_diameter_mm: float
    pit_depth_mm: float
    iec_62561_5_load_class: str
    iec_62561_5_type_test_load_kn: float
    verification_load_kn: (
        float  # Deprecated compatibility alias; a type-test load, not product verification.
    )
    en124_load_class: str  # Deprecated compatibility field; always disclaims EN 124 assessment
    backfill_material: str
    backfill_volume_m3: float
    backfill_mass_kg: float | None
    number_of_25kg_bags: int | None
    unconditioned_resistance_single_rod_ohm: float
    conditioned_resistance_single_rod_ohm: float | None
    resistance_reduction_percentage: float | None
    status: str
    engineering_specifications: list[str] = Field(default_factory=list)


class EarthPitEngine:
    """
    Advanced Earth Inspection Pit Sizing & Soil Enhancement Backfill Conditioning Engine.

    Standards:
    - IEC 62305-3:2024 Clause 5.3.6 & Annex D.5.3.6 / D.7 (test joints & inspection access)
    - IEC 62561-5:2023 Clauses 4.1 and 6.4.2 (H/M/L housing classes and type-test loads)
    - IEC 62561-7:2018 (enhancement-compound qualification/test method; product data remain necessary)
    - EN 124 classes are not calculated or inferred by this engine
    """

    # IEC 62561-7:2018 defines compound qualification and a resistivity test
    # (Clause 5.4); it does not supply one universal design resistivity or bulk
    # density for each marketing material class. Those are product/test inputs.
    BACKFILL_PROPERTIES: dict[str, dict] = {
        "carbon_gem": {"description": "product-specific earthing-enhancement compound"},
        "sodium_bentonite": {"description": "product-specific earthing-enhancement compound"},
        "chemical_salts": {"description": "product-specific earthing-enhancement compound"},
        "native_backfill": {"description": "native soil/backfill"},
    }

    def evaluate_earth_pit_and_backfill(self, inp: EarthPitSizingInput) -> EarthPitSizingResult:
        inp._validate_earth_pit_input()

        # Pit is mandatory if disconnect test joints or periodic electrical continuity is required
        pit_required = inp.is_disconnect_testing_required

        # Map use case to an IEC 62561-5 class candidate; dimensions are indicative only.
        if inp.traffic_loading_area == "roadway_heavy":
            iec_load_class = "Class H"
            verification_load_kn = 30.0
            pit_type = "Heavy-duty inspection housing (product selection required)"
            pit_dia = 320.0  # indicative mm; not specified by IEC 62561-5
            pit_depth = 300.0  # indicative mm; not specified by IEC 62561-5
        elif inp.traffic_loading_area == "car_park":
            iec_load_class = "Class M"
            verification_load_kn = 15.0
            pit_type = "Medium-duty inspection housing (product selection required)"
            pit_dia = 300.0  # indicative mm; not specified by IEC 62561-5
            pit_depth = 280.0  # indicative mm; not specified by IEC 62561-5
        elif inp.traffic_loading_area == "pedestrian":
            iec_load_class = "Class L"
            verification_load_kn = 4.0
            pit_type = "Light-duty inspection housing (product selection required)"
            pit_dia = 250.0  # indicative mm; not specified by IEC 62561-5
            pit_depth = 260.0  # indicative mm; not specified by IEC 62561-5
        else:
            raise ValueError(
                f"Unknown traffic_loading_area {inp.traffic_loading_area!r}; "
                f"expected one of {_VALID_TRAFFIC_LOADING_AREAS}."
            )

        # Backfill borehole volume calculation:
        # V = pi * (r_hole^2 - r_rod^2) * L_depth
        r_hole_m = (float(inp.auger_hole_diameter_mm) / 2.0) * 1e-3
        r_rod_m = (float(inp.electrode_rod_diameter_mm) / 2.0) * 1e-3
        l_depth_m = float(inp.treatment_depth_m)

        v_backfill = np.pi * (r_hole_m**2 - r_rod_m**2) * l_depth_m
        mat = self.BACKFILL_PROPERTIES[inp.enhancement_material]

        mass_kg = (
            None
            if inp.backfill_bulk_density_kg_m3 is None
            else float(v_backfill * inp.backfill_bulk_density_kg_m3)
        )
        bags_25kg = None if mass_kg is None else int(np.ceil(mass_kg / 25.0))

        # Analytical unconditioned vs conditioned single vertical rod resistance:
        # Unconditioned Dwight: R1 = (rho / 2pi*L) * [ln(4L/r_rod) - 1]
        rho_native = float(inp.native_soil_resistivity_ohm_m)
        r_uncond = (rho_native / (2.0 * np.pi * l_depth_m)) * (
            np.log(4.0 * l_depth_m / r_rod_m) - 1.0
        )

        # Conditioned two-cylinder approximation is emitted only with measured /
        # declared product resistivity. Native backfill uses the measured native
        # soil value already supplied as an input. No material-name default is used.
        rho_c = (
            rho_native
            if inp.enhancement_material == "native_backfill"
            else inp.backfill_resistivity_ohm_m
        )
        rho_source_desc = (
            "the caller-supplied native soil resistivity"
            if inp.enhancement_material == "native_backfill"
            else "the declared/tested product resistivity"
        )
        r_cond = None
        reduction_pct = None
        if rho_c is not None:
            term_compound = (rho_c / (2.0 * np.pi * l_depth_m)) * np.log(r_hole_m / r_rod_m)
            term_soil = (rho_native / (2.0 * np.pi * l_depth_m)) * (
                np.log(4.0 * l_depth_m / r_hole_m) - 1.0
            )
            r_cond = float(term_compound + term_soil)
            reduction_pct = float(max(0.0, (1.0 - r_cond / max(1e-3, r_uncond)) * 100.0))

        specs = [
            f"Earth inspection housing: IEC 62561-5 {iec_load_class} candidate "
            f"({verification_load_kn:.0f} kN type-test load; see Clause 6.4.2). "
            "This is a use-based class suggestion, not verification/certification of a selected product; "
            "confirm the manufacturer's declared load rating and test evidence.",
            f"Indicative housing dimensions: {pit_dia:.0f} mm inner diameter, "
            f"{pit_depth:.0f} mm depth. IEC 62561-5 does not prescribe these dimensions; "
            "confirm fit and access with the selected product.",
            "EN 124 classes are not inferred or claimed by this calculation.",
            f"Backfill borehole: {inp.auger_hole_diameter_mm:.0f} mm diameter augered to depth {l_depth_m:.1f} m.",
            f"Backfill: {inp.enhancement_material} ({mat['description']}).",
            (
                f"Backfill volume: {v_backfill:.3f} m3; estimated mass {mass_kg:.1f} kg "
                f"({bags_25kg} x 25 kg bags) using caller-supplied bulk density."
                if mass_kg is not None
                else f"Backfill volume: {v_backfill:.3f} m3; mass/bag estimate NOT CALCULABLE "
                "without product bulk density."
            ),
            (
                f"Conditioned resistance estimate: {r_uncond:.2f} ohm -> {r_cond:.2f} ohm "
                f"({reduction_pct:.1f}% computed), using {rho_source_desc}. "
                "Product conformity and in-situ performance remain unverified."
                if r_cond is not None
                else "Conditioned resistance and reduction are NOT CALCULABLE until a product resistivity "
                "value from the product datasheet/test report is supplied (IEC 62561-7:2018 Clause 5.4 test method)."
            ),
        ]

        return EarthPitSizingResult(
            is_pit_required=pit_required,
            pit_type=pit_type,
            pit_inner_diameter_mm=pit_dia,
            pit_depth_mm=pit_depth,
            iec_62561_5_load_class=iec_load_class,
            iec_62561_5_type_test_load_kn=verification_load_kn,
            verification_load_kn=verification_load_kn,
            en124_load_class="Not assessed (EN 124 is not applied)",
            backfill_material=inp.enhancement_material,
            backfill_volume_m3=round(float(v_backfill), 3),
            backfill_mass_kg=None if mass_kg is None else round(mass_kg, 1),
            number_of_25kg_bags=bags_25kg,
            unconditioned_resistance_single_rod_ohm=round(float(r_uncond), 2),
            conditioned_resistance_single_rod_ohm=None if r_cond is None else round(r_cond, 2),
            resistance_reduction_percentage=None
            if reduction_pct is None
            else round(reduction_pct, 1),
            # Housing classes are source-based; dimensions and product/backfill performance remain indicative/caller supplied.
            status="SIZED_INDICATIVE_NOT_VERIFIED",
            engineering_specifications=specs,
        )
