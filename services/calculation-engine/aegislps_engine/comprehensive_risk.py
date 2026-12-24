import math

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from aegislps_engine.risk_factors import (
    calculate_r1_table3_components,
    loss,
    map_fire_risk_rf,
    p_ad_direct_exposure,
    p_at_touch_step,
    p_at_touch_step_notes,
    p_b,
    p_c,
    p_lps,
    p_s,
    p_spd,
    r_f,
    r_p,
)
from aegislps_engine.risk_frequencies import (
    annual_events_near_line,
    annual_events_near_structure,
    annual_events_to_structure,
    line_installation_factor,
    near_line_collection_area_m2,
    near_structure_collection_area_m2,
    structure_collection_area_m2,
)

_VALID_SERVICE_TYPES = ("aerial_power", "buried_power", "telecom")
_VALID_LINE_ROUTINGS = ("aerial", "buried", "buried_meshed_earth")
_VALID_INPUT_LPS_CLASSES = ("none", "I", "II", "III", "IV")


class IncomingServiceLine(BaseModel):
    """Incoming power, telecommunication, or data line for Annex A risk terms.

    ``line_length_m`` defaults to ``1000.0`` m (1 km) per IEC 62305-2:2024
    Clause A.4 when section length information is unavailable. Collection area
    follows Eq. (A.10), then the factors in Tables A.2–A.4. Omitted route for
    telecom defaults to aerial (the maximum tabulated installation factor), and
    omitted C_T/C_E default to 1.0; those assumptions are returned in calculation
    notes rather than hidden in a line-width multiplier.
    """

    model_config = ConfigDict(allow_inf_nan=False)

    id: str = "power-line-1"
    service_type: str = "aerial_power"  # aerial_power, buried_power, telecom
    line_length_m: float = 1000.0
    equipment_uw_kv: float | None = (
        None  # lowest connected equipment impulse withstand for this section
    )
    routing_type: str | None = None  # aerial, buried, buried_meshed_earth
    soil_resistivity_ohm_m: float | None = None  # for buried A_L correction, Clause A.4 NOTE 3
    line_type_factor_ct: float = (
        1.0  # Table A.3: LV/telecom/data/autotransformer=1; separated HV/LV=0.2
    )
    environmental_factor_ce: float = 1.0  # Table A.4: rural=1, suburban=.5, urban=.1, high-rise=.01
    transformer_present: bool = (
        True  # retained for schema compatibility; does not establish separated windings
    )
    shielded: bool = False

    @field_validator(
        "line_length_m",
        "equipment_uw_kv",
        "soil_resistivity_ohm_m",
        "line_type_factor_ct",
        "environmental_factor_ce",
        mode="before",
    )
    @classmethod
    def _reject_bool_numeric(cls, value):
        if isinstance(value, bool):
            raise ValueError("Boolean is not valid for numeric line parameter.")
        return value

    @field_validator("transformer_present", "shielded", mode="before")
    @classmethod
    def _require_strict_bool(cls, value):
        if not isinstance(value, bool):
            raise ValueError(f"Expected boolean value, got {value!r}.")
        return value

    @field_validator("routing_type", mode="before")
    @classmethod
    def _validate_routing_type(cls, value):
        if value is not None and (not isinstance(value, str) or value not in _VALID_LINE_ROUTINGS):
            raise ValueError(
                f"Unknown routing_type {value!r}; expected one of {_VALID_LINE_ROUTINGS} or None."
            )
        return value

    @model_validator(mode="after")
    def _validate_line(self) -> "IncomingServiceLine":
        if not isinstance(self.service_type, str) or self.service_type not in _VALID_SERVICE_TYPES:
            raise ValueError(
                f"Unknown service_type {self.service_type!r}; expected one of {_VALID_SERVICE_TYPES}."
            )
        if not math.isfinite(self.line_length_m) or self.line_length_m <= 0.0:
            raise ValueError(f"line_length_m must be finite and > 0, got {self.line_length_m!r}.")
        if self.equipment_uw_kv is not None and (
            not math.isfinite(self.equipment_uw_kv) or self.equipment_uw_kv <= 0.0
        ):
            raise ValueError("equipment_uw_kv must be finite and > 0 when provided.")
        if self.soil_resistivity_ohm_m is not None and (
            not math.isfinite(self.soil_resistivity_ohm_m) or self.soil_resistivity_ohm_m <= 0.0
        ):
            raise ValueError("soil_resistivity_ohm_m must be finite and > 0 when provided.")
        if self.line_type_factor_ct not in (0.2, 1.0):
            raise ValueError("line_type_factor_ct must match IEC Table A.3 value 0.2 or 1.0.")
        if self.environmental_factor_ce not in (0.01, 0.1, 0.5, 1.0):
            raise ValueError(
                "environmental_factor_ce must match IEC Table A.4 value 0.01, 0.1, 0.5, or 1.0."
            )
        if self.soil_resistivity_ohm_m is not None and self.effective_routing_type != "buried":
            raise ValueError("soil_resistivity_ohm_m applies only to ordinary buried line routes.")
        if self.service_type == "aerial_power" and self.routing_type not in (
            None,
            "aerial",
        ):
            raise ValueError("service_type='aerial_power' cannot use a buried routing_type.")
        if self.service_type == "buried_power" and self.routing_type == "aerial":
            raise ValueError("service_type='buried_power' cannot use aerial routing_type.")
        return self

    @property
    def effective_routing_type(self) -> str:
        if self.routing_type is not None:
            return self.routing_type
        return "buried" if self.service_type == "buried_power" else "aerial"

    def collection_area_m2(self) -> float:
        """Return effective A_L after IEC 62305-2:2024 A.4 factors.

        Eq. (A.10) is ``40 * L_L``. Table A.2 supplies C_I; Table A.3 supplies
        C_T; and Table A.4 supplies C_E. For buried routing with rho > 400 Ωm,
        Clause A.4 NOTE 3 substitutes ``0.6 * sqrt(rho) * L_L`` for ``40*C_I*L_L``.
        """
        routing = self.effective_routing_type
        if routing == "buried_meshed_earth":
            base_area = 40.0 * 0.01 * self.line_length_m
        elif routing == "buried":
            rho = self.soil_resistivity_ohm_m
            if rho is not None and rho > 400.0:
                base_area = 0.6 * math.sqrt(rho) * self.line_length_m
            else:
                base_area = 40.0 * 0.3 * self.line_length_m
        else:
            base_area = 40.0 * self.line_length_m
        return float(base_area * self.line_type_factor_ct * self.environmental_factor_ce)

    def calculation_notes(self) -> list[str]:
        """Disclose material line-factor defaults/assumptions for the risk report."""
        notes: list[str] = []
        if self.routing_type is None and self.service_type == "telecom":
            notes.append(
                f"Line {self.id}: routing_type omitted; assumed aerial C_I=1.0, "
                "the maximum Table A.2 factor. Verify actual route."
            )
        if self.effective_routing_type == "buried" and self.soil_resistivity_ohm_m is None:
            notes.append(
                f"Line {self.id}: buried-line soil resistivity omitted; used the Table A.2 "
                "C_I=0.3 basis (rho=400 ohm.m); apply Clause A.4 NOTE 3 for higher rho."
            )
        if "line_type_factor_ct" not in self.model_fields_set:
            notes.append(
                f"Line {self.id}: C_T omitted; assumed 1.0. Table A.3 permits 0.2 only "
                "for an HV/LV transformer with separated windings."
            )
        if "environmental_factor_ce" not in self.model_fields_set:
            notes.append(
                f"Line {self.id}: C_E omitted; assumed rural factor 1.0 (Table A.4), "
                "the maximum listed value."
            )
        return notes


def _validate_comprehensive_inputs(inp: "ComprehensiveRiskInput") -> None:
    for name in (
        "structure_length_m",
        "structure_width_m",
        "structure_height_m",
        "ng_flashes_per_km2_year",
        "ng_to_nsg_factor",
        "environmental_cd",
    ):
        val = getattr(inp, name)
        if isinstance(val, bool) or not math.isfinite(val) or val <= 0.0:
            raise ValueError(f"{name} must be finite and > 0, got {val!r}.")

    if inp.structure_equipment_uw_kv is not None and (
        not math.isfinite(inp.structure_equipment_uw_kv) or inp.structure_equipment_uw_kv <= 0.0
    ):
        raise ValueError("structure_equipment_uw_kv must be finite and > 0 when provided.")
    if inp.near_structure_environment_factor_ce is not None and (
        not math.isfinite(inp.near_structure_environment_factor_ce)
        or inp.near_structure_environment_factor_ce <= 0.0
    ):
        raise ValueError(
            "near_structure_environment_factor_ce must be finite and > 0 when provided."
        )

    hrs = inp.time_in_structure_hours_per_year
    if isinstance(hrs, bool) or not math.isfinite(hrs) or hrs < 0.0 or hrs > 8760.0:
        raise ValueError(
            f"time_in_structure_hours_per_year must be finite and in [0, 8760], got {hrs!r}."
        )
    exposed_hrs = inp.time_people_exposed_on_structure_hours_per_year
    if exposed_hrs is not None and (
        isinstance(exposed_hrs, bool)
        or not math.isfinite(exposed_hrs)
        or exposed_hrs < 0.0
        or exposed_hrs > 8760.0
    ):
        raise ValueError(
            "time_people_exposed_on_structure_hours_per_year must be finite "
            f"and in [0, 8760], got {exposed_hrs!r}."
        )
    equipment_hrs = inp.equipment_exposure_hours_per_year
    if equipment_hrs is not None and (
        isinstance(equipment_hrs, bool)
        or not math.isfinite(equipment_hrs)
        or equipment_hrs < 0.0
        or equipment_hrs > 8760.0
    ):
        raise ValueError(
            "equipment_exposure_hours_per_year must be finite and in [0, 8760], "
            f"got {equipment_hrs!r}."
        )
    c_ld = inp.internal_system_c_ld
    if c_ld is not None and (
        isinstance(c_ld, bool) or not math.isfinite(c_ld) or c_ld < 0.0 or c_ld > 1.0
    ):
        raise ValueError(f"internal_system_c_ld must be finite and in [0, 1], got {c_ld!r}.")

    if isinstance(inp.occupants_count, bool) or inp.occupants_count < 0:
        raise ValueError(f"occupants_count must be >= 0, got {inp.occupants_count!r}.")

    for line in inp.incoming_lines:
        if not isinstance(line.service_type, str) or line.service_type not in _VALID_SERVICE_TYPES:
            raise ValueError(
                f"Unknown service_type {line.service_type!r}; expected one of {_VALID_SERVICE_TYPES}."
            )
        if (
            isinstance(line.line_length_m, bool)
            or not math.isfinite(line.line_length_m)
            or line.line_length_m <= 0.0
        ):
            raise ValueError(f"line_length_m must be finite and > 0, got {line.line_length_m!r}.")
        if line.equipment_uw_kv is not None and (
            isinstance(line.equipment_uw_kv, bool)
            or not math.isfinite(line.equipment_uw_kv)
            or line.equipment_uw_kv <= 0.0
        ):
            raise ValueError("equipment_uw_kv must be finite and > 0 when provided.")

    if not isinstance(inp.lps_class, str) or inp.lps_class not in _VALID_INPUT_LPS_CLASSES:
        raise ValueError(
            f"lps_class must be one of {_VALID_INPUT_LPS_CLASSES}, got {inp.lps_class!r}."
        )

    p_s(inp.structure_type)
    p_lps(inp.lps_class, inp.protection_variant)
    r_p(inp.provisions)
    p_at_touch_step(
        lps_class=inp.lps_class,
        protection_variant=inp.protection_variant,
        protection_measures=inp.touch_step_protection_measures,
        surface_type=inp.touch_step_surface_type,
        has_tws=inp.has_tws_early_warning,
        tws_failure_to_warn_ratio=inp.tws_failure_to_warn_ratio,
        tws_probability_of_detection=inp.tws_probability_of_detection,
        tws_pod_lead_time_min=inp.tws_pod_lead_time_min,
        tws_complies_with_iec_62793=inp.tws_complies_with_iec_62793,
        tws_protective_actions_activated=inp.tws_protective_actions_activated,
        tws_lead_time_sufficient=inp.tws_lead_time_sufficient,
    )
    tws_data_supplied = any(
        value is not None
        for value in (
            inp.tws_failure_to_warn_ratio,
            inp.tws_probability_of_detection,
            inp.tws_pod_lead_time_min,
        )
    )
    if tws_data_supplied and (
        not isinstance(inp.tws_data_source, str) or not inp.tws_data_source.strip()
    ):
        raise ValueError("tws_data_source is required when TWS performance data is supplied.")
    if not tws_data_supplied and inp.tws_data_source is not None:
        raise ValueError(
            "tws_data_source cannot be provided without complete TWS performance data."
        )

    if inp.fire_risk_level is None and inp.fire_risk_rf is None:
        raise ValueError(
            "Either fire_risk_level or fire_risk_rf must be provided (IEC 62305-2:2024 Table B.6)."
        )
    if inp.fire_risk_level is not None and inp.fire_risk_rf is not None:
        rf_from_level = r_f(inp.fire_risk_level)
        mapped_level = map_fire_risk_rf(inp.fire_risk_rf)
        if rf_from_level != r_f(mapped_level):
            raise ValueError(
                f"Conflicting fire_risk_level={inp.fire_risk_level!r} and fire_risk_rf={inp.fire_risk_rf!r}."
            )
    elif inp.fire_risk_level is not None:
        r_f(inp.fire_risk_level)
    else:
        if inp.fire_risk_rf is None:
            raise ValueError("fire_risk_rf is required when fire_risk_level is absent.")
        map_fire_risk_rf(inp.fire_risk_rf)

    for src in ("S1", "S2", "S3", "S4"):
        p_spd(inp.lps_class, inp.has_coordinated_spd, inp.has_coordinated_spd, source=src)
    loss(inp.loss_category)


class ComprehensiveRiskInput(BaseModel):
    """Input model for the provisional IEC 62305-2:2024 risk calculation path.

    Parameters
    ----------
    structure_type : {"wood_masonry", "continuous_rc_or_metal_framework"}
        Structure construction category for ``P_S`` (Table B.4 NOTE 1, p. 57, default ``"wood_masonry"``).
    protection_variant : {"standard", "framework_natural_downconductor", "metal_roof_full_protection"}
        LPS variant for ``P_LPS`` (Table B.3, p. 56, default ``"standard"``; special variants require ``lps_class="I"``).
    provisions : {"none", "passive_or_manual", "automatic"}
        Fire-mitigation provisions for ``r_p`` in ``P_B`` (Table B.5 NOTE, p. 58, default ``"none"``).
    loss_category : {"very_high", "high", "normal", "low"}
        Required Table C.2 structure/risk-zone loss category (upper-bound default rule, Clause C.2).
    fire_risk_rf : float, optional
        Legacy numeric fire-risk factor mapped strictly to Table B.6 (``1, 1e-1, 1e-2, 1e-3, 0``).
        Either ``fire_risk_level`` or ``fire_risk_rf`` must be explicitly provided.
    fire_risk_level : str, optional
        Explicit Table B.6 fire/explosion level (required for ``explosion_zone_1_21`` and ``explosion_zone_2_22``).
    occupants_count : int
        Unused in current R1 component formulas; retained for schema compatibility.
    time_in_structure_hours_per_year : float
        Annual occupancy hours ``t_z`` in ``[0, 8760]`` for ``t_occ = hours / 8760`` (Clause B.11, Eq. B.14, NOTE 1, p. 70, default ``8760.0``).
    """

    model_config = ConfigDict(allow_inf_nan=False)

    structure_length_m: float
    structure_width_m: float
    structure_height_m: float
    ng_flashes_per_km2_year: float  # Ground flash density N_G (> 0)
    ng_to_nsg_factor: float = (
        2.0  # IEC 62305-2:2024 Annex A.1 NOTE 1 fallback when k is unavailable
    )
    structure_equipment_uw_kv: float | None = None  # lowest applicable U_w for Annex A.3
    near_structure_environment_factor_ce: float | None = None  # optional Annex A.3 NOTE 3 factor
    environmental_cd: (
        float  # Location factor C_D (> 0; e.g. 1.0 isolated, 0.5 suburban, 0.25 urban)
    )
    lps_class: str  # Required: one of {"none", "I", "II", "III", "IV"}
    structure_type: str = "wood_masonry"  # IEC 62305-2:2024 Table B.4 NOTE 1 (p. 57)
    protection_variant: str = "standard"  # IEC 62305-2:2024 Table B.3 (p. 56)
    provisions: str = "none"  # IEC 62305-2:2024 Table B.5 NOTE (p. 58)
    loss_category: str
    has_coordinated_spd: bool
    has_tws_early_warning: bool
    touch_step_protection_measures: list[str] = Field(default_factory=list)
    touch_step_surface_type: str = "agricultural_concrete"
    tws_complies_with_iec_62793: bool = False
    tws_protective_actions_activated: bool = False
    tws_lead_time_sufficient: bool = False
    tws_failure_to_warn_ratio: float | None = None
    tws_probability_of_detection: float | None = None
    tws_pod_lead_time_min: float | None = None
    tws_data_source: str | None = None
    incoming_lines: list[IncomingServiceLine] = Field(default_factory=list)
    fire_risk_rf: float | None = None
    fire_risk_level: str | None = None
    occupants_count: int = (
        120  # Unused in current R1 component formulas; retained for schema compatibility
    )
    time_in_structure_hours_per_year: float = 8760.0  # IEC 62305-2:2024 Clause B.11 Eq. (B.14) NOTE 1 (p. 70): t_z / 8760 = 1 when unknown
    time_people_exposed_on_structure_hours_per_year: float | None = (
        None  # Required for R_AD; Clause B.11, Eq. (B.14)
    )
    equipment_exposure_hours_per_year: float | None = (
        None  # Required for P_e in R_C1; Clause B.12, Eq. (B.15)
    )
    internal_system_c_ld: float | None = (
        None  # Requires line shielding/bonding topology per Table B.9
    )

    @field_validator(
        "structure_length_m",
        "structure_width_m",
        "structure_height_m",
        "ng_flashes_per_km2_year",
        "ng_to_nsg_factor",
        "structure_equipment_uw_kv",
        "near_structure_environment_factor_ce",
        "environmental_cd",
        "fire_risk_rf",
        "occupants_count",
        "time_in_structure_hours_per_year",
        "time_people_exposed_on_structure_hours_per_year",
        "equipment_exposure_hours_per_year",
        "internal_system_c_ld",
        "tws_failure_to_warn_ratio",
        "tws_probability_of_detection",
        "tws_pod_lead_time_min",
        mode="before",
    )
    @classmethod
    def _reject_bool_for_numeric(cls, v):
        if isinstance(v, bool):
            raise ValueError("Boolean is not valid for numeric risk input.")
        return v

    @field_validator("touch_step_protection_measures", mode="before")
    @classmethod
    def _validate_touch_step_measures(cls, value):
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise ValueError("touch_step_protection_measures must be a list of strings.")
        return value

    @field_validator(
        "has_coordinated_spd",
        "has_tws_early_warning",
        "tws_complies_with_iec_62793",
        "tws_protective_actions_activated",
        "tws_lead_time_sufficient",
        mode="before",
    )
    @classmethod
    def _require_strict_bool(cls, v):
        if not isinstance(v, bool):
            raise ValueError(f"Expected boolean value, got {v!r}.")
        return v

    @model_validator(mode="after")
    def _validate_all(self) -> "ComprehensiveRiskInput":
        _validate_comprehensive_inputs(self)
        return self


class Risk8Components(BaseModel):
    """IEC 62305-2:2024 Table 3 component display.

    ``None`` means NOT CALCULABLE in this build: Table 3 requires component-specific
    event rates, Annex B probabilities, exposure factors, and loss terms that are not
    established by the current inputs. No number is reported for those components
    (D-002: the pre-fix build reported fabricated values from fixed 0.1/0.5/0.2 multipliers).
    """

    r_a_touch_step: float | None
    r_ad_direct_strike_person: float | None
    r_b_physical_damage: float
    r_c_internal_surges: float | None  # R_C1; requires explicit P_e/equipment exposure
    r_m_magnetic_pulse: float | None = None
    r_u_touch_voltage_service: float | None = None
    r_v_physical_damage_service: float | None = None
    r_w_internal_surges_service: float | None = None
    r_z_incoming_telecom: float | None = None
    total_risk_r1: float | None
    """Complete Table 3 R1 total; None until every applicable component is calculable."""
    not_calculable_components: list[str] = Field(default_factory=list)
    tolerable_risk_rt: float = 1e-5
    is_r1_acceptable: bool | None


class LineNearEventFrequency(BaseModel):
    """Clause A.5 near-line event frequency for one declared line section."""

    section_index: int
    line_id: str
    collection_area_ai_m2: float
    annual_events_ni: float


class ComprehensiveRiskResult(BaseModel):
    collection_area_ad_structure_m2: float
    collection_area_al_services_m2: float
    p_at_touch_step: float
    annual_strikes_nd_direct: float
    annual_strikes_nl_services: float
    nsg_strike_points_per_km2_year: float
    annual_strikes_nm_near_structure: float | None = None
    annual_strikes_ni_near_services: list[LineNearEventFrequency] = Field(default_factory=list)
    risk_components: Risk8Components
    status: str
    risk_assessment_complete: bool = False
    risk_components_provisional: bool = True
    risk_component_factors_validated: bool = False
    risk_acceptance_status: str = "INDETERMINATE"
    risk_component_scope_note: str = (
        "Numerical component values are provisional and are not validated for compliance decisions."
    )
    # Retained for response compatibility; this incomplete engine must not label controls as required.
    mitigations_required: list[str] = Field(default_factory=list)
    preliminary_mitigation_considerations: list[str] = Field(default_factory=list)
    calculation_notes: list[str] = Field(default_factory=list)


class ComprehensiveRisk2024Engine:
    """
    Provisional IEC 62305-2:2024 calculation path; not a complete risk assessment.

    Retains the legacy eight displayed terms:
    - Direct strikes to structure: R_A, R_B, R_C
    - Strikes near structure: R_M
    - Direct strikes to incoming service lines: R_U, R_V, R_W
    - Strikes near incoming service lines: R_Z
    - Shared Annex B / Annex C factors via ``risk_factors.py`` (Tables B.3–B.7, C.2).
    """

    def evaluate_risk(self, inp: ComprehensiveRiskInput) -> ComprehensiveRiskResult:
        _validate_comprehensive_inputs(inp)

        length_m = inp.structure_length_m
        width_m = inp.structure_width_m
        height_m = inp.structure_height_m

        # Structure Collection Area Ad
        ad = structure_collection_area_m2(length_m, width_m, height_m)
        # IEC 62305-2:2024 Annex A.1: convert ground-flash density N_G to
        # ground strike-point density N_SG = k * N_G. If the LLS provider
        # cannot supply k, Annex A.1 NOTE 1 permits assuming k = 2.
        nsg = inp.ng_flashes_per_km2_year * inp.ng_to_nsg_factor
        nd = annual_events_to_structure(nsg, ad, inp.environmental_cd)

        # Incoming-line collection area A_L and factors C_I, C_T, C_E per
        # IEC 62305-2:2024 Clause A.4, Eq. (A.9)/(A.10), Tables A.2–A.4.
        # C_D is the structure location factor used in N_D; it is not a substitute
        # for the distinct service-line environmental factor C_E.
        al_total = sum(line.collection_area_m2() for line in inp.incoming_lines)
        nl = nsg * al_total * 1e-6
        line_calculation_notes = [
            note for line in inp.incoming_lines for note in line.calculation_notes()
        ]
        nm = None
        if inp.structure_equipment_uw_kv is not None:
            am = near_structure_collection_area_m2(length_m, width_m, inp.structure_equipment_uw_kv)
            nm = annual_events_near_structure(nsg, am, inp.ng_to_nsg_factor)
            if inp.near_structure_environment_factor_ce is not None:
                nm *= inp.near_structure_environment_factor_ce
            else:
                line_calculation_notes.append(
                    "N_M has no additional environmental C_E factor applied; IEC 62305-2:2024 "
                    "Annex A.3 NOTE 3 identifies this as a possible site-dependent adjustment."
                )
        else:
            line_calculation_notes.append(
                "N_M is not calculated: structure_equipment_uw_kv is required to determine "
                "A_M from IEC 62305-2:2024 Annex A.3."
            )

        ni_rates: list[LineNearEventFrequency] = []
        for section_index, line in enumerate(inp.incoming_lines):
            if line.equipment_uw_kv is None:
                line_calculation_notes.append(
                    f"N_I is not calculated for line {line.id}: equipment_uw_kv is required "
                    "to determine A_I under IEC 62305-2:2024 Annex A.5."
                )
                continue
            ai = near_line_collection_area_m2(line.line_length_m, line.equipment_uw_kv)
            ni = annual_events_near_line(
                nsg,
                ai,
                inp.ng_to_nsg_factor,
                line_installation_factor(line.effective_routing_type),
                line.line_type_factor_ct,
                line.environmental_factor_ce,
            )
            ni_rates.append(
                LineNearEventFrequency(
                    section_index=section_index,
                    line_id=line.id,
                    collection_area_ai_m2=ai,
                    annual_events_ni=ni,
                )
            )

        # These rates remain per line section. Clause 8.2's distinct-line,
        # same-routing, and overlapping-area rules require topology/apparatus data
        # not represented by this input model; do not silently sum them as risk.

        # R_A uses the complete Annex B Eq. (B.2) probability; R_U is a separate
        p_at_value = p_at_touch_step(
            lps_class=inp.lps_class,
            protection_variant=inp.protection_variant,
            protection_measures=inp.touch_step_protection_measures,
            surface_type=inp.touch_step_surface_type,
            has_tws=inp.has_tws_early_warning,
            tws_failure_to_warn_ratio=inp.tws_failure_to_warn_ratio,
            tws_probability_of_detection=inp.tws_probability_of_detection,
            tws_pod_lead_time_min=inp.tws_pod_lead_time_min,
            tws_complies_with_iec_62793=inp.tws_complies_with_iec_62793,
            tws_protective_actions_activated=inp.tws_protective_actions_activated,
            tws_lead_time_sufficient=inp.tws_lead_time_sufficient,
        )
        p_ad_value = p_ad_direct_exposure(
            lps_class=inp.lps_class,
            protection_variant=inp.protection_variant,
            protection_measures=inp.touch_step_protection_measures,
            has_tws=inp.has_tws_early_warning,
            tws_failure_to_warn_ratio=inp.tws_failure_to_warn_ratio,
            tws_probability_of_detection=inp.tws_probability_of_detection,
            tws_pod_lead_time_min=inp.tws_pod_lead_time_min,
            tws_complies_with_iec_62793=inp.tws_complies_with_iec_62793,
            tws_protective_actions_activated=inp.tws_protective_actions_activated,
            tws_lead_time_sufficient=inp.tws_lead_time_sufficient,
        )
        p_at_notes = p_at_touch_step_notes(
            lps_class=inp.lps_class,
            protection_measures=inp.touch_step_protection_measures,
            surface_type=inp.touch_step_surface_type,
            surface_type_was_provided="touch_step_surface_type" in inp.model_fields_set,
            has_tws=inp.has_tws_early_warning,
            tws_failure_to_warn_ratio=inp.tws_failure_to_warn_ratio,
            tws_probability_of_detection=inp.tws_probability_of_detection,
            tws_pod_lead_time_min=inp.tws_pod_lead_time_min,
            tws_data_source=inp.tws_data_source,
            tws_complies_with_iec_62793=inp.tws_complies_with_iec_62793,
            tws_protective_actions_activated=inp.tws_protective_actions_activated,
            tws_lead_time_sufficient=inp.tws_lead_time_sufficient,
        )
        # Shared IEC 62305-2:2024 factors from risk_factors.py
        # (p_lps for services is folded into p_at_touch_step via Eq. (B.2); a
        # standalone P_LPS service term is only needed once R_U becomes
        # calculable — see D-002.)
        if inp.fire_risk_level is None and inp.fire_risk_rf is None:
            raise ValueError(
                "Either fire_risk_level or fire_risk_rf is required for risk evaluation."
            )
        fire_level = inp.fire_risk_level
        if fire_level is None:
            fire_risk_rf = inp.fire_risk_rf
            if fire_risk_rf is None:
                raise ValueError("fire_risk_rf is required when fire_risk_level is absent.")
            fire_level = map_fire_risk_rf(fire_risk_rf)
        pb_val = p_b(
            lps_class=inp.lps_class,
            fire_risk_level=fire_level,
            structure_type=inp.structure_type,
            protection_variant=inp.protection_variant,
            provisions=inp.provisions,
        )
        pspd_s1 = p_spd(
            lps_class=inp.lps_class,
            spd_present=inp.has_coordinated_spd,
            spd_coordinated=inp.has_coordinated_spd,
            source="S1",
        )
        # P_SPD for S2/S3/S4 is intentionally not computed here: the components
        # that would consume it (R_M/R_W/R_Z) are NOT CALCULABLE until their
        # full Annex B probability products are implemented (D-002).

        t_occupancy = inp.time_in_structure_hours_per_year / 8760.0
        loss_vals = loss(inp.loss_category)

        # Shared Table 3 L1 equations. Zone occupancy is P_P; equipment
        # exposure is P_e. Missing data remain component-level None values.
        exposed_person_hours = inp.time_people_exposed_on_structure_hours_per_year
        equipment_hours = inp.equipment_exposure_hours_per_year
        p_e = None if equipment_hours is None else equipment_hours / 8760.0
        c_ld = inp.internal_system_c_ld
        p_c_value = None if c_ld is None else p_c(pspd_s1, c_ld)
        table3 = calculate_r1_table3_components(
            n_d=nd,
            p_at=p_at_value,
            p_ad=p_ad_value,
            p_b=pb_val,
            p_c=p_c_value,
            p_p=t_occupancy,
            p_p_direct=None if exposed_person_hours is None else exposed_person_hours / 8760.0,
            p_e=p_e,
            l_at=loss_vals.l_t,
            l_ad=loss_vals.l_d,
            l_b1=loss_vals.l_f1,
            l_c1=loss_vals.l_o1,
        )
        r_a = table3["r_at"]
        r_ad = table3["r_ad"]
        r_b = table3["r_b1"]
        r_c = table3["r_c1"]

        # D-002: the source specifies the Table 3 component equations, but the
        # current structure/line inputs do not establish their required event
        # rates, probabilities, exposure factors, and zone-specific losses.
        # Keep these components NOT CALCULABLE rather than inventing defaults.
        r_m = None
        r_u = None
        r_v = None
        r_w = None
        r_z = None
        not_calculable = []
        if r_ad is None:
            not_calculable.append("R_AD (needs explicit exposed-person time and Table C.2 L_D)")
        if r_c is None:
            not_calculable.append(
                "R_C1 (needs equipment_exposure_hours_per_year and internal_system_c_ld from Table B.9)"
            )
        not_calculable.extend(
            [
                "R_M (needs N_M, P_M, P_e and zone loss L_M1/L_M2 per Table 3)",
                "R_U (needs N_L+N_DJ, P_U, P_UT and L_U per Table 3)",
                "R_V (needs N_L+N_DJ, P_V, P_e and zone loss L_V1/L_V2 per Table 3)",
                "R_W (needs N_L+N_DJ, P_W, P_e, P_I and zone loss L_W1/L_W2 per Table 3)",
                "R_Z (needs N_I, P_Z, P_e, P_I and zone loss L_Z1/L_Z2 per Table 3)",
            ]
        )
        if r_a is None:
            not_calculable.append("R_AT (Table C.2 has no L_T value for this loss category)")

        # The current model does not calculate all Table 3 terms. A partial sum
        # must not be serialized as total R1 or compared with R_T: missing terms
        # are unknown, not zero. Keep this gate explicit for future component work.
        all_components = (r_a, r_ad, r_b, r_c, r_m, r_u, r_v, r_w, r_z)
        complete_r1 = all(value is not None for value in all_components)
        total_r1 = (
            float(sum(value for value in all_components if value is not None))
            if complete_r1
            else None
        )
        rt = 1e-5
        acceptable = total_r1 <= rt if total_r1 is not None else None

        # Preliminary heuristics over individually calculable components only (thresholds
        # 0.4/0.2 x R_T are engineering heuristics, not standard clauses).
        mitigations = []
        if acceptable is False:
            if r_b > 0.4 * rt:
                mitigations.append(
                    "Upgrade structural LPS to Class I and install automated extinguishing systems."
                )
            if r_c > 0.4 * rt:
                mitigations.append(
                    "Install coordinated Type 1 + Type 2 SPDs at line entrance and distribution boards."
                )
            if r_a is not None and r_a > 0.2 * rt:
                mitigations.append(
                    "Apply 5cm asphalt or gravel surface layer around down conductors."
                )

        comp = Risk8Components(
            r_a_touch_step=r_a,
            r_ad_direct_strike_person=r_ad,
            r_b_physical_damage=r_b,
            r_c_internal_surges=r_c,
            r_m_magnetic_pulse=r_m,
            r_u_touch_voltage_service=r_u,
            r_v_physical_damage_service=r_v,
            r_w_internal_surges_service=r_w,
            r_z_incoming_telecom=r_z,
            total_risk_r1=total_r1,
            not_calculable_components=not_calculable,
            tolerable_risk_rt=rt,
            is_r1_acceptable=None,
        )

        assessment_limitations = [
            "R1 status is indeterminate: R_AD may also be NOT CALCULABLE without "
            "explicit exposed-person hours; R_C1 requires explicit equipment exposure "
            "hours for P_e; R_M/R_U/R_V/R_W/R_Z are NOT CALCULABLE "
            "because required Annex A/B event rates, probabilities, exposure factors, "
            "topology and zone losses are not established by the current inputs. "
            "The pre-fix build reported fabricated values from fixed 0.1/0.5/0.2 "
            "multipliers (defect D-002).",
            "total_risk_r1 and comparison with R_T are NOT CALCULABLE until every "
            "applicable Table 3 component is calculable; missing components are not zero. "
            "Use the zoned-risk-2024 endpoint, which takes the line, internal-system and zone "
            "inputs these components need.",
            "Mitigation considerations are preliminary and are not a standards-verified assessment.",
        ]
        if r_a is None:
            assessment_limitations.append(
                "R_AT is not calculable because Table C.2 has no L_T value for "
                f"loss_category={inp.loss_category!r}."
            )
        if r_ad is None:
            assessment_limitations.append(
                "R_AD is not calculable without explicit time_people_exposed_on_structure_hours_per_year."
            )
        if r_c is None:
            assessment_limitations.append(
                "R_C1 is not calculable without equipment exposure (P_e) and line shielding/bonding factor C_LD (Table B.9)."
            )

        return ComprehensiveRiskResult(
            collection_area_ad_structure_m2=round(float(ad), 1),
            collection_area_al_services_m2=round(float(al_total), 1),
            p_at_touch_step=float(p_at_value),
            annual_strikes_nd_direct=float(nd),
            annual_strikes_nl_services=float(nl),
            nsg_strike_points_per_km2_year=float(nsg),
            annual_strikes_nm_near_structure=nm,
            annual_strikes_ni_near_services=ni_rates,
            risk_components=comp,
            status="INDETERMINATE (unverified Annex A/B factors)",
            risk_assessment_complete=False,
            risk_components_provisional=True,
            risk_component_factors_validated=False,
            risk_acceptance_status="INDETERMINATE",
            mitigations_required=[],
            preliminary_mitigation_considerations=mitigations,
            calculation_notes=p_at_notes + line_calculation_notes + assessment_limitations,
        )
