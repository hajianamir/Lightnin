import math

import numpy as np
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

_VALID_INPUT_LPS_CLASSES = ("none", "I", "II", "III", "IV")


def _validate_risk_inputs(inputs: "RiskAssessmentInput") -> None:
    for name in (
        "structure_length_m",
        "structure_width_m",
        "structure_height_m",
        "ng_flashes_per_km2_year",
        "ng_to_nsg_factor",
        "environmental_cd",
    ):
        val = getattr(inputs, name)
        if isinstance(val, bool) or not math.isfinite(val) or val <= 0.0:
            raise ValueError(f"{name} must be finite and > 0, got {val!r}.")

    hrs = inputs.time_in_structure_hours_per_year
    if isinstance(hrs, bool) or not math.isfinite(hrs) or hrs < 0.0 or hrs > 8760.0:
        raise ValueError(
            f"time_in_structure_hours_per_year must be finite and in [0, 8760], got {hrs!r}."
        )
    exposed_hrs = inputs.time_people_exposed_on_structure_hours_per_year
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
    equipment_hrs = inputs.equipment_exposure_hours_per_year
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
    c_ld = inputs.internal_system_c_ld
    if c_ld is not None and (
        isinstance(c_ld, bool) or not math.isfinite(c_ld) or c_ld < 0.0 or c_ld > 1.0
    ):
        raise ValueError(f"internal_system_c_ld must be finite and in [0, 1], got {c_ld!r}.")

    if isinstance(inputs.number_of_occupants, bool) or inputs.number_of_occupants < 0:
        raise ValueError(f"number_of_occupants must be >= 0, got {inputs.number_of_occupants!r}.")

    if not isinstance(inputs.lps_class, str) or inputs.lps_class not in _VALID_INPUT_LPS_CLASSES:
        raise ValueError(
            f"lps_class must be one of {_VALID_INPUT_LPS_CLASSES}, got {inputs.lps_class!r}."
        )

    p_s(inputs.structure_type)
    p_lps(inputs.lps_class, inputs.protection_variant)
    r_p(inputs.provisions)
    p_at_touch_step(
        lps_class=inputs.lps_class,
        protection_variant=inputs.protection_variant,
        protection_measures=inputs.touch_step_protection_measures,
        surface_type=inputs.touch_step_surface_type,
        has_tws=inputs.has_tws_early_warning,
        tws_failure_to_warn_ratio=inputs.tws_failure_to_warn_ratio,
        tws_probability_of_detection=inputs.tws_probability_of_detection,
        tws_pod_lead_time_min=inputs.tws_pod_lead_time_min,
        tws_complies_with_iec_62793=inputs.tws_complies_with_iec_62793,
        tws_protective_actions_activated=inputs.tws_protective_actions_activated,
        tws_lead_time_sufficient=inputs.tws_lead_time_sufficient,
    )
    tws_data_supplied = any(
        value is not None
        for value in (
            inputs.tws_failure_to_warn_ratio,
            inputs.tws_probability_of_detection,
            inputs.tws_pod_lead_time_min,
        )
    )
    if tws_data_supplied and (
        not isinstance(inputs.tws_data_source, str) or not inputs.tws_data_source.strip()
    ):
        raise ValueError("tws_data_source is required when TWS performance data is supplied.")
    if not tws_data_supplied and inputs.tws_data_source is not None:
        raise ValueError(
            "tws_data_source cannot be provided without complete TWS performance data."
        )

    if inputs.fire_risk_level is None and inputs.fire_risk_rf is None:
        raise ValueError(
            "Either fire_risk_level or fire_risk_rf must be provided (IEC 62305-2:2024 Table B.6)."
        )
    if inputs.fire_risk_level is not None and inputs.fire_risk_rf is not None:
        rf_from_level = r_f(inputs.fire_risk_level)
        mapped_level = map_fire_risk_rf(inputs.fire_risk_rf)
        if rf_from_level != r_f(mapped_level):
            raise ValueError(
                f"Conflicting fire_risk_level={inputs.fire_risk_level!r} and fire_risk_rf={inputs.fire_risk_rf!r}."
            )
    elif inputs.fire_risk_level is not None:
        r_f(inputs.fire_risk_level)
    else:
        if inputs.fire_risk_rf is None:
            raise ValueError("fire_risk_rf is required when fire_risk_level is absent.")
        map_fire_risk_rf(inputs.fire_risk_rf)

    p_spd(
        inputs.lps_class,
        inputs.has_coordinated_spd,
        inputs.has_coordinated_spd,
        source="S1",
    )
    loss(inputs.loss_category)


class RiskAssessmentInput(BaseModel):
    """Input model for IEC 62305-2:2024 R1 risk assessment.

    Parameters
    ----------
    ng_to_nsg_factor : float
        Conversion factor ``k`` for ``N_SG = k * N_G``. Defaults to 2.0 when
        no lightning-location-system-specific factor is available (Annex A.1).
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
    has_automatic_fire_system : bool
        Unused legacy field retained for public API compatibility; fire provisions enter solely via ``provisions`` (``r_p`` in ``P_B``).
    number_of_occupants : int
        Unused in current R1 component formulas; retained for schema compatibility.
    time_in_structure_hours_per_year : float
        Annual presence hours ``t_z`` in ``[0, 8760]`` (IEC 62305-2:2024 Clause B.11, Eq. B.14, NOTE 1, p. 70: default ``8760.0``).
    """

    model_config = ConfigDict(allow_inf_nan=False)

    structure_length_m: float
    structure_width_m: float
    structure_height_m: float
    ng_flashes_per_km2_year: float  # Ground flash density N_G (> 0)
    ng_to_nsg_factor: float = (
        2.0  # Annex A.1 NOTE 1 default when strike-point density is derived from N_G
    )
    environmental_cd: (
        float  # Location factor C_D (> 0; e.g. 1.0 isolated, 0.5 suburban, 0.25 urban)
    )
    lps_class: str  # Required: one of {"none", "I", "II", "III", "IV"}
    structure_type: str = "wood_masonry"  # IEC 62305-2:2024 Table B.4 NOTE 1 (p. 57)
    protection_variant: str = "standard"  # IEC 62305-2:2024 Table B.3 (p. 56)
    provisions: str = "none"  # IEC 62305-2:2024 Table B.5 NOTE (p. 58)
    touch_step_protection_measures: list[str] = Field(default_factory=list)
    touch_step_surface_type: str = "agricultural_concrete"
    has_tws_early_warning: bool = False
    tws_complies_with_iec_62793: bool = False
    tws_protective_actions_activated: bool = False
    tws_lead_time_sufficient: bool = False
    tws_failure_to_warn_ratio: float | None = None
    tws_probability_of_detection: float | None = None
    tws_pod_lead_time_min: float | None = None
    tws_data_source: str | None = None
    loss_category: str
    fire_risk_rf: float | None = None
    fire_risk_level: str | None = None
    has_automatic_fire_system: bool = (
        True  # Unused legacy field; provisions enters via r_p in P_B only
    )
    has_coordinated_spd: bool  # Required: coordinated SPD system installed
    number_of_occupants: int = (
        100  # Unused in current R1 component formulas; retained for schema compatibility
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
        "environmental_cd",
        "fire_risk_rf",
        "number_of_occupants",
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
        "has_automatic_fire_system",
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
    def _validate_all(self) -> "RiskAssessmentInput":
        _validate_risk_inputs(self)
        return self


class RiskAssessmentResult(BaseModel):
    collection_area_ad_m2: float
    annual_strikes_nd: float
    p_at_touch_step: float
    calculation_notes: list[str] = Field(default_factory=list)
    risk_ra_touch_step: float | None  # R_AT; None when Table C.2 has no L_T for this category
    risk_r_ad_direct_strike_person: float | None  # R_AD; needs explicit roof/exposed-person time
    risk_rb_physical_damage: float  # R_B1: risk to people from physical damage
    risk_rc_internal_systems: float | None  # R_C1; requires equipment exposure P_e
    risk_r1_loss_of_life: float | None  # Complete R1 total; None while Table 3 terms are omitted
    tolerable_risk_rt: float = 1e-5  # Tolerable threshold for loss of human life
    risk_acceptable: bool | None
    not_calculable_components: list[str] = Field(default_factory=list)
    risk_assessment_complete: bool = False
    status: str
    mitigation_recommendations: list[str] = Field(default_factory=list)


class RiskManagementEngine:
    """
    IEC 62305-2:2024 Risk Assessment Engine (direct-strike R1 components).

    Implements:
    - Equivalent collection area calculation A_d
    - Annual frequency of direct dangerous events N_D
    - Loss of human life (R1) direct-strike component breakdown:
      R_1 = R_A + R_B + R_C
      where:
      - R_A = N_D * P_A * L_A
      - R_B = N_D * P_B * L_B  with P_B = P_S * P_LPS * r_p * r_f (Eq. B.4)
      - R_C1 = N_D * P_C * P_P * P_e * L_C1, with P_e requiring explicit
        equipment-exposure hours per IEC 62305-2:2024 Annex B.12 (Eq. B.15)
      and L_F1, L_O1 from Table C.2 (upper-bound rule, Clause C.2) scaled by t_occupancy.
    - Quantitative evaluation against tolerable risk threshold R_T = 1.0 x 10^-5
    """

    def evaluate_r1_risk(self, inputs: RiskAssessmentInput) -> RiskAssessmentResult:
        _validate_risk_inputs(inputs)

        length_m, width_m, height_m = (
            inputs.structure_length_m,
            inputs.structure_width_m,
            inputs.structure_height_m,
        )

        # IEC 62305-2 collection area A_D = L*W + 2*(3*H)*(L+W) + pi*(3*H)^2
        ad = (
            (length_m * width_m)
            + 6.0 * height_m * (length_m + width_m)
            + 9.0 * np.pi * (height_m**2)
        )

        # Annex A.1: estimate strike-point density N_SG = k * N_G when the
        # location-system value is not supplied directly; Eq. (A.5) uses N_SG.
        n_sg = inputs.ng_flashes_per_km2_year * inputs.ng_to_nsg_factor
        nd = n_sg * ad * inputs.environmental_cd * 1e-6

        # IEC 62305-2:2024 Annex B Eq. (B.2): complete touch/step probability product.
        p_at_value = p_at_touch_step(
            lps_class=inputs.lps_class,
            protection_variant=inputs.protection_variant,
            protection_measures=inputs.touch_step_protection_measures,
            surface_type=inputs.touch_step_surface_type,
            has_tws=inputs.has_tws_early_warning,
            tws_failure_to_warn_ratio=inputs.tws_failure_to_warn_ratio,
            tws_probability_of_detection=inputs.tws_probability_of_detection,
            tws_pod_lead_time_min=inputs.tws_pod_lead_time_min,
            tws_complies_with_iec_62793=inputs.tws_complies_with_iec_62793,
            tws_protective_actions_activated=inputs.tws_protective_actions_activated,
            tws_lead_time_sufficient=inputs.tws_lead_time_sufficient,
        )
        p_ad_value = p_ad_direct_exposure(
            lps_class=inputs.lps_class,
            protection_variant=inputs.protection_variant,
            protection_measures=inputs.touch_step_protection_measures,
            has_tws=inputs.has_tws_early_warning,
            tws_failure_to_warn_ratio=inputs.tws_failure_to_warn_ratio,
            tws_probability_of_detection=inputs.tws_probability_of_detection,
            tws_pod_lead_time_min=inputs.tws_pod_lead_time_min,
            tws_complies_with_iec_62793=inputs.tws_complies_with_iec_62793,
            tws_protective_actions_activated=inputs.tws_protective_actions_activated,
            tws_lead_time_sufficient=inputs.tws_lead_time_sufficient,
        )
        p_at_notes = p_at_touch_step_notes(
            lps_class=inputs.lps_class,
            protection_measures=inputs.touch_step_protection_measures,
            surface_type=inputs.touch_step_surface_type,
            surface_type_was_provided="touch_step_surface_type" in inputs.model_fields_set,
            has_tws=inputs.has_tws_early_warning,
            tws_failure_to_warn_ratio=inputs.tws_failure_to_warn_ratio,
            tws_probability_of_detection=inputs.tws_probability_of_detection,
            tws_pod_lead_time_min=inputs.tws_pod_lead_time_min,
            tws_data_source=inputs.tws_data_source,
            tws_complies_with_iec_62793=inputs.tws_complies_with_iec_62793,
            tws_protective_actions_activated=inputs.tws_protective_actions_activated,
            tws_lead_time_sufficient=inputs.tws_lead_time_sufficient,
        )

        # Shared IEC 62305-2:2024 factors from risk_factors.py
        if inputs.fire_risk_level is None and inputs.fire_risk_rf is None:
            raise ValueError(
                "Either fire_risk_level or fire_risk_rf is required for risk evaluation."
            )
        fire_level = (
            inputs.fire_risk_level
            if inputs.fire_risk_level is not None
            else map_fire_risk_rf(inputs.fire_risk_rf)
        )
        pb_val = p_b(
            lps_class=inputs.lps_class,
            fire_risk_level=fire_level,
            structure_type=inputs.structure_type,
            protection_variant=inputs.protection_variant,
            provisions=inputs.provisions,
        )
        pspd_s1 = p_spd(
            lps_class=inputs.lps_class,
            spd_present=inputs.has_coordinated_spd,
            spd_coordinated=inputs.has_coordinated_spd,
            source="S1",
        )

        loss_vals = loss(inputs.loss_category)
        t_occupancy = inputs.time_in_structure_hours_per_year / 8760.0
        # Table C.2 values are shared by loss category. An unavailable L_T value
        # leaves R_A not calculable; no value is inferred in that case.
        exposed_person_hours = inputs.time_people_exposed_on_structure_hours_per_year
        equipment_hours = inputs.equipment_exposure_hours_per_year
        p_e = None if equipment_hours is None else equipment_hours / 8760.0
        c_ld = inputs.internal_system_c_ld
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
        # This legacy endpoint calculates only the direct-to-structure terms;
        # omitted Table 3 terms are unknown, not zero. Do not publish their
        # partial sum as total R1 or compare it with R_T.
        not_calculable_components = []
        if r_ad is None:
            not_calculable_components.append(
                "R_AD (needs explicit exposed-person time and Table C.2 L_D)"
            )
        if r_c is None:
            not_calculable_components.append(
                "R_C1 (needs equipment_exposure_hours_per_year and internal_system_c_ld from Table B.9)"
            )
        not_calculable_components.extend(
            [
                "R_M (near-structure flash component not implemented in this endpoint)",
                "R_U (line-touch-voltage component not implemented in this endpoint)",
                "R_V (line-physical-damage component not implemented in this endpoint)",
                "R_W (line-internal-system component not implemented in this endpoint)",
                "R_Z (near-line component not implemented in this endpoint)",
            ]
        )
        if r_a is None:
            not_calculable_components.append(
                "R_AT (Table C.2 has no L_T value for this loss category)"
            )
        if r_ad is None:
            p_at_notes.append(
                "R_AD is NOT CALCULABLE without explicit exposed-person hours and a valid Table C.2 L_D."
            )
        if r_c is None:
            p_at_notes.append(
                "R_C1 is NOT CALCULABLE without explicit equipment exposure (P_e) and line shielding/bonding factor C_LD (Table B.9)."
            )

        total_r1 = None
        rt = 1e-5
        acceptable = None

        mitigations = []
        if acceptable is False:
            if r_b > 0.5 * rt:
                mitigations.append(
                    "Upgrade LPS to Class I mesh and air termination rods to reduce R_B"
                )
                mitigations.append(
                    "Install automated gas/water fire extinguishing systems to halve loss L_F"
                )
            if r_c > 0.3 * rt:
                mitigations.append(
                    "Install coordinated Type 1 + Type 2 SPDs at LPZ 0/1/2 boundaries to minimize R_C"
                )
            if r_a is not None and r_a > 0.3 * rt:
                mitigations.append(
                    "Apply 5cm asphalt or gravel surface layer around down conductors to reduce R_A"
                )

        # This legacy endpoint only calculates the direct-to-structure terms.
        # The whole R1 total and its comparison with R_T remain NOT CALCULABLE.
        status = "INDETERMINATE (incomplete Table 3 components)"

        return RiskAssessmentResult(
            collection_area_ad_m2=round(float(ad), 1),
            annual_strikes_nd=float(nd),
            p_at_touch_step=float(p_at_value),
            calculation_notes=p_at_notes
            + [
                "R1 status is indeterminate: this endpoint reports only the available "
                "direct-to-structure terms R_AT, R_AD, R_B1, and R_C1. R_M/R_U/R_V/R_W/R_Z "
                "are not included. Total R1 and comparison with R_T are NOT CALCULABLE; "
                "omitted terms are unknown, not zero. Use the zoned-risk-2024 endpoint for "
                "an assessment covering every Table 3 component. "
                "Mitigation suggestions are preliminary."
            ]
            + (
                [
                    "R_A is not calculable because Table C.2 has no L_T value for "
                    f"loss_category={inputs.loss_category!r}; the displayed sum excludes R_A."
                ]
                if r_a is None
                else []
            ),
            risk_ra_touch_step=r_a,
            risk_r_ad_direct_strike_person=r_ad,
            risk_rb_physical_damage=float(r_b),
            risk_rc_internal_systems=r_c,
            risk_r1_loss_of_life=total_r1,
            tolerable_risk_rt=rt,
            risk_acceptable=None,
            not_calculable_components=not_calculable_components,
            risk_assessment_complete=False,
            status=status,
            mitigation_recommendations=mitigations,
        )
