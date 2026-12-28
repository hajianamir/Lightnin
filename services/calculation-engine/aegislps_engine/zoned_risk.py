"""IEC 62305-2:2024 zone-based risk R and frequency of damage F.

Evaluates every Table 3 component (loss types L1 and L2) and every Table 4 partial
frequency for each risk zone, from explicit structure, line, internal-system and zone
inputs. Event rates follow Annex A, probabilities Annex B, losses Annex C. The three
Annex F case studies are the published oracles (``tests/test_zoned_risk_annex_f.py``).

Inputs that would otherwise make a component vanish silently (adjacent structure,
exposure to direct strikes, whether internal failures endanger life, damage to the
surroundings) have no default and must be stated.

Deliberate conservative simplifications:

- P_TWS is credited per zone only when IEC 62793 compliance, activated
  protective actions, sufficient lead time and complete FTWR/POD/lead-time
  data are all declared, and an LPS (or bonded natural LPS) is present
  (Annex B.1, B.2 NOTE 2); otherwise P_TWS = 1.
- P_e is not reduced by explosive-atmosphere presence (B.12 NOTE 2 is optional).
- R_M and R_Z are added in full although they can overlap (6.3.1 NOTE 2).

Annex E damage to the surroundings is evaluated when
``surroundings_can_be_endangered`` is true AND a ``SurroundingsInput``
declaration is supplied (Tables E.1-E.4, governing-zone probability envelope,
disclosed in the result). When endangerment is declared without that input,
no surroundings verdict is issued and the assessment stays INCOMPLETE.

Not covered: graphical collection areas for complex shapes (A.2.1.3) and
unbonded metallic pipes (6.2.3 NOTE 2).
"""

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from aegislps_engine.risk_factors import (
    k_s1_or_k_s2_from_mesh_width,
    k_s3_from_internal_wiring,
    loss,
    p_am_from_measures,
    p_b,
    p_c,
    p_eb_from_table,
    p_equipment_exposure,
    p_ld_from_table,
    p_lps,
    p_m,
    p_ms,
    p_person_exposure,
    p_spd_for_lpl,
    p_tws,
    p_u,
    p_v,
    p_w,
    p_z,
    r_f,
    r_p,
    r_t_from_surface,
    table_b9_line_factors,
)
from aegislps_engine.risk_frequencies import (
    annual_events_near_line,
    annual_events_near_structure,
    annual_events_to_line,
    annual_events_to_structure,
    frequency_of_damage_is_tolerable,
    line_installation_factor,
    near_line_collection_area_m2,
    near_structure_collection_area_m2,
    structure_collection_area_m2,
)

Location = Literal[
    "surrounded_by_higher_objects",
    "surrounded_by_same_height_or_smaller",
    "isolated",
    "isolated_hilltop",
]
Installation = Literal["lv_telecom_or_data", "hv_with_separate_winding_transformer"]
Lpl = Literal["none", "I", "II", "III", "IV"]
Source = Literal["S1", "S2", "S3", "S4"]

_C_D: dict[str, float] = {  # Table A.1
    "surrounded_by_higher_objects": 0.25,
    "surrounded_by_same_height_or_smaller": 0.5,
    "isolated": 1.0,
    "isolated_hilltop": 2.0,
}
_C_T: dict[str, float] = {  # Table A.3
    "lv_telecom_or_data": 1.0,
    "hv_with_separate_winding_transformer": 0.2,
}
_C_E: dict[str, float] = {  # Table A.4
    "rural": 1.0,
    "suburban": 0.5,
    "urban": 0.1,
    "urban_buildings_over_20m": 0.01,
}
# Clause A.4: section length to assume when it is not known.
_DEFAULT_SECTION_LENGTH_M = 1000.0
# Measures that act on persons rather than on the down-conductor/earthing hardware;
# only these are credited for direct strikes (B.3) and line touch voltage (B.7).
_PERSON_MEASURES = ("warning_notice", "access_restrictions")


class _Strict(BaseModel):
    # Unknown keys are rejected: a misspelt optional field must not fall back silently.
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


class RiskLineSection(_Strict):
    """One line section between the structure and the first node (Clauses 8.4, A.4)."""

    length_m: float | None = Field(default=None, gt=0.0)
    """None: unknown, taken as 1 000 m (Clause A.4)."""
    routing: Literal["aerial", "buried", "buried_meshed_earth"]
    installation: Installation
    environment: Literal["rural", "suburban", "urban", "urban_buildings_over_20m"]
    soil_resistivity_ohm_m: float | None = Field(default=None, gt=0.0)
    """Buried sections only; above 400 ohm.m it enlarges A_L (Clause A.4 NOTE 3)."""

    @model_validator(mode="after")
    def _check(self) -> "RiskLineSection":
        if self.soil_resistivity_ohm_m is not None and self.routing != "buried":
            raise ValueError("soil_resistivity_ohm_m applies only to buried sections.")
        return self


class AdjacentStructure(_Strict):
    """Structure at the far end of a line (N_DJ, Eq. (A.6))."""

    length_m: float = Field(gt=0.0)
    width_m: float = Field(gt=0.0)
    height_m: float = Field(gt=0.0)
    location: Location
    installation: Installation
    """Type of the line section arriving at the adjacent structure (C_T)."""


class RiskLine(_Strict):
    """Metallic power or telecommunication line. Do not list metal-free optical lines.

    Where several lines share a route to the same equipment, enter only the one with
    the highest N_L and N_I (Clause 8.2). Shielding fields describe the whole line; if
    sections differ, enter the least favourable.
    """

    id: str = Field(min_length=1)
    sections: list[RiskLineSection] = Field(min_length=1)
    adjacent_structure: AdjacentStructure | None
    """Required; null states that no adjacent structure needs to be considered."""
    u_w_kv: float = Field(gt=0.0)
    """Lowest rated impulse withstand voltage of the equipment connected to the line."""
    shielding: Literal[
        "aerial_unshielded",
        "buried_unshielded",
        "multi_grounded_neutral_power",
        "shielded_buried",
        "shielded_aerial",
        "lightning_protective_cable",
        "isolating_interface",
    ]
    shield_bonded_to_equipment_bar: bool | None = None
    shield_resistance_ohm_per_km: float | None = Field(default=None, gt=0.0)
    isolating_interface_protected_or_tested: bool | None = None
    bonding_spd_lpl: Lpl = "none"
    """LPL of the equipotential-bonding SPD at the line entrance (P_EB, Table B.13)."""

    def factors(self) -> tuple[float, float, float]:
        """C_LD, C_LI (Table B.9) and P_LD (Tables B.11/B.12)."""
        c_ld, c_li = table_b9_line_factors(
            self.shielding,
            shield_bonded_to_same_bar=self.shield_bonded_to_equipment_bar,
            isolation_interface_surge_protected_or_tested=(
                self.isolating_interface_protected_or_tested
            ),
        )
        bonded_shield = self.shielding in ("shielded_buried", "shielded_aerial") and bool(
            self.shield_bonded_to_equipment_bar
        )
        if self.shield_resistance_ohm_per_km is not None and not bonded_shield:
            raise ValueError(
                f"line {self.id!r}: shield_resistance_ohm_per_km applies only to a shield "
                "bonded to the equipment bonding bar."
            )
        p_ld = p_ld_from_table(
            self.u_w_kv,
            shield_bonded_to_same_bar=bonded_shield,
            shield_resistance_ohm_per_km=self.shield_resistance_ohm_per_km,
        )
        return c_ld, c_li, p_ld

    @model_validator(mode="after")
    def _check(self) -> "RiskLine":
        self.factors()
        return self


class InternalSystem(_Strict):
    """Internal system in a zone (P_C, P_M, P_W, P_Z)."""

    id: str = Field(min_length=1)
    line_id: str | None
    """Required; null states that no metallic external line feeds the system."""
    u_w_kv: float = Field(gt=0.0)
    wiring: Literal[
        "unshielded_uncontrolled_loops",
        "same_conduit_or_small_building_25m2",
        "same_conduit_0_1m_or_10m2",
        "same_cable_or_0_5m2",
        "bonded_shield_or_metal_conduit",
    ]
    circuit_length_m: float = Field(default=100.0, gt=0.0)
    """Table B.10 reference length is 100 m."""
    loop_area_m2: float | None = Field(default=None, ge=0.0)
    coordinated_spd_lpl: Lpl = "none"
    p_spd_override: dict[Source, float] | None = None
    """P_SPD per source from a detailed investigation (B.5 NOTE 4, Annex D)."""
    p_spd_override_basis: str | None = Field(default=None, min_length=1)
    induced_voltage_below_u_w_demonstrated: bool = False
    """Table B.9 NOTE 7: U_i <= U_w shown per IEC 62305-4:2024 Annex A/H."""

    @model_validator(mode="after")
    def _check(self) -> "InternalSystem":
        if (self.p_spd_override is None) != (self.p_spd_override_basis is None):
            raise ValueError("p_spd_override and p_spd_override_basis must be given together.")
        if self.p_spd_override is not None:
            if self.coordinated_spd_lpl != "none":
                raise ValueError("Give either coordinated_spd_lpl or p_spd_override, not both.")
            if set(self.p_spd_override) != {"S1", "S2", "S3", "S4"}:
                raise ValueError("p_spd_override must state S1, S2, S3 and S4.")
            if any(not 0.0 <= value <= 1.0 for value in self.p_spd_override.values()):
                raise ValueError("p_spd_override values must be in [0, 1].")
        return self

    def p_spd(self, source: Source, *, lps_or_natural_lps: bool) -> float:
        if self.p_spd_override is None:
            return p_spd_for_lpl(
                self.coordinated_spd_lpl, source, lps_or_natural_lps=lps_or_natural_lps
            )
        # B.5 NOTE 1 applies to any coordinated SPD system, however P_SPD was derived.
        if source == "S1" and not lps_or_natural_lps:
            return 1.0
        return self.p_spd_override[source]

    def c_ld_for_p_c(self, line: RiskLine | None) -> float:
        """C_LD in Eq. (B.5): Table B.9 values hold for shielded internal systems (NOTE 7)."""
        if self.wiring == "bonded_shield_or_metal_conduit":
            return 0.0 if line is None else line.factors()[0]
        no_conducted_path = line is None or line.shielding == "lightning_protective_cable"
        if no_conducted_path and self.induced_voltage_below_u_w_demonstrated:
            return 0.0
        return 1.0


class LossOverride(_Strict):
    """Project-specific mean relative losses replacing Table C.2 defaults (Clause C.2)."""

    basis: str = Field(min_length=1)
    l_t: float | None = Field(default=None, ge=0.0, le=1.0)
    l_d: float | None = Field(default=None, ge=0.0, le=1.0)
    l_f1: float | None = Field(default=None, ge=0.0, le=1.0)
    l_f2: float | None = Field(default=None, ge=0.0, le=1.0)
    l_o1: float | None = Field(default=None, ge=0.0, le=1.0)
    l_o2: float | None = Field(default=None, ge=0.0, le=1.0)


class RiskZone(_Strict):
    """Risk zone with homogeneous characteristics (Clause 8.3)."""

    id: str = Field(min_length=1)
    surface_type: Literal[
        "agricultural_concrete", "marble_ceramic", "gravel_moquette_carpet", "asphalt_linoleum_wood"
    ]
    persons_exposed_to_direct_strike: bool
    """P_O of Eq. (B.3): persons can stand in an area open to a direct flash."""
    exposed_area_protected_by_lps: bool = False
    """Exposed area lies inside the volume protected by the LPS (B.3 NOTE 3)."""
    protection_measures: list[
        Literal[
            "warning_notice",
            "insulation_of_exposed_parts",
            "meshed_earth_equipotentialization",
            "natural_lps",
            "access_restrictions",
        ]
    ] = Field(default_factory=list)
    fire_risk_level: Literal[
        "explosion_zone_0_20",
        "explosion_zone_1_21",
        "explosion_zone_2_22",
        "fire_high",
        "fire_ordinary",
        "fire_low",
        "none",
    ]
    fire_provisions: Literal["none", "passive_or_manual", "automatic"] = "none"
    shield_mesh_widths_m: list[float] = Field(default_factory=list)
    """Mesh width of each cascaded spatial shield around the zone (K_S2, Eq. (B.9))."""
    internal_systems: list[InternalSystem]
    """Required; an empty list states that the zone contains no internal system."""
    loss_category: Literal["very_high", "high", "normal", "low"]
    loss_override: LossOverride | None = None
    internal_failure_endangers_life: bool
    """Table 3 footnote a: include R_C1, R_M1, R_W1, R_Z1."""
    internal_failure_causes_physical_damage: bool
    """Table 3 footnote b: include R_C2, R_M2, R_W2, R_Z2."""
    persons_hours_per_year: float = Field(default=8760.0, ge=0.0, le=8760.0)
    """t_z; 8 760 h when unknown (B.11 NOTE 1)."""
    equipment_hours_per_year: float = Field(default=8760.0, ge=0.0, le=8760.0)
    """t_e; 8 760 h when unknown (B.12 NOTE 1)."""
    tolerable_frequency_ft: float | None = Field(default=None, gt=0.0)
    """F_T chosen by the owner (Clause 9.3); no F verdict without it."""
    # --- Thunderstorm warning system (Annex B.1); credited only when every
    # condition below is declared AND an LPS/natural LPS is present.
    has_tws: bool = False
    """A thunderstorm warning system (TWS) protects people in this zone."""
    tws_failure_to_warn_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    """Manufacturer FTWR; required together with POD and lead time for credit."""
    tws_probability_of_detection: float | None = Field(default=None, ge=0.0, le=1.0)
    """Manufacturer probability of detection; required with FTWR and lead time."""
    tws_pod_lead_time_min: float | None = Field(default=None, gt=0.0)
    """Manufacturer lead time (min); required with FTWR and POD."""
    tws_complies_with_iec_62793: bool = False
    """Attested: the TWS complies with IEC 62793."""
    tws_protective_actions_activated: bool = False
    """Attested: applicable protective actions are activated on warning."""
    tws_lead_time_sufficient: bool = False
    """Attested: the lead time is sufficient for those actions."""

    @model_validator(mode="after")
    def _check(self) -> "RiskZone":
        ids = [system.id for system in self.internal_systems]
        if len(ids) != len(set(ids)):
            raise ValueError(f"zone {self.id!r}: internal system ids must be unique.")
        if any(width <= 0.0 for width in self.shield_mesh_widths_m):
            raise ValueError(f"zone {self.id!r}: shield_mesh_widths_m must be > 0.")
        p_am_from_measures(list(self.protection_measures))
        if self.fire_risk_level.startswith("explosion"):
            if self.fire_provisions != "none":
                raise ValueError(f"zone {self.id!r}: r_p = 1 is required with a risk of explosion.")
            if not (
                self.internal_failure_endangers_life
                and self.internal_failure_causes_physical_damage
            ):
                raise ValueError(
                    f"zone {self.id!r}: Table 3 footnotes a and b apply with a risk of "
                    "explosion; both internal_failure flags must be true."
                )
        return self


SurroundingsScenario = Literal[
    "explosion_overpressure",
    "thermal_flux",
    "toxic_fumes",
    "soil_pollution",
    "water_pollution",
    "radioactive_material",
]

# Table E.2: t_zE / 8760 by type of surrounding (mixed environments: highest applies).
_SURROUNDINGS_TZE_RATIO: dict[str, float] = {
    "working_site": 0.25,
    "working_site_multi_shift": 1.0,
    "structures_open_to_public": 0.5,
    "activity_zones": 0.75,
    "residences": 1.0,
    "roads": 1.0,
    "railways": 0.25,
    "inland_waterways": 0.1,
    "pedestrian_ways": 0.75,
    "open_grounds_infrequent": 0.25,
    "infrequent_areas": 0.25,
    "normal_frequent_areas": 0.5,
    "sporadic_attendance": 0.1,
}

# Table E.3 (loss L1): (L_F1E, L_O1E) remaining inside / spreading outside the site fence.
_TABLE_E3_LOSS_L1: dict[str, dict[str, tuple[float, float]]] = {
    "explosion_overpressure": {"inside_fence": (0.25, 0.025), "outside_fence": (0.5, 0.05)},
    "thermal_flux": {"inside_fence": (0.05, 0.005), "outside_fence": (0.1, 0.01)},
    "toxic_fumes": {"inside_fence": (0.1, 0.01), "outside_fence": (1.0, 0.1)},
    "soil_pollution": {"inside_fence": (0.1, 0.01), "outside_fence": (0.5, 0.05)},
    "water_pollution": {"inside_fence": (0.25, 0.025), "outside_fence": (2.5, 0.25)},
    "radioactive_material": {"inside_fence": (0.5, 0.05), "outside_fence": (5.0, 0.5)},
}

# Table E.4 (loss L2): (L_F2E, L_O2E) by scenario.
_TABLE_E4_LOSS_L2: dict[str, tuple[float, float]] = {
    "explosion_overpressure": (0.5, 0.05),
    "thermal_flux": (0.1, 0.01),
    "toxic_fumes": (0.5, 0.05),
    "soil_pollution": (0.2, 0.02),
    "water_pollution": (0.5, 0.05),
    "radioactive_material": (1.0, 0.1),
}


class SurroundingsInput(_Strict):
    """Annex E declaration for damage to the surroundings (Tables E.1-E.4).

    Required when ``surroundings_can_be_endangered`` is true for a complete
    assessment. Scenarios and losses come from Tables E.3/E.4 unless explicit
    overrides (detailed investigation) are declared with a basis. When a
    scenario is not justified, state None for it: its losses are then zero
    (Annex E.2: "When a scenario does not justify a component then this
    component should be taken equal to zero").
    """

    environment: Literal[
        "working_site",
        "working_site_multi_shift",
        "structures_open_to_public",
        "activity_zones",
        "residences",
        "roads",
        "railways",
        "inland_waterways",
        "pedestrian_ways",
        "open_grounds_infrequent",
        "infrequent_areas",
        "normal_frequent_areas",
        "sporadic_attendance",
    ]
    """Table E.2 surrounding type; use the highest ratio for mixed environments."""
    l1_scenario: SurroundingsScenario | None = None
    """Table E.3 scenario for loss L1; None: no L1 surroundings scenario."""
    l1_spread: Literal["inside_fence", "outside_fence"] | None = None
    """Whether the L1 environmental risk stays inside the site fence (Table E.3)."""
    l2_scenario: SurroundingsScenario | None = None
    """Table E.4 scenario for loss L2; None: no L2 surroundings scenario."""
    l_f1e_override: float | None = Field(default=None, ge=0.0)
    """Project-specific L_F1E replacing Table E.3 (detailed investigation)."""
    l_o1e_override: float | None = Field(default=None, ge=0.0)
    """Project-specific L_O1E replacing Table E.3."""
    l_f2e_override: float | None = Field(default=None, ge=0.0)
    """Project-specific L_F2E replacing Table E.4."""
    l_o2e_override: float | None = Field(default=None, ge=0.0)
    """Project-specific L_O2E replacing Table E.4."""
    loss_override_basis: str | None = Field(default=None, min_length=1)
    """Required together with any override above (detailed-investigation basis)."""
    internal_failure_endangers_surroundings: bool = False
    """Table E.1 footnote a: R_C1E/R_M1E/R_W1E/R_Z1E justified (explosion risk,
    hospitals, or equivalent life-endangering failure scenarios)."""
    internal_failure_physical_damage_surroundings: bool = False
    """Table E.1 footnote b: R_C2E/R_M2E/R_W2E/R_Z2E justified (mainly explosion risk)."""

    @model_validator(mode="after")
    def _check(self) -> "SurroundingsInput":
        if (self.l1_scenario is None) != (self.l1_spread is None):
            raise ValueError("l1_scenario and l1_spread must be given together.")
        overrides = (
            self.l_f1e_override,
            self.l_o1e_override,
            self.l_f2e_override,
            self.l_o2e_override,
        )
        if any(value is not None for value in overrides) and self.loss_override_basis is None:
            raise ValueError(
                "loss_override_basis is required when any Annex E loss override is given."
            )
        if self.loss_override_basis is not None and not any(
            value is not None for value in overrides
        ):
            raise ValueError("loss_override_basis without any loss override is meaningless.")
        if (
            self.l1_scenario is None
            and self.l2_scenario is None
            and not any(value is not None for value in overrides)
        ):
            raise ValueError(
                "surroundings declaration states no L1/L2 scenario and no loss override; "
                "state the justified scenario(s) or declare the surroundings not at risk "
                "via surroundings_can_be_endangered."
            )
        return self

    @property
    def p_pe(self) -> float:
        """P_PE = t_zE / 8760 (Eq. E.3) from the Table E.2 environment."""
        return _SURROUNDINGS_TZE_RATIO[self.environment]

    def loss_values(self) -> dict[str, float]:
        """Resolved (L_F1E, L_O1E, L_F2E, L_O2E); Table E.3/E.4 or overrides; 0 if unjustified."""
        if self.l1_scenario is not None:
            if self.l1_spread is None:  # enforced by _check; defensive for direct calls
                raise ValueError("l1_spread is required when l1_scenario is given.")
            l_f1e, l_o1e = _TABLE_E3_LOSS_L1[self.l1_scenario][self.l1_spread]
        else:
            l_f1e, l_o1e = 0.0, 0.0
        if self.l2_scenario is not None:
            l_f2e, l_o2e = _TABLE_E4_LOSS_L2[self.l2_scenario]
        else:
            l_f2e, l_o2e = 0.0, 0.0
        if self.l_f1e_override is not None:
            l_f1e = self.l_f1e_override
        if self.l_o1e_override is not None:
            l_o1e = self.l_o1e_override
        if self.l_f2e_override is not None:
            l_f2e = self.l_f2e_override
        if self.l_o2e_override is not None:
            l_o2e = self.l_o2e_override
        return {"l_f1e": l_f1e, "l_o1e": l_o1e, "l_f2e": l_f2e, "l_o2e": l_o2e}


class ZonedRiskInput(_Strict):
    structure_length_m: float = Field(gt=0.0)
    structure_width_m: float = Field(gt=0.0)
    structure_height_m: float = Field(gt=0.0)
    nsg_per_km2_year: float = Field(gt=0.0)
    """Ground strike-point density N_SG (k x N_G when only N_G is known, Eq. (A.1))."""
    ng_to_nsg_factor: float = Field(default=2.0, gt=0.0)
    """k of Eqs. (A.7)/(A.11); 2 when the data provider gives none (A.1 NOTE 1)."""
    structure_location: Location
    structure_type: Literal["wood_masonry", "continuous_rc_or_metal_framework"]
    lps_class: Lpl
    protection_variant: Literal[
        "standard", "framework_natural_downconductor", "metal_roof_full_protection"
    ] = "standard"
    natural_lps_bonded: bool = False
    """Continuous metal/RC framework acts as a natural LPS with IEC 62305-3 bonding."""
    structure_shield_mesh_width_m: float | None = Field(default=None, gt=0.0)
    """Grid-like shield at LPZ 0/1 (K_S1, Eq. (B.8)); None: no shielding credit."""
    surroundings_can_be_endangered: bool
    """Annex E: damage could spread to neighbours or the environment."""
    surroundings: SurroundingsInput | None = None
    """Annex E declaration; required for a complete verdict when endangerment
    is declared. Null with endangerment true keeps the honest INCOMPLETE path."""
    lines: list[RiskLine]
    zones: list[RiskZone] = Field(min_length=1)
    tolerable_risk_rt: float = Field(default=1e-5, gt=0.0)
    """Representative value of Clause 7.3 NOTE 1; the competent authority may set another."""

    @model_validator(mode="after")
    def _check(self) -> "ZonedRiskInput":
        p_lps(self.lps_class, self.protection_variant)
        if self.surroundings is not None and not self.surroundings_can_be_endangered:
            raise ValueError(
                "surroundings declaration given but surroundings_can_be_endangered is false."
            )
        if self.natural_lps_bonded and self.structure_type != "continuous_rc_or_metal_framework":
            raise ValueError("natural_lps_bonded requires a continuous metal or RC framework.")
        lines = {line.id: line for line in self.lines}
        if len(lines) != len(self.lines):
            raise ValueError("line ids must be unique.")
        if len({zone.id for zone in self.zones}) != len(self.zones):
            raise ValueError("zone ids must be unique.")
        used: set[str] = set()
        for zone in self.zones:
            if "natural_lps" in zone.protection_measures and not self.natural_lps_bonded:
                raise ValueError(
                    f"zone {zone.id!r}: the natural_lps measure requires natural_lps_bonded."
                )
            if zone.exposed_area_protected_by_lps and self.lps_class == "none":
                raise ValueError(
                    f"zone {zone.id!r}: exposed_area_protected_by_lps requires an LPS class."
                )
            for system in zone.internal_systems:
                if system.line_id is None:
                    continue
                line = lines.get(system.line_id)
                if line is None:
                    raise ValueError(
                        f"internal system {system.id!r}: unknown line_id {system.line_id!r}."
                    )
                if system.u_w_kv < line.u_w_kv:
                    raise ValueError(
                        f"internal system {system.id!r}: u_w_kv is below that of line "
                        f"{line.id!r}, which must be the lowest connected value."
                    )
                used.add(line.id)
        unused = sorted(set(lines) - used)
        if unused:
            raise ValueError(
                f"lines {unused} feed no internal system, so their risk would be omitted."
            )
        return self


class LineEvents(BaseModel):
    line_id: str
    n_l: float
    n_dj: float
    n_i: float


class ZoneRiskComponents(BaseModel):
    """Table 3 components per year; suffix 1/2 is loss type L1/L2."""

    r_at: float
    r_ad: float
    r_b1: float
    r_c1: float
    r_m1: float
    r_u: float
    r_v1: float
    r_w1: float
    r_z1: float
    r_b2: float
    r_c2: float
    r_m2: float
    r_v2: float
    r_w2: float
    r_z2: float


class ZoneDamageFrequency(BaseModel):
    """Table 4 partial frequencies per year."""

    f_c: float
    f_m: float
    f_w: float
    f_z: float


class ZoneRiskResult(BaseModel):
    zone_id: str
    components: ZoneRiskComponents
    risk_l1: float
    risk_l2: float
    risk_total: float
    risk_within_tolerable: bool | None
    dominant_component: str | None
    frequency: ZoneDamageFrequency
    frequency_total: float
    frequency_within_tolerable: bool | None
    # Probability products actually used (transparency; the Annex E envelope
    # and the TWS credit are read from these).
    p_b: float
    equipment_exposure_p_e: float
    p_tws: float
    # Rate x probability products before exposure/loss factors (per year):
    # n_p_c = N_D*P_C, n_p_m = N_M*P_M, n_p_u/n_p_v/n_p_w = sum over lines of
    # (N_L+N_DJ)*P_*, n_p_z = sum over lines of N_I*P_Z. The Annex E
    # surroundings envelope is built from the governing zone's products.
    n_p_c: float
    n_p_m: float
    n_p_u: float
    n_p_v: float
    n_p_w: float
    n_p_z: float


class SurroundingsRiskComponents(BaseModel):
    """Table E.1 Annex E components per year; suffix 1E/2E is loss type L1/L2."""

    r_b1e: float
    r_v1e: float
    r_c1e: float
    r_m1e: float
    r_w1e: float
    r_z1e: float
    r_b2e: float
    r_v2e: float
    r_c2e: float
    r_m2e: float
    r_w2e: float
    r_z2e: float


class SurroundingsRiskResult(BaseModel):
    """Annex E surroundings risk evaluated from the governing zone's products."""

    components: SurroundingsRiskComponents
    risk_l1e: float
    risk_l2e: float
    p_pe: float
    loss_values_used: dict[str, float]
    basis_zone_id: str
    within_tolerable_l1: bool
    within_tolerable_l2: bool


class ZonedRiskResult(BaseModel):
    collection_area_ad_m2: float
    annual_events_nd: float
    annual_events_nm: float | None
    line_events: list[LineEvents]
    zones: list[ZoneRiskResult]
    surroundings: SurroundingsRiskResult | None = None
    governing_zone_id: str
    tolerable_risk_rt: float
    risk_assessment_complete: bool
    protection_required: bool | None
    status: str
    calculation_notes: list[str]
    scope_note: str = (
        "Results follow from declared inputs that this software does not verify. They do not "
        "certify an installation; a competent person must review them."
    )


def _any_fails(probabilities: list[float]) -> float:
    """Eqs. (10)/(11): probability that at least one internal system fails."""
    return 1.0 - math.prod(1.0 - value for value in probabilities)


class ZonedRiskEngine:
    """Evaluate risk R (Clause 8) and frequency of damage F (Clause 9) per zone."""

    def evaluate(self, inp: ZonedRiskInput) -> ZonedRiskResult:
        notes: list[str] = [
            "P_TWS is credited per zone only when the Annex B.1 conditions are fully "
            "declared and an LPS/natural LPS is present; otherwise P_TWS = 1.",
            "R_M and R_Z are added in full and can overlap (IEC 62305-2:2024 6.3.1 NOTE 2).",
            "Metallic pipes are assumed bonded at the structure entrance (6.2.3 NOTE 2).",
        ]
        a_d = structure_collection_area_m2(
            inp.structure_length_m, inp.structure_width_m, inp.structure_height_m
        )
        n_d = annual_events_to_structure(inp.nsg_per_km2_year, a_d, _C_D[inp.structure_location])

        withstands = [system.u_w_kv for zone in inp.zones for system in zone.internal_systems]
        n_m: float | None = None
        if withstands:
            a_m = near_structure_collection_area_m2(
                inp.structure_length_m, inp.structure_width_m, min(withstands)
            )
            n_m = annual_events_near_structure(inp.nsg_per_km2_year, a_m, inp.ng_to_nsg_factor)

        lines = {line.id: line for line in inp.lines}
        events = {line.id: self._line_events(inp, line, notes) for line in inp.lines}

        lps_or_natural = inp.lps_class != "none" or inp.natural_lps_bonded
        k_s1 = (
            1.0
            if inp.structure_shield_mesh_width_m is None
            else k_s1_or_k_s2_from_mesh_width(inp.structure_shield_mesh_width_m)
        )
        if inp.structure_shield_mesh_width_m is not None or any(
            zone.shield_mesh_widths_m for zone in inp.zones
        ):
            notes.append(
                "K_S1/K_S2 = 0.12 w assume circuits at least one mesh width from the shield "
                "(Clause B.6)."
            )

        zones = [
            self._zone(inp, zone, n_d, n_m or 0.0, lines, events, k_s1, lps_or_natural, notes)
            for zone in inp.zones
        ]
        governing = max(zones, key=lambda zone: zone.risk_total)
        exceeded = governing.risk_total > inp.tolerable_risk_rt

        surroundings_result: SurroundingsRiskResult | None = None
        surroundings_exceeded = False
        if inp.surroundings is not None:
            surroundings_result = self._surroundings(inp, governing, n_d, notes)
            surroundings_exceeded = not (
                surroundings_result.within_tolerable_l1 and surroundings_result.within_tolerable_l2
            )

        endangered_unresolved = inp.surroundings_can_be_endangered and inp.surroundings is None
        if endangered_unresolved:
            notes.append(
                "Annex E damage to the surroundings is declared possible but not evaluated: the "
                "zone risks exclude it, so a risk at or below R_T is not a verdict."
            )
        # Omitted Annex E risk can only add: exceeding R_T is conclusive, meeting it is not.
        protection_required = (
            True
            if (exceeded or surroundings_exceeded)
            else None
            if endangered_unresolved
            else False
        )
        return ZonedRiskResult(
            collection_area_ad_m2=a_d,
            annual_events_nd=n_d,
            annual_events_nm=n_m,
            line_events=list(events.values()),
            zones=zones,
            surroundings=surroundings_result,
            governing_zone_id=governing.zone_id,
            tolerable_risk_rt=inp.tolerable_risk_rt,
            risk_assessment_complete=not endangered_unresolved,
            protection_required=protection_required,
            status=(
                "INCOMPLETE (Annex E surroundings risk not evaluated)"
                if endangered_unresolved
                else "CALCULATED (all Table 3 components + Annex E surroundings, declared inputs)"
                if surroundings_result is not None
                else "CALCULATED (all Table 3 components, declared inputs)"
            ),
            calculation_notes=notes,
        )

    @staticmethod
    def _surroundings(
        inp: ZonedRiskInput,
        governing: ZoneRiskResult,
        n_d: float,
        notes: list[str],
    ) -> SurroundingsRiskResult:
        """Annex E (Table E.1) surroundings risk for loss types L1 and L2.

        Event rates and Annex B probability products are taken from the
        governing zone (the maximum-risk zone): Annex E is a structure-level
        assessment, and the governing zone's products are the disclosed
        envelope for it. Footnote a/b components are zero unless the
        corresponding SurroundingsInput flags justify them (Annex E.2).
        """
        surroundings = inp.surroundings
        if surroundings is None:  # caller guarantees; defensive
            raise ValueError("Annex E surroundings input is required.")
        losses = surroundings.loss_values()
        p_pe = surroundings.p_pe

        # Table E.3 footnote g: inside-fence Table E.3 values are multiplied by
        # (1 - P_TWS) when a credited TWS is present. Overrides are detailed-
        # investigation values and are not adjusted.
        if (
            surroundings.l1_spread == "inside_fence"
            and surroundings.l1_scenario is not None
            and governing.p_tws < 1.0
        ):
            factor = 1.0 - governing.p_tws
            if surroundings.l_f1e_override is None:
                losses["l_f1e"] *= factor
            if surroundings.l_o1e_override is None:
                losses["l_o1e"] *= factor
            notes.append(
                "Annex E Table E.3 footnote g: inside-fence L_F1E/L_O1E multiplied by "
                f"(1 - P_TWS) = {factor:.6g} (governing zone TWS credit)."
            )

        flag_a = surroundings.internal_failure_endangers_surroundings
        flag_b = surroundings.internal_failure_physical_damage_surroundings
        p_e = governing.equipment_exposure_p_e
        components = SurroundingsRiskComponents(
            r_b1e=n_d * governing.p_b * p_pe * losses["l_f1e"],
            r_v1e=governing.n_p_v * p_pe * losses["l_f1e"],
            r_c1e=governing.n_p_c * p_pe * p_e * losses["l_o1e"] if flag_a else 0.0,
            r_m1e=governing.n_p_m * p_pe * p_e * losses["l_o1e"] if flag_a else 0.0,
            r_w1e=governing.n_p_w * p_pe * p_e * losses["l_o1e"] if flag_a else 0.0,
            r_z1e=governing.n_p_z * p_pe * p_e * losses["l_o1e"] if flag_a else 0.0,
            r_b2e=n_d * governing.p_b * losses["l_f2e"],
            r_v2e=governing.n_p_v * losses["l_f2e"],
            r_c2e=governing.n_p_c * p_e * losses["l_o2e"] if flag_b else 0.0,
            r_m2e=governing.n_p_m * p_e * losses["l_o2e"] if flag_b else 0.0,
            r_w2e=governing.n_p_w * p_e * losses["l_o2e"] if flag_b else 0.0,
            r_z2e=governing.n_p_z * p_e * losses["l_o2e"] if flag_b else 0.0,
        )
        values = components.model_dump()
        risk_l1e = sum(value for name, value in values.items() if name.endswith("1e"))
        risk_l2e = sum(value for name, value in values.items() if name.endswith("2e"))
        notes.append(
            f"Annex E surroundings evaluated with governing zone {governing.zone_id!r} "
            "probability products (structure-level envelope); P_PE = "
            f"{p_pe:g} from Table E.2 environment {surroundings.environment!r}."
        )
        if not flag_a:
            notes.append(
                "Annex E footnote a components (R_C1E/R_M1E/R_W1E/R_Z1E) taken as zero: "
                "internal_failure_endangers_surroundings not declared."
            )
        if not flag_b:
            notes.append(
                "Annex E footnote b components (R_C2E/R_M2E/R_W2E/R_Z2E) taken as zero: "
                "internal_failure_physical_damage_surroundings not declared."
            )
        return SurroundingsRiskResult(
            components=components,
            risk_l1e=risk_l1e,
            risk_l2e=risk_l2e,
            p_pe=p_pe,
            loss_values_used=dict(losses),
            basis_zone_id=governing.zone_id,
            within_tolerable_l1=risk_l1e <= inp.tolerable_risk_rt,
            within_tolerable_l2=risk_l2e <= inp.tolerable_risk_rt,
        )

    @staticmethod
    def _line_events(inp: ZonedRiskInput, line: RiskLine, notes: list[str]) -> LineEvents:
        n_l = n_i = 0.0
        for index, section in enumerate(line.sections):
            length = section.length_m
            if length is None:
                length = _DEFAULT_SECTION_LENGTH_M
                notes.append(
                    f"Line {line.id!r} section {index}: length unknown, 1000 m assumed (Clause A.4)."
                )
            c_i = line_installation_factor(section.routing)
            c_t = _C_T[section.installation]
            c_e = _C_E[section.environment]
            a_l = 40.0 * length
            rho = section.soil_resistivity_ohm_m
            if section.routing == "buried" and rho is not None and rho > 400.0:
                # A.4 NOTE 3 gives the product C_I * A_L = 0.6 * sqrt(rho) * L_L.
                a_l = 0.6 * math.sqrt(rho) * length / c_i
            n_l += annual_events_to_line(inp.nsg_per_km2_year, a_l, c_i, c_t, c_e)
            n_i += annual_events_near_line(
                inp.nsg_per_km2_year,
                near_line_collection_area_m2(length, line.u_w_kv),
                inp.ng_to_nsg_factor,
                c_i,
                c_t,
                c_e,
            )
        n_dj = 0.0
        adjacent = line.adjacent_structure
        if adjacent is not None:
            area = structure_collection_area_m2(
                adjacent.length_m, adjacent.width_m, adjacent.height_m
            )
            n_dj = _C_T[adjacent.installation] * annual_events_to_structure(
                inp.nsg_per_km2_year, area, _C_D[adjacent.location]
            )
        return LineEvents(line_id=line.id, n_l=n_l, n_dj=n_dj, n_i=n_i)

    @staticmethod
    def _zone(
        inp: ZonedRiskInput,
        zone: RiskZone,
        n_d: float,
        n_m: float,
        lines: dict[str, RiskLine],
        events: dict[str, LineEvents],
        k_s1: float,
        lps_or_natural: bool,
        notes: list[str],
    ) -> ZoneRiskResult:
        table = loss(zone.loss_category)
        override = zone.loss_override
        if override is not None:
            notes.append(f"Zone {zone.id!r}: loss values overridden; basis: {override.basis}.")

        def loss_value(name: str) -> float:
            chosen = None if override is None else getattr(override, name)
            value = table[name] if chosen is None else chosen
            if value is None:
                raise ValueError(f"Table C.2 provides no {name} for {zone.loss_category!r}.")
            return float(value)

        l_t, l_d = loss_value("l_t"), loss_value("l_d")
        l_f1, l_f2 = loss_value("l_f1"), loss_value("l_f2")
        l_o1 = loss_value("l_o1") if zone.internal_failure_endangers_life else 0.0
        l_o2 = loss_value("l_o2") if zone.internal_failure_causes_physical_damage else 0.0

        p_p = p_person_exposure(zone.persons_hours_per_year)
        p_e = p_equipment_exposure(zone.equipment_hours_per_year)
        r_t = r_t_from_surface(zone.surface_type)
        fire, provisions = r_f(zone.fire_risk_level), r_p(zone.fire_provisions)
        measures = list(zone.protection_measures)
        person_am = p_am_from_measures([m for m in measures if m in _PERSON_MEASURES])
        p_lps_value = p_lps(inp.lps_class, inp.protection_variant)
        if "meshed_earth_equipotentialization" in measures:
            notes.append(
                f"Zone {zone.id!r}: meshed earth reduces step voltage only (Table B.1 footnote a)."
            )
        if measures and not lps_or_natural:
            notes.append(
                f"Zone {zone.id!r}: Table B.1 measures are not credited for flashes to a "
                "structure without an LPS (B.2 NOTE 2, Table 2 footnote h)."
            )

        # S1: flashes to the structure.
        # Annex B.1 TWS: p_tws() validates the declared data and returns the
        # miss probability only when every credit condition is attested.
        # Credit additionally requires an LPS or bonded natural LPS
        # (B.2 NOTE 2 / Table 2 footnote h, as in risk_factors.p_at_touch_step).
        p_tws_zone = p_tws(
            has_tws=zone.has_tws,
            failure_to_warn_ratio=zone.tws_failure_to_warn_ratio,
            probability_of_detection=zone.tws_probability_of_detection,
            lead_time_min=zone.tws_pod_lead_time_min,
            complies_with_iec_62793=zone.tws_complies_with_iec_62793,
            protective_actions_activated=zone.tws_protective_actions_activated,
            lead_time_sufficient=zone.tws_lead_time_sufficient,
        )
        if not lps_or_natural:
            if p_tws_zone < 1.0:
                notes.append(
                    f"Zone {zone.id!r}: TWS declared but no LPS/natural LPS is present; "
                    "no P_TWS credit applied (Annex B.2 NOTE 2)."
                )
            p_tws_zone = 1.0
        elif p_tws_zone < 1.0:
            notes.append(
                f"Zone {zone.id!r}: P_TWS = {p_tws_zone:.6g} credited (Annex B.1: "
                "IEC 62793 compliance, activated protective actions, sufficient "
                "lead time, complete FTWR/POD/lead-time data declared)."
            )
        p_at = (
            p_lps_value
            * (p_am_from_measures(measures) if lps_or_natural else 1.0)
            * r_t
            * p_tws_zone
        )
        p_ad = 0.0
        if zone.persons_exposed_to_direct_strike:
            p_ad = (person_am if lps_or_natural else 1.0) * p_tws_zone
            if zone.exposed_area_protected_by_lps:
                p_ad *= p_lps_value
        p_b_value = p_b(
            inp.lps_class,
            zone.fire_risk_level,
            inp.structure_type,
            inp.protection_variant,
            zone.fire_provisions,
        )

        # S1/S2: internal systems, combined with Eqs. (10) and (11).
        k_s2 = math.prod(k_s1_or_k_s2_from_mesh_width(w) for w in zone.shield_mesh_widths_m)
        p_c_all: list[float] = []
        p_m_all: list[float] = []
        by_line: dict[str, list[InternalSystem]] = {}
        for system in zone.internal_systems:
            line = None if system.line_id is None else lines[system.line_id]
            if line is not None:
                by_line.setdefault(line.id, []).append(system)
            p_c_all.append(
                p_c(
                    system.p_spd("S1", lps_or_natural_lps=lps_or_natural),
                    system.c_ld_for_p_c(line),
                )
            )
            k_s3 = k_s3_from_internal_wiring(
                system.wiring,
                circuit_length_m=system.circuit_length_m,
                loop_area_m2=system.loop_area_m2,
            )
            p_m_all.append(
                p_m(
                    p_ms(k_s1, k_s2, k_s3),
                    p_spd_value=system.p_spd("S2", lps_or_natural_lps=lps_or_natural),
                )
            )
        n_p_c = n_d * _any_fails(p_c_all)
        n_p_m = n_m * _any_fails(p_m_all)

        # S3/S4: sum of rate x probability over the lines serving the zone (Clause 8.2).
        n_p_u = n_p_v = n_p_w = n_p_z = 0.0
        for line_id, systems in by_line.items():
            line, event = lines[line_id], events[line_id]
            c_ld, c_li, p_ld = line.factors()
            # Table B.13 gives one P_EB per LPL for power and telecommunication lines.
            p_eb = p_eb_from_table(
                line.bonding_spd_lpl,
                service_type="power",
                spd_installed=line.bonding_spd_lpl != "none",
            )
            rate = event.n_l + event.n_dj
            spd_s3 = max(s.p_spd("S3", lps_or_natural_lps=lps_or_natural) for s in systems)
            spd_s4 = max(s.p_spd("S4", lps_or_natural_lps=lps_or_natural) for s in systems)
            n_p_u += rate * p_u(person_am, p_eb, p_ld, 1.0, c_ld, r_t)
            n_p_v += rate * p_v(p_eb, p_ld, 1.0, c_ld, fire, provisions)
            n_p_w += rate * p_w(spd_s3, 1.0, p_ld, c_ld)
            n_p_z += event.n_i * p_z(spd_s4, 1.0, c_li)

        components = ZoneRiskComponents(
            r_at=n_d * p_at * p_p * l_t,
            r_ad=n_d * p_ad * p_p * l_d,
            r_b1=n_d * p_b_value * p_p * l_f1,
            r_c1=n_p_c * p_p * p_e * l_o1,
            r_m1=n_p_m * p_p * p_e * l_o1,
            r_u=n_p_u * p_p * l_t,
            r_v1=n_p_v * p_p * l_f1,
            r_w1=n_p_w * p_p * p_e * l_o1,
            r_z1=n_p_z * p_p * p_e * l_o1,
            r_b2=n_d * p_b_value * l_f2,
            r_c2=n_p_c * p_e * l_o2,
            r_m2=n_p_m * p_e * l_o2,
            r_v2=n_p_v * l_f2,
            r_w2=n_p_w * p_e * l_o2,
            r_z2=n_p_z * p_e * l_o2,
        )
        values: dict[str, float] = components.model_dump()
        risk_l2 = sum(value for name, value in values.items() if name.endswith("2"))
        risk_l1 = sum(value for name, value in values.items() if not name.endswith("2"))
        total = risk_l1 + risk_l2
        frequency = ZoneDamageFrequency(
            f_c=n_p_c * p_e, f_m=n_p_m * p_e, f_w=n_p_w * p_e, f_z=n_p_z * p_e
        )
        frequency_total = frequency.f_c + frequency.f_m + frequency.f_w + frequency.f_z
        exceeds = total > inp.tolerable_risk_rt
        return ZoneRiskResult(
            zone_id=zone.id,
            components=components,
            risk_l1=risk_l1,
            risk_l2=risk_l2,
            risk_total=total,
            risk_within_tolerable=(
                False
                if exceeds
                else None
                if (inp.surroundings_can_be_endangered and inp.surroundings is None)
                else True
            ),
            dominant_component=max(values, key=lambda name: values[name]) if total > 0.0 else None,
            frequency=frequency,
            frequency_total=frequency_total,
            frequency_within_tolerable=(
                None
                if zone.tolerable_frequency_ft is None
                else frequency_of_damage_is_tolerable(frequency_total, zone.tolerable_frequency_ft)
            ),
            p_b=p_b_value,
            equipment_exposure_p_e=p_e,
            p_tws=p_tws_zone,
            n_p_c=n_p_c,
            n_p_m=n_p_m,
            n_p_u=n_p_u,
            n_p_v=n_p_v,
            n_p_w=n_p_w,
            n_p_z=n_p_z,
        )
