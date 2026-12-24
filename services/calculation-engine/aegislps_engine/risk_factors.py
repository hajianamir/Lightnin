"""Shared IEC 62305-2:2024 risk factor lookups and formulas.

Provides the shared IEC 62305-2:2024 Annex B factor/equation implementation and
Annex C Table C.2 lookup used by both risk engines. Range-valued Table C.2 cells
use the configured upper-bound policy; blank source cells remain ``None``.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class LossValues:
    """Table C.2 loss values; ``None`` is reserved for an explicitly blank source cell."""

    l_t: float | None
    l_d: float | None
    l_f1: float
    l_f2: float
    l_o1: float
    l_o2: float

    @property
    def L_T(self) -> float | None:  # noqa: N802 - IEC notation retained for compatibility  # noqa: N802 - IEC 62305 notation retained for compatibility
        return self.l_t

    @property
    def L_D(self) -> float | None:  # noqa: N802 - IEC notation retained for compatibility
        return self.l_d

    @property
    def L_F1(self) -> float:  # noqa: N802 - IEC notation retained for compatibility
        return self.l_f1

    @property
    def L_F2(self) -> float:  # noqa: N802 - IEC notation retained for compatibility
        return self.l_f2

    @property
    def L_O1(self) -> float:  # noqa: N802 - IEC notation retained for compatibility
        return self.l_o1

    @property
    def L_O2(self) -> float:  # noqa: N802 - IEC notation retained for compatibility
        return self.l_o2

    def __getitem__(self, key: str) -> float | None:
        key_map = {
            "l_t": self.l_t,
            "L_T": self.l_t,
            "l_d": self.l_d,
            "L_D": self.l_d,
            "l_f1": self.l_f1,
            "L_F1": self.l_f1,
            "l_f2": self.l_f2,
            "L_F2": self.l_f2,
            "l_o1": self.l_o1,
            "L_O1": self.l_o1,
            "l_o2": self.l_o2,
            "L_O2": self.l_o2,
        }
        if key not in key_map:
            raise KeyError(key)
        return key_map[key]


# IEC 62305-2:2024 Table B.3 (p. 56) — Probability P_LPS
_UNPROTECTED_CLASSES = ("none", "unprotected")
_VALID_PROTECTION_VARIANTS = (
    "standard",
    "framework_natural_downconductor",
    "metal_roof_full_protection",
)
_TABLE_B3_STANDARD_P_LPS: dict[str, float] = {
    "IV": 0.2,  # IEC 62305-2:2024 Table B.3, row 2: Protected by LPS Class IV
    "III": 0.1,  # IEC 62305-2:2024 Table B.3, row 3: Protected by LPS Class III
    "II": 0.05,  # IEC 62305-2:2024 Table B.3, row 4: Protected by LPS Class II
    "I": 0.02,  # IEC 62305-2:2024 Table B.3, row 5: Protected by LPS Class I
}
_TABLE_B3_CLASS_I_VARIANTS: dict[str, float] = {
    # IEC 62305-2:2024 Table B.3, row 6: LPS I + continuous metal/RC framework as natural down-conductor
    "framework_natural_downconductor": 0.01,
    # IEC 62305-2:2024 Table B.3, row 7: LPS I + metal roof + complete roof air-termination + continuous framework
    "metal_roof_full_protection": 0.001,
}

# IEC 62305-2:2024 Table B.4 (p. 57) — Probability P_S
# IEC 62305-2:2024 Table B.1 — P_am for touch/step protection measures.
_TABLE_B1_P_AM: dict[str, float] = {
    "warning_notice": 1e-1,
    "insulation_of_exposed_parts": 1e-2,
    "meshed_earth_equipotentialization": 1e-2,
    "natural_lps": 1e-3,
    "access_restrictions": 0.0,
}

# IEC 62305-2:2024 Table B.2 — r_t by floor/soil surface.
_TABLE_B2_R_T: dict[str, float] = {
    "agricultural_concrete": 1e-2,
    "marble_ceramic": 1e-3,
    "gravel_moquette_carpet": 1e-4,
    "asphalt_linoleum_wood": 1e-5,
}

_TABLE_B4_P_S: dict[str, float] = {
    "wood_masonry": 1.0,  # IEC 62305-2:2024 Table B.4, row 1: Wood and masonry
    "continuous_rc_or_metal_framework": 0.5,  # IEC 62305-2:2024 Table B.4, row 2: Continuous RC or interconnected metal framework
}

# IEC 62305-2:2024 Table B.5 (p. 58) — Reduction factor r_p
_TABLE_B5_R_P: dict[str, float] = {
    "none": 1.0,  # IEC 62305-2:2024 Table B.5, row 1: No provisions (or if in doubt per NOTE)
    "passive_or_manual": 0.5,  # IEC 62305-2:2024 Table B.5, row 2: Extinguishers / manual extinguishing / manual alarm / hydrants / compartments / escape routes
    "automatic": 0.2,  # IEC 62305-2:2024 Table B.5, row 3: Fixed automatic extinguishing or protected automatic alarm (< 10 min)
}

# IEC 62305-2:2024 Table B.6 (p. 58) — Reduction factor r_f
_TABLE_B6_R_F: dict[str, float] = {
    "explosion_zone_0_20": 1.0,  # IEC 62305-2:2024 Table B.6, row 1: Explosion — Zones 0, 20 and solid explosive
    "explosion_zone_1_21": 1e-1,  # IEC 62305-2:2024 Table B.6, row 2: Explosion — Zones 1, 21
    "explosion_zone_2_22": 1e-3,  # IEC 62305-2:2024 Table B.6, row 3: Explosion — Zones 2, 22
    "fire_high": 1e-1,  # IEC 62305-2:2024 Table B.6, row 4: Fire — High
    "fire_ordinary": 1e-2,  # IEC 62305-2:2024 Table B.6, row 5: Fire — Ordinary
    "fire_low": 1e-3,  # IEC 62305-2:2024 Table B.6, row 6: Fire — Low
    "none": 0.0,  # IEC 62305-2:2024 Table B.6, row 7: Explosion or fire — None
}

# Exact legacy float mapping for fire_risk_rf -> Table B.6 level (zones 1/21 and 2/22 require explicit level)
_FIRE_RISK_FLOAT_MAP: tuple[tuple[float, str], ...] = (
    (1.0, "explosion_zone_0_20"),  # IEC 62305-2:2024 Table B.6, row 1
    (1e-1, "fire_high"),  # IEC 62305-2:2024 Table B.6, row 4
    (1e-2, "fire_ordinary"),  # IEC 62305-2:2024 Table B.6, row 5
    (1e-3, "fire_low"),  # IEC 62305-2:2024 Table B.6, row 6
    (0.0, "none"),  # IEC 62305-2:2024 Table B.6, row 7
)

# IEC 62305-2:2024 Table B.7 (p. 60) — Typical values of P_SPD (LV system)
# Keep the source categories exactly as Table B.7 presents them (S1–S4); no separate
# S1a/S1b behavioural distinction is inferred here beyond the table's own headers.
_VALID_SPD_SOURCES = ("S1", "S2", "S3", "S4")
_TABLE_B7_NO_SPD: float = (
    1.0  # IEC 62305-2:2024 Table B.7, row 1: No SPDs (all sources S1, S2, S3, S4)
)
_TABLE_B7_BY_SOURCE_AND_LPL: dict[str, dict[str, float]] = {
    "S1": {
        "IV": 0.05,  # IEC 62305-2:2024 Table B.7, row 2: LPL III–IV
        "III": 0.05,  # IEC 62305-2:2024 Table B.7, row 2: LPL III–IV
        "II": 0.02,  # IEC 62305-2:2024 Table B.7, row 3: LPL II
        "I": 0.01,  # IEC 62305-2:2024 Table B.7, row 4: LPL I
    },
    "S2": {
        "IV": 0.05,  # IEC 62305-2:2024 Table B.7, row 2: LPL III–IV, S2 (0.1 kA 8/20 µs)
        "III": 0.05,  # IEC 62305-2:2024 Table B.7, row 2: LPL III–IV, S2 (0.1 kA 8/20 µs)
        "II": 0.02,  # IEC 62305-2:2024 Table B.7, row 3: LPL II, S2 (0.15 kA 8/20 µs)
        "I": 0.01,  # IEC 62305-2:2024 Table B.7, row 4: LPL I, S2 (0.2 kA 8/20 µs)
    },
    "S3": {
        "IV": 0.05,  # IEC 62305-2:2024 Table B.7, row 2: LPL III–IV, S3 (5 kA 10/350 µs)
        "III": 0.05,  # IEC 62305-2:2024 Table B.7, row 2: LPL III–IV, S3 (5 kA 10/350 µs)
        "II": 0.02,  # IEC 62305-2:2024 Table B.7, row 3: LPL II, S3 (7.5 kA 10/350 µs)
        "I": 0.01,  # IEC 62305-2:2024 Table B.7, row 4: LPL I, S3 (10 kA 10/350 µs)
    },
    "S4": {
        "IV": 0.05,  # IEC 62305-2:2024 Table B.7, row 2: LPL III–IV, S4 (0.3 kA 8/20 µs)
        "III": 0.05,  # IEC 62305-2:2024 Table B.7, row 2: LPL III–IV, S4 (0.3 kA 8/20 µs)
        "II": 0.02,  # IEC 62305-2:2024 Table B.7, row 3: LPL II, S4 (0.45 kA 8/20 µs)
        "I": 0.01,  # IEC 62305-2:2024 Table B.7, row 4: LPL I, S4 (0.6 kA 8/20 µs)
    },
}
_TABLE_B7_BETTER_THAN_LPL_I_S2_S4: tuple[tuple[float, float], ...] = (
    (
        2.5,
        1e-4,
    ),  # IEC 62305-2:2024 Table B.7, row 5: Better than LPL I, 2.5 kA 8/20 µs (S4, S2 only)
    (
        3.75,
        5e-5,
    ),  # IEC 62305-2:2024 Table B.7, row 6: Better than LPL I, 3.75 kA 8/20 µs (S4, S2 only)
    (
        5.0,
        1e-5,
    ),  # IEC 62305-2:2024 Table B.7, row 7: Better than LPL I, 5 kA 8/20 µs (S4, S2 only)
)

# IEC 62305-2:2024 Table C.2, page 73 in the supplied copy.
# The table recommends the greatest value in each range as its default; this
# mapping uses that upper-bound policy. The L_T and L_D cells span all four
# category rows (rowspan="4" in docs/IEC_62305-2-2024.html), and Annex F uses those
# shared values for its low-loss zones (Tables F.7, F.16, F.17, F.30, F.31). The
# former low-row values were the adjacent L_F1/L_F2 range (D-033).
_TABLE_C2_UPPER_BOUND: dict[str, LossValues] = {
    "very_high": LossValues(
        l_t=1e-2,
        l_d=1e-1,
        l_f1=2e-1,
        l_f2=2e-1,
        l_o1=1e-2,
        l_o2=1e-2,
    ),
    "high": LossValues(
        l_t=1e-2,
        l_d=1e-1,
        l_f1=1e-1,
        l_f2=1e-1,
        l_o1=1e-3,
        l_o2=1e-3,
    ),
    "normal": LossValues(
        l_t=1e-2,
        l_d=1e-1,
        l_f1=5e-2,
        l_f2=5e-2,
        l_o1=5e-4,
        l_o2=5e-4,
    ),
    "low": LossValues(
        l_t=1e-2,
        l_d=1e-1,
        l_f1=2e-2,
        l_f2=2e-2,
        l_o1=1e-4,
        l_o2=1e-4,
    ),
}


def _require_present_float(name: str, value: float | None) -> float:
    """Narrow a previously checked optional input without weakening validation."""
    if value is None:
        raise ValueError(f"{name} is required for this calculation.")
    if isinstance(value, bool):
        raise ValueError(f"{name} must be numeric, not boolean.")
    return float(value)


def _validate_lps_class(lps_class: str | None) -> str | None:
    """Validate ``lps_class`` against Table B.3 / B.7 classes."""
    if lps_class is None:
        return None
    if not isinstance(lps_class, str):
        raise ValueError(f"Invalid lps_class type: {type(lps_class).__name__}")
    if lps_class in _UNPROTECTED_CLASSES or lps_class in _TABLE_B3_STANDARD_P_LPS:
        return lps_class
    raise ValueError(
        f"Unknown lps_class {lps_class!r}; expected one of 'I', 'II', 'III', 'IV', 'none', 'unprotected', or None."
    )


def p_lps(lps_class: str | None, protection_variant: str = "standard") -> float:
    """Return probability ``P_LPS`` per IEC 62305-2:2024 Table B.3 (p. 56)."""
    if (
        not isinstance(protection_variant, str)
        or protection_variant not in _VALID_PROTECTION_VARIANTS
    ):
        raise ValueError(
            f"Unknown protection_variant {protection_variant!r}; expected one of {_VALID_PROTECTION_VARIANTS}."
        )
    cls = _validate_lps_class(lps_class)

    if protection_variant != "standard":
        if cls != "I":
            raise ValueError(
                f"protection_variant {protection_variant!r} is valid only for lps_class='I', got {lps_class!r}."
            )
        return _TABLE_B3_CLASS_I_VARIANTS[protection_variant]

    if cls is None or cls in _UNPROTECTED_CLASSES:
        return 1.0  # IEC 62305-2:2024 Table B.3, row 1: Structure or exposed areas not protected
    return _TABLE_B3_STANDARD_P_LPS[cls]


def p_am_from_measures(measures: Sequence[str]) -> float:
    """Table B.1 P_am: product over the declared touch/step protection measures."""
    unknown = sorted(set(measures) - set(_TABLE_B1_P_AM))
    if unknown or len(measures) != len(set(measures)):
        raise ValueError(
            f"protection measures must be distinct Table B.1 identifiers from "
            f"{tuple(_TABLE_B1_P_AM)}; got {measures!r}."
        )
    return float(math.prod(_TABLE_B1_P_AM[measure] for measure in measures))


def r_t_from_surface(surface_type: str) -> float:
    """Table B.2 r_t for the declared floor/soil surface."""
    if surface_type not in _TABLE_B2_R_T:
        raise ValueError(
            f"Unknown Table B.2 surface_type {surface_type!r}; expected {tuple(_TABLE_B2_R_T)}."
        )
    return _TABLE_B2_R_T[surface_type]


def _s1_measures_effective(lps_class: str | None, measures: list[str]) -> bool:
    """Whether Table B.1/TWS measures may be credited for flashes to the structure.

    IEC 62305-2:2024 Table 2 footnote h and B.2 NOTE 2 require an LPS or a
    continuous metal/reinforced-concrete framework acting as a natural LPS.
    """
    classed = lps_class is not None and lps_class not in _UNPROTECTED_CLASSES
    return classed or "natural_lps" in measures


def p_ad_direct_exposure(
    *,
    lps_class: str | None,
    protection_variant: str = "standard",
    protection_measures: list[str] | None = None,
    has_tws: bool = False,
    tws_failure_to_warn_ratio: float | None = None,
    tws_probability_of_detection: float | None = None,
    tws_pod_lead_time_min: float | None = None,
    tws_complies_with_iec_62793: bool = False,
    tws_protective_actions_activated: bool = False,
    tws_lead_time_sufficient: bool = False,
) -> float:
    """Return ``P_AD`` for a person explicitly exposed on the structure.

    IEC 62305-2:2024 Annex B Eq. (B.3): ``P_AD = P_TWS * P_am * P_O * P_LPS``.
    This helper is only the probability product excluding ``P_O``; callers
    account for person exposure through the zone's ``P_P``/exposure data. It
    shares the validated TWS and Table B.1 inputs with the P_AT path but does
    not include the Table B.2 surface factor ``r_t``.
    """
    measures = [] if protection_measures is None else protection_measures
    # Reuse the P_AT validator for the shared TWS, measure, and protection-class
    # input contract; its numeric result is deliberately not used here because
    # P_AD has no surface-resistance factor.
    p_at_touch_step(
        lps_class=lps_class,
        protection_variant=protection_variant,
        protection_measures=measures,
        has_tws=has_tws,
        tws_failure_to_warn_ratio=tws_failure_to_warn_ratio,
        tws_probability_of_detection=tws_probability_of_detection,
        tws_pod_lead_time_min=tws_pod_lead_time_min,
        tws_complies_with_iec_62793=tws_complies_with_iec_62793,
        tws_protective_actions_activated=tws_protective_actions_activated,
        tws_lead_time_sufficient=tws_lead_time_sufficient,
    )

    p_lps_value = p_lps(lps_class, protection_variant)
    if not _s1_measures_effective(lps_class, measures):
        # Table 2 footnote h: no S1 credit for measures without an LPS (D-031).
        return float(p_lps_value)
    p_am_value = math.prod(_TABLE_B1_P_AM[measure] for measure in measures)
    p_tws_value = p_tws(
        has_tws=has_tws,
        failure_to_warn_ratio=tws_failure_to_warn_ratio,
        probability_of_detection=tws_probability_of_detection,
        lead_time_min=tws_pod_lead_time_min,
        complies_with_iec_62793=tws_complies_with_iec_62793,
        protective_actions_activated=tws_protective_actions_activated,
        lead_time_sufficient=tws_lead_time_sufficient,
    )
    return float(p_lps_value * p_am_value * p_tws_value)


def p_at_touch_step(
    *,
    lps_class: str | None,
    protection_variant: str = "standard",
    protection_measures: list[str] | None = None,
    surface_type: str = "agricultural_concrete",
    has_tws: bool = False,
    tws_failure_to_warn_ratio: float | None = None,
    tws_probability_of_detection: float | None = None,
    tws_pod_lead_time_min: float | None = None,
    tws_complies_with_iec_62793: bool = False,
    tws_protective_actions_activated: bool = False,
    tws_lead_time_sufficient: bool = False,
) -> float:
    """Return P_AT per IEC 62305-2:2024 Annex B Eq. (B.2).

    P_AT = P_LPS * P_am * r_t * P_TWS. TWS credit is applied only when the
    caller attests IEC 62793 compliance, activated applicable protective actions,
    sufficient lead time for those actions, and supplies complete manufacturer
    FTWR/POD/lead-time data. Without every condition, P_TWS remains 1 per
    IEC 62305-2:2024 Annex B.1 Notes 1–2.
    """
    measures = [] if protection_measures is None else protection_measures
    if not isinstance(measures, list) or any(not isinstance(item, str) for item in measures):
        raise ValueError("protection_measures must be a list of Table B.1 identifiers.")
    if len(measures) != len(set(measures)):
        raise ValueError("protection_measures must not contain duplicate identifiers.")
    unknown_measures = sorted(set(measures) - set(_TABLE_B1_P_AM))
    if unknown_measures:
        raise ValueError(
            f"Unknown Table B.1 touch/step protection measure(s): {unknown_measures}; "
            f"expected identifiers from {tuple(_TABLE_B1_P_AM)}."
        )
    if not isinstance(surface_type, str) or surface_type not in _TABLE_B2_R_T:
        raise ValueError(
            f"Unknown Table B.2 surface_type {surface_type!r}; "
            f"expected one of {tuple(_TABLE_B2_R_T)}."
        )
    if not isinstance(has_tws, bool):
        raise ValueError("has_tws must be a boolean.")
    tws_eligibility_attestations = (
        tws_complies_with_iec_62793,
        tws_protective_actions_activated,
        tws_lead_time_sufficient,
    )
    if any(not isinstance(value, bool) for value in tws_eligibility_attestations):
        raise ValueError("TWS applicability attestations must be booleans.")
    if any(tws_eligibility_attestations) and not has_tws:
        raise ValueError("TWS applicability cannot be attested when has_tws is false.")
    tws_credit_applicable = all(tws_eligibility_attestations)

    tws_inputs = (
        tws_failure_to_warn_ratio,
        tws_probability_of_detection,
        tws_pod_lead_time_min,
    )
    if any(value is not None for value in tws_inputs) and not all(
        value is not None for value in tws_inputs
    ):
        raise ValueError(
            "TWS FTWR, POD, and POD lead time must be provided together; otherwise P_TWS=1."
        )
    if all(value is not None for value in tws_inputs) and not has_tws:
        raise ValueError("TWS performance data cannot be supplied when has_tws is false.")
    if tws_credit_applicable and not all(value is not None for value in tws_inputs):
        raise ValueError(
            "Complete TWS FTWR, POD, and lead-time data are required to claim TWS credit."
        )

    p_lps_value = p_lps(lps_class, protection_variant)
    protection_is_effective = _s1_measures_effective(lps_class, measures)
    # IEC 62305-2:2024 Annex B.2 NOTE 2: Table B.1 measures do not reduce P_AT unless
    # an LPS or natural LPS framework is provided. r_t (Table B.2) describes the
    # existing floor/soil surface, not a measure, and always applies: Annex F
    # Tables F.8, F.21 and F.35 use it for structures without an LPS (D-030).
    p_am_value = (
        math.prod(_TABLE_B1_P_AM[measure] for measure in measures)
        if protection_is_effective
        else 1.0
    )
    r_t_value = _TABLE_B2_R_T[surface_type]

    p_tws_value = p_tws(
        has_tws=has_tws,
        failure_to_warn_ratio=tws_failure_to_warn_ratio,
        probability_of_detection=tws_probability_of_detection,
        lead_time_min=tws_pod_lead_time_min,
        complies_with_iec_62793=tws_complies_with_iec_62793,
        protective_actions_activated=tws_protective_actions_activated,
        lead_time_sufficient=tws_lead_time_sufficient,
    )
    if not protection_is_effective:
        p_tws_value = 1.0
    return float(p_lps_value * p_am_value * r_t_value * p_tws_value)


def p_at_touch_step_notes(
    *,
    lps_class: str | None,
    protection_measures: list[str],
    surface_type: str,
    surface_type_was_provided: bool,
    has_tws: bool,
    tws_failure_to_warn_ratio: float | None,
    tws_probability_of_detection: float | None,
    tws_pod_lead_time_min: float | None,
    tws_data_source: str | None,
    tws_complies_with_iec_62793: bool,
    tws_protective_actions_activated: bool,
    tws_lead_time_sufficient: bool,
) -> list[str]:
    """Build point-of-use disclosure notes for the P_AT inputs and defaults."""
    notes: list[str] = []
    if not protection_measures:
        notes.append("P_am=1.0: no Table B.1 touch/step protection measures were attested.")
    if not surface_type_was_provided:
        notes.append(
            f"Table B.2 surface_type omitted; assumed {surface_type!r} "
            f"(r_t={_TABLE_B2_R_T[surface_type]:g})."
        )
    if lps_class in _UNPROTECTED_CLASSES and "natural_lps" not in protection_measures:
        notes.append(
            "Annex B.2 NOTE 2: touch/step protection-measure credit is not applied "
            "without an LPS or natural LPS framework."
        )
    tws_data_complete = all(
        value is not None
        for value in (
            tws_failure_to_warn_ratio,
            tws_probability_of_detection,
            tws_pod_lead_time_min,
        )
    )
    tws_protection_framework_effective = (
        lps_class not in _UNPROTECTED_CLASSES or "natural_lps" in protection_measures
    )
    tws_credit_applicable = (
        tws_protection_framework_effective
        and has_tws
        and tws_data_complete
        and tws_complies_with_iec_62793
        and tws_protective_actions_activated
        and tws_lead_time_sufficient
    )
    if not tws_credit_applicable:
        reasons: list[str] = []
        if not tws_protection_framework_effective:
            reasons.append("Annex B.2 NOTE 2 eligibility requires an LPS or natural LPS")
        if not has_tws:
            reasons.append("no TWS was attested")
        if not tws_data_complete:
            reasons.append("complete FTWR/POD/lead-time data were not supplied")
        if has_tws and not tws_complies_with_iec_62793:
            reasons.append("IEC 62793 compliance was not attested")
        if has_tws and not tws_protective_actions_activated:
            reasons.append("TWS-activated protective actions were not attested")
        if has_tws and not tws_lead_time_sufficient:
            reasons.append("sufficient lead time for the actions was not attested")
        notes.append(
            "P_TWS=1.0; no TWS reduction credit was applied because "
            + "; ".join(reasons)
            + ". This follows IEC 62305-2:2024 Annex B.1 Notes 1–2."
        )
    else:
        ftwr = _require_present_float("tws_failure_to_warn_ratio", tws_failure_to_warn_ratio)
        pod = _require_present_float("tws_probability_of_detection", tws_probability_of_detection)
        lead_time = _require_present_float("tws_pod_lead_time_min", tws_pod_lead_time_min)
        notes.append(
            "P_TWS=max(FTWR, 1-POD) at "
            f"{lead_time:g} min = "
            f"{max(ftwr, 1.0 - pod):g}; "
            f"IEC 62793, activated-action, and sufficient-lead-time applicability were "
            f"user-attested. Source: {tws_data_source}; TWS details are not independently verified."
        )
    return notes


def p_s(structure_type: str = "wood_masonry") -> float:
    """Return probability ``P_S`` per IEC 62305-2:2024 Table B.4 (p. 57)."""
    if not isinstance(structure_type, str) or structure_type not in _TABLE_B4_P_S:
        raise ValueError(
            f"Unknown structure_type {structure_type!r}; expected one of {tuple(_TABLE_B4_P_S)}."
        )
    return _TABLE_B4_P_S[structure_type]


def r_p(provisions: str = "none") -> float:
    """Return fire-provision reduction factor ``r_p`` per IEC 62305-2:2024 Table B.5 (p. 58)."""
    if not isinstance(provisions, str) or provisions not in _TABLE_B5_R_P:
        raise ValueError(
            f"Unknown provisions {provisions!r}; expected one of {tuple(_TABLE_B5_R_P)}."
        )
    return _TABLE_B5_R_P[provisions]


def map_fire_risk_rf(fire_risk_rf: int | float) -> str:
    """Map numeric ``fire_risk_rf`` strictly to its IEC 62305-2:2024 Table B.6 level."""
    if isinstance(fire_risk_rf, bool) or not isinstance(fire_risk_rf, (int, float)):
        raise ValueError(f"fire_risk_rf must be a real number, got {fire_risk_rf!r}.")
    val = float(fire_risk_rf)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError(f"fire_risk_rf must be finite and non-negative, got {fire_risk_rf!r}.")
    for ref_val, level in _FIRE_RISK_FLOAT_MAP:
        if val == ref_val:
            return level
    raise ValueError(
        f"Unsupported fire_risk_rf={fire_risk_rf!r}; allowed Table B.6 float values are {{1, 1e-1, 1e-2, 1e-3, 0}} "
        "(explosion zones 1/21 and 2/22 require an explicit fire_risk_level)."
    )


def r_f(fire_risk_level: str | int | float) -> float:
    """Return fire/explosion reduction factor ``r_f`` per IEC 62305-2:2024 Table B.6 (p. 58)."""
    if isinstance(fire_risk_level, str):
        if fire_risk_level not in _TABLE_B6_R_F:
            raise ValueError(
                f"Unknown fire_risk_level {fire_risk_level!r}; expected one of {tuple(_TABLE_B6_R_F)}."
            )
        return _TABLE_B6_R_F[fire_risk_level]
    mapped_level = map_fire_risk_rf(fire_risk_level)
    return _TABLE_B6_R_F[mapped_level]


def p_b(
    lps_class: str | None,
    fire_risk_level: str | int | float,
    structure_type: str = "wood_masonry",
    protection_variant: str = "standard",
    provisions: str = "none",
) -> float:
    """Return physical-damage probability ``P_B = P_S * P_LPS * r_p * r_f`` per Eq. (B.4) (p. 57).

    Table B.4 NOTE 1: the tabulated ``P_S`` applies only without an LPS. With an LPS
    installed ``P_S = 1`` and the benefit is carried by ``P_LPS`` alone (D-029).
    """
    ps_val = p_s(structure_type)
    plps_val = p_lps(lps_class, protection_variant)
    if lps_class is not None and lps_class not in _UNPROTECTED_CLASSES:
        ps_val = 1.0
    rp_val = r_p(provisions)
    rf_val = r_f(fire_risk_level)
    return float(ps_val * plps_val * rp_val * rf_val)


def p_spd(
    lps_class: str | None,
    spd_present: bool,
    spd_coordinated: bool,
    source: str = "S1",
    enhanced_spd_current_ka: float | None = None,
) -> float:
    """Return internal-system failure probability ``P_SPD`` per IEC 62305-2:2024 Table B.7 (p. 60).

    ``source`` must be one of ``{"S1", "S2", "S3", "S4"}``, matching the source
    categories used by Table B.7. This function does not infer a separate S1a/S1b
    behaviour beyond the table's own column labels.
    """
    if not isinstance(source, str) or source not in _VALID_SPD_SOURCES:
        raise ValueError(
            f"Unknown SPD source {source!r}; expected one of {_VALID_SPD_SOURCES} "
            "(Table B.7 source categories are S1, S2, S3, and S4)."
        )
    if not isinstance(spd_present, bool) or not isinstance(spd_coordinated, bool):
        raise ValueError("spd_present and spd_coordinated must be booleans.")
    if not spd_present and spd_coordinated:
        raise ValueError("spd_coordinated cannot be True when spd_present is False.")

    cls = _validate_lps_class(lps_class)

    if enhanced_spd_current_ka is not None:
        if isinstance(enhanced_spd_current_ka, bool) or not isinstance(
            enhanced_spd_current_ka, (int, float)
        ):
            raise ValueError(
                f"enhanced_spd_current_ka must be numeric, got {enhanced_spd_current_ka!r}."
            )
        ka_val = float(enhanced_spd_current_ka)
        if not math.isfinite(ka_val) or ka_val <= 0.0:
            raise ValueError(
                f"enhanced_spd_current_ka must be finite and positive, got {enhanced_spd_current_ka!r}."
            )
        if not (spd_present and spd_coordinated) or cls != "I":
            raise ValueError(
                "Better-than-LPL-I SPD ratings require lps_class='I' with coordinated SPDs."
            )
        if source not in ("S2", "S4"):
            raise ValueError(
                f"Better-than-LPL-I Table B.7 rows are defined only for sources 'S2' and 'S4', got {source!r}."
            )
        for ref_ka, ref_pspd in _TABLE_B7_BETTER_THAN_LPL_I_S2_S4:
            if ka_val == ref_ka:
                return ref_pspd
        raise ValueError(
            f"Unsupported enhanced_spd_current_ka={enhanced_spd_current_ka!r}; allowed Table B.7 values are 2.5, 3.75, 5.0 kA."
        )

    if not spd_present or not spd_coordinated:
        return _TABLE_B7_NO_SPD
    if cls is None or cls in _UNPROTECTED_CLASSES:
        # IEC 62305-2:2024 Clause B.5 NOTE 1: coordinated SPD reduces P_C only in LPS-protected structures
        return _TABLE_B7_NO_SPD
    return _TABLE_B7_BY_SOURCE_AND_LPL[source][cls]


def p_spd_for_lpl(spd_lpl: str, source: str, *, lps_or_natural_lps: bool) -> float:
    """Tables B.7/B.8 P_SPD from the SPD system's own LPL.

    Both tables give the same P_SPD per LPL and source; only the required currents
    differ. NOTE 1 of each allows the SPD LPL to differ from the LPS class. For S1 the
    B.5 NOTE 1 condition (LPS or bonded natural LPS) is enforced.
    """
    if source not in _VALID_SPD_SOURCES:
        raise ValueError(f"Unknown SPD source {source!r}; expected one of {_VALID_SPD_SOURCES}.")
    if not isinstance(lps_or_natural_lps, bool):
        raise ValueError("lps_or_natural_lps must be a boolean.")
    if spd_lpl == "none" or (source == "S1" and not lps_or_natural_lps):
        return _TABLE_B7_NO_SPD
    if spd_lpl not in _TABLE_B7_BY_SOURCE_AND_LPL[source]:
        raise ValueError(f"Unknown SPD LPL {spd_lpl!r}; expected 'none', 'I', 'II', 'III' or 'IV'.")
    return _TABLE_B7_BY_SOURCE_AND_LPL[source][spd_lpl]


def table_b9_line_factors(
    line_type: str,
    *,
    shield_bonded_to_same_bar: bool | None = None,
    isolation_interface_surge_protected_or_tested: bool | None = None,
) -> tuple[float, float]:
    """Return ``(C_LD, C_LI)`` from IEC 62305-2:2024 Table B.9.

    ``line_type`` is one of ``aerial_unshielded``, ``buried_unshielded``,
    ``multi_grounded_neutral_power``, ``shielded_buried``, ``shielded_aerial``,
    ``lightning_protective_cable``, ``no_external_or_optical``, or
    ``isolating_interface``. Shielded lines require an explicit same-bar bonding
    boolean. For an isolating interface, the final boolean must attest that it is
    protected by an SPD or has demonstrated appropriate surge withstand; Table
    B.9 footnote a only permits C_LD=0 in that case. This table's C_LD values
    apply to shielded internal systems (Table B.9 NOTE 7).
    """
    valid_line_types = {
        "aerial_unshielded",
        "buried_unshielded",
        "multi_grounded_neutral_power",
        "shielded_buried",
        "shielded_aerial",
        "lightning_protective_cable",
        "no_external_or_optical",
        "isolating_interface",
    }
    if not isinstance(line_type, str) or line_type not in valid_line_types:
        raise ValueError(f"Unsupported Table B.9 line_type {line_type!r}.")
    if shield_bonded_to_same_bar is not None and not isinstance(shield_bonded_to_same_bar, bool):
        raise ValueError("shield_bonded_to_same_bar must be bool or None.")
    if isolation_interface_surge_protected_or_tested is not None and not isinstance(
        isolation_interface_surge_protected_or_tested, bool
    ):
        raise ValueError("isolation_interface_surge_protected_or_tested must be bool or None.")

    if line_type in {"shielded_buried", "shielded_aerial"}:
        if shield_bonded_to_same_bar is None:
            raise ValueError("Shielded line types require explicit same-bar bonding status.")
        if isolation_interface_surge_protected_or_tested is not None:
            raise ValueError("Isolating-interface status is inapplicable to a shielded line.")
        if shield_bonded_to_same_bar:
            return (1.0, 0.0)
        return (1.0, 0.3 if line_type == "shielded_buried" else 0.1)

    if line_type == "lightning_protective_cable":
        if shield_bonded_to_same_bar is not True:
            raise ValueError("Lightning-protective cable requires same-bar bonding per Table B.9.")
        if isolation_interface_surge_protected_or_tested is not None:
            raise ValueError("Isolating-interface status is inapplicable to this line type.")
        return (0.0, 0.0)

    if shield_bonded_to_same_bar is not None:
        raise ValueError("Same-bar shield bonding is inapplicable to this Table B.9 line type.")

    if line_type == "isolating_interface":
        if isolation_interface_surge_protected_or_tested is None:
            raise ValueError(
                "Isolating interface requires explicit surge-protection/withstand status."
            )
        return (0.0, 0.0) if isolation_interface_surge_protected_or_tested else (1.0, 0.0)

    if isolation_interface_surge_protected_or_tested is not None:
        raise ValueError("Isolating-interface status is inapplicable to this Table B.9 line type.")

    if line_type == "multi_grounded_neutral_power":
        return (1.0, 0.2)
    if line_type in {"no_external_or_optical"}:
        return (0.0, 0.0)
    return (1.0, 1.0)


def loss(category: str) -> LossValues:
    """Return Table C.2 values, using its recommended upper default for ranges.

    Blank L_T/L_D cells are represented as None and propagate as not calculable;
    they are never inferred from another category or silently changed to zero.
    """
    if not isinstance(category, str) or category not in _TABLE_C2_UPPER_BOUND:
        raise ValueError(
            f"Unknown or missing loss category {category!r}; expected one of {tuple(_TABLE_C2_UPPER_BOUND)}."
        )
    return _TABLE_C2_UPPER_BOUND[category]


# IEC 62305-2:2024 Annex B equations and line tables not previously exposed by
# the shared factor module. These helpers are intentionally pure: they evaluate
# factors only from explicit inputs and do not infer system/site properties.
_TABLE_B11_B12_UW_KV = (
    0.35,
    0.5,
    1.0,
    1.5,
    2.5,
    4.0,
    6.0,
    12.0,
    16.0,
    20.0,
    40.0,
    60.0,
    75.0,
    95.0,
)
_TABLE_B11_B12_P_LD: dict[str, tuple[float, ...]] = {
    "unbonded_or_unshielded": (1.0,) * 14,
    "screen_5_to_20": (
        1.0,
        1.0,
        1.0,
        1.0,
        0.95,
        0.9,
        0.8,
        0.4,
        0.3,
        0.15,
        0.03,
        0.01,
        0.007,
        0.005,
    ),
    "screen_1_to_5": (
        1.0,
        1.0,
        0.9,
        0.8,
        0.6,
        0.3,
        0.1,
        0.02,
        0.01,
        0.007,
        0.0015,
        0.001,
        0.0004,
        0.0002,
    ),
    "screen_le_1": (
        1.0,
        0.85,
        0.6,
        0.4,
        0.2,
        0.04,
        0.02,
        0.005,
        0.002,
        0.0015,
        0.0004,
        0.00015,
        0.0001,
        0.00007,
    ),
}


def _annex_b_probability(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a numeric probability in [0, 1].")
    result = float(value)
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError(f"{name} must be a finite probability in [0, 1].")
    return result


def p_spd_from_failure_probabilities(p_q: float, p_up: float) -> float:
    """Equation (B.1): combine charge and residual-voltage SPD failure modes."""
    q = _annex_b_probability("p_q", p_q)
    up = _annex_b_probability("p_up", p_up)
    return float(1.0 - (1.0 - q) * (1.0 - up))


def p_c(p_spd_value: float, c_ld: float) -> float:
    """Equation (B.5): direct-structure internal-system failure probability."""
    return float(_annex_b_probability("p_spd", p_spd_value) * _annex_b_probability("c_ld", c_ld))


def p_ms(k_s1: float, k_s2: float, k_s3: float) -> float:
    """Equation (B.7): shielding/wiring probability for nearby-flash coupling."""
    factors = [
        _annex_b_probability(n, v) for n, v in (("k_s1", k_s1), ("k_s2", k_s2), ("k_s3", k_s3))
    ]
    return float(math.prod(factors) ** 2)


def p_m(
    p_ms_value: float, *, p_spd_value: float | None = None, equipment_withstands: bool = True
) -> float:
    """Equation (B.6), including the explicit non-conforming-equipment rule."""
    if not isinstance(equipment_withstands, bool):
        raise ValueError("equipment_withstands must be a boolean attestation.")
    if not equipment_withstands:
        return 1.0
    pms = _annex_b_probability("p_ms", p_ms_value)
    if p_spd_value is None:
        return pms
    return float(pms * _annex_b_probability("p_spd", p_spd_value))


def p_u(
    p_am: float, p_eb: float, p_ld: float, p_tws: float, c_ld: float, r_t_value: float
) -> float:
    """Equation (B.10): line-strike touch-voltage probability."""
    return float(
        math.prod(
            _annex_b_probability(name, value)
            for name, value in (
                ("p_am", p_am),
                ("p_eb", p_eb),
                ("p_ld", p_ld),
                ("p_tws", p_tws),
                ("c_ld", c_ld),
                ("r_t", r_t_value),
            )
        )
    )


def p_v(
    p_eb: float, p_ld: float, p_tws: float, c_ld: float, r_f_value: float, r_p_value: float
) -> float:
    """Equation (B.11): line-strike physical-damage probability."""
    return float(
        math.prod(
            _annex_b_probability(name, value)
            for name, value in (
                ("p_eb", p_eb),
                ("p_ld", p_ld),
                ("p_tws", p_tws),
                ("c_ld", c_ld),
                ("r_f", r_f_value),
                ("r_p", r_p_value),
            )
        )
    )


def p_w(p_spd_value: float, p_tws: float, p_ld: float, c_ld: float) -> float:
    """Equation (B.12): line-strike internal-system failure probability."""
    return float(
        math.prod(
            _annex_b_probability(name, value)
            for name, value in (
                ("p_spd", p_spd_value),
                ("p_tws", p_tws),
                ("p_ld", p_ld),
                ("c_ld", c_ld),
            )
        )
    )


def p_z(p_spd_value: float, p_tws: float, c_li: float) -> float:
    """Equation (B.13): near-line internal-system failure probability."""
    return float(
        math.prod(
            _annex_b_probability(name, value)
            for name, value in (("p_spd", p_spd_value), ("p_tws", p_tws), ("c_li", c_li))
        )
    )


def p_person_exposure(hours_per_year: float, *, p_tws: float = 1.0) -> float:
    """Equation (B.14): annual probability of a person's presence in a zone."""
    hours = _require_present_float("hours_per_year", hours_per_year)
    if isinstance(hours_per_year, bool) or not math.isfinite(hours) or not 0.0 <= hours <= 8760.0:
        raise ValueError("hours_per_year must be finite and in [0, 8760].")
    return float((hours / 8760.0) * _annex_b_probability("p_tws", p_tws))


def p_equipment_exposure(
    hours_per_year: float, *, explosive_atmosphere_presence_factor: float | None = None
) -> float:
    """Equation (B.15), including the explosive-zone adjustment when supplied."""
    hours = _require_present_float("hours_per_year", hours_per_year)
    if isinstance(hours_per_year, bool) or not math.isfinite(hours) or not 0.0 <= hours <= 8760.0:
        raise ValueError("hours_per_year must be finite and in [0, 8760].")
    value = hours / 8760.0
    if explosive_atmosphere_presence_factor is not None:
        value *= _annex_b_probability(
            "explosive_atmosphere_presence_factor", explosive_atmosphere_presence_factor
        )
    return float(value)


def k_s1_or_k_s2_from_mesh_width(
    mesh_width_m: float, *, meshed_bonding_network: bool = False
) -> float:
    """Equations (B.8)/(B.9): mesh-width factor with optional bonded-network credit."""
    width = _require_present_float("mesh_width_m", mesh_width_m)
    if isinstance(mesh_width_m, bool) or not math.isfinite(width) or width <= 0.0:
        raise ValueError("mesh_width_m must be finite and > 0.")
    if not isinstance(meshed_bonding_network, bool):
        raise ValueError("meshed_bonding_network must be a boolean attestation.")
    result = min(1.0, 0.12 * width)
    return result * 0.5 if meshed_bonding_network else result


def k_s3_from_internal_wiring(
    wiring_class: str, *, circuit_length_m: float, loop_area_m2: float | None = None
) -> float:
    """Table B.10/NOTE 4 K_S3 from a declared wiring arrangement and geometry.

    Table B.10 values refer to 100 m circuits (footnote a) and scale with length
    (NOTE 4: K_S3 = w * l / 50), limited to 1.
    A supplied ``loop_area_m2`` is the NOTE 4 area ``S = w * l``, which already
    contains the length, so ``K_S3 = S / 50`` is not scaled again (D-032).
    """
    values = {
        "unshielded_uncontrolled_loops": 1.0,
        "same_conduit_or_small_building_25m2": 0.5,
        "same_conduit_0_1m_or_10m2": 0.2,
        "same_cable_or_0_5m2": 0.01,
        "bonded_shield_or_metal_conduit": 0.0001,
    }
    if not isinstance(wiring_class, str) or wiring_class not in values:
        raise ValueError(f"Unsupported Table B.10 wiring_class {wiring_class!r}.")
    length = _require_present_float("circuit_length_m", circuit_length_m)
    if isinstance(circuit_length_m, bool) or not math.isfinite(length) or length <= 0.0:
        raise ValueError("circuit_length_m must be finite and > 0.")
    if loop_area_m2 is not None:
        area = _require_present_float("loop_area_m2", loop_area_m2)
        if isinstance(loop_area_m2, bool) or not math.isfinite(area) or area < 0.0:
            raise ValueError("loop_area_m2 must be finite and >= 0.")
        return float(min(1.0, area / 50.0))
    return float(min(1.0, values[wiring_class] * length / 100.0))


def p_ld_from_table(
    equipment_uw_kv: float,
    *,
    shield_bonded_to_same_bar: bool,
    shield_resistance_ohm_per_km: float | None = None,
) -> float:
    """Table B.11/B.12 lookup; no interpolation beyond published U_w values."""
    uw = _require_present_float("equipment_uw_kv", equipment_uw_kv)
    if isinstance(equipment_uw_kv, bool) or not math.isfinite(uw) or uw <= 0.0:
        raise ValueError("equipment_uw_kv must be finite and > 0.")
    if not isinstance(shield_bonded_to_same_bar, bool):
        raise ValueError("shield_bonded_to_same_bar must be an explicit boolean.")
    if not shield_bonded_to_same_bar:
        if shield_resistance_ohm_per_km is not None:
            raise ValueError(
                "Shield resistance is inapplicable when the shield is not bonded at entrance."
            )
        return 1.0
    if shield_resistance_ohm_per_km is None:
        raise ValueError("A bonded shield requires measured shield_resistance_ohm_per_km.")
    resistance = _require_present_float(
        "shield_resistance_ohm_per_km", shield_resistance_ohm_per_km
    )
    if (
        isinstance(shield_resistance_ohm_per_km, bool)
        or not math.isfinite(resistance)
        or resistance <= 0.0
    ):
        raise ValueError("shield_resistance_ohm_per_km must be finite and > 0.")
    uw_index = next((i for i, value in enumerate(_TABLE_B11_B12_UW_KV) if value == uw), None)
    if uw_index is None:
        raise ValueError(
            f"U_w={uw:g} kV is not an exact Table B.11/B.12 column; interpolation is not specified."
        )
    band = (
        "screen_le_1"
        if resistance <= 1.0
        else "screen_1_to_5"
        if resistance <= 5.0
        else "screen_5_to_20"
        if resistance <= 20.0
        else None
    )
    if band is None:
        raise ValueError("Table B.11/B.12 provide no shield-resistance row for R_s > 20 ohm/km.")
    return _TABLE_B11_B12_P_LD[band][uw_index]


def p_eb_from_table(lps_class: str, *, service_type: str, spd_installed: bool) -> float:
    """Table B.13 equipotential-bonding probability for incoming-line S3 events."""
    if not isinstance(spd_installed, bool):
        raise ValueError("spd_installed must be a boolean.")
    if not spd_installed:
        return 1.0
    if lps_class not in ("I", "II", "III", "IV"):
        raise ValueError("Table B.13 requires an explicit LPS class I-IV when an SPD is installed.")
    if service_type not in ("power", "telecommunication"):
        raise ValueError("service_type must be 'power' or 'telecommunication'.")
    values = {"I": 0.01, "II": 0.02, "III": 0.05, "IV": 0.05}
    return values[lps_class]


def p_tws(
    *,
    has_tws: bool,
    failure_to_warn_ratio: float | None = None,
    probability_of_detection: float | None = None,
    lead_time_min: float | None = None,
    complies_with_iec_62793: bool = False,
    protective_actions_activated: bool = False,
    lead_time_sufficient: bool = False,
) -> float:
    """Annex B.1 TWS miss probability, usable by all component equations.

    TWS credit is returned only when compliance, activated protective actions,
    sufficient lead time, and all manufacturer performance values are attested.
    Otherwise the standard's no-credit value is 1.0.
    """
    if not isinstance(has_tws, bool) or any(
        not isinstance(value, bool)
        for value in (complies_with_iec_62793, protective_actions_activated, lead_time_sufficient)
    ):
        raise ValueError("TWS applicability inputs must be booleans.")
    supplied = (failure_to_warn_ratio, probability_of_detection, lead_time_min)
    if not has_tws and any(value is not None for value in supplied):
        raise ValueError("TWS performance data cannot be supplied when has_tws is false.")
    if (
        any((complies_with_iec_62793, protective_actions_activated, lead_time_sufficient))
        and not has_tws
    ):
        raise ValueError("TWS applicability cannot be attested when has_tws is false.")
    if any(value is not None for value in supplied) and not all(
        value is not None for value in supplied
    ):
        raise ValueError("TWS FTWR, POD, and lead time must be provided together.")
    eligible = all((complies_with_iec_62793, protective_actions_activated, lead_time_sufficient))
    if eligible and not all(value is not None for value in supplied):
        raise ValueError("Eligible TWS credit requires FTWR, POD, and lead-time performance data.")
    ftwr = (
        None
        if failure_to_warn_ratio is None
        else _annex_b_probability("failure_to_warn_ratio", failure_to_warn_ratio)
    )
    pod = (
        None
        if probability_of_detection is None
        else _annex_b_probability("probability_of_detection", probability_of_detection)
    )
    if lead_time_min is not None:
        lead = _require_present_float("lead_time_min", lead_time_min)
        if isinstance(lead_time_min, bool) or not math.isfinite(lead) or lead <= 0.0:
            raise ValueError("lead_time_min must be finite and > 0.")
    if not eligible or not has_tws:
        return 1.0
    if ftwr is None or pod is None:
        raise ValueError("Eligible TWS credit requires non-null FTWR and POD values.")
    return max(ftwr, 1.0 - pod)


def _annex_b_event_rate(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative event rate.")
    result = float(value)
    if not math.isfinite(result) or result < 0.0:
        raise ValueError(f"{name} must be a finite non-negative event rate.")
    return result


def calculate_r1_table3_components(
    *,
    n_d: float,
    p_at: float | None,
    p_ad: float | None,
    p_b: float,
    p_c: float | None,
    p_p: float,
    p_e: float | None,
    l_at: float | None,
    l_ad: float | None,
    l_b1: float,
    l_c1: float | None,
    n_m: float | None = None,
    p_m: float | None = None,
    l_m1: float | None = None,
    n_l_plus_n_dj: float | None = None,
    p_u: float | None = None,
    l_ut: float | None = None,
    p_v: float | None = None,
    l_v1: float | None = None,
    p_w: float | None = None,
    l_w1: float | None = None,
    n_i: float | None = None,
    p_z: float | None = None,
    l_z1: float | None = None,
    p_p_direct: float | None = None,
) -> dict[str, float | None]:
    """Apply Table 3's L1 R1 equations to explicit rates, factors, and losses.

    Missing inputs propagate per component as ``None``; this function never
    treats an absent rate, probability, exposure, or zone loss as zero. The
    caller supplies zone-specific P_P/P_e/loss values and the event/probability
    terms calculated by the Annex A/B helpers.
    """
    nd = _annex_b_event_rate("n_d", n_d)
    pp = _annex_b_probability("p_p", p_p)
    pp_direct = None if p_p_direct is None else _annex_b_probability("p_p_direct", p_p_direct)

    def term(rate: float | None, *factors: float | None, names: tuple[str, ...]) -> float | None:
        if rate is None or any(value is None for value in factors):
            return None
        rate_value = _annex_b_event_rate("event_rate", rate)
        factor_values = [
            _annex_b_probability(name, value) for name, value in zip(names, factors, strict=True)
        ]
        return float(rate_value * math.prod(factor_values))

    return {
        "r_at": term(nd, p_at, pp, l_at, names=("p_at", "p_p", "l_at")),
        "r_ad": term(nd, p_ad, pp_direct, l_ad, names=("p_ad", "p_p_direct", "l_ad")),
        "r_b1": term(nd, p_b, pp, l_b1, names=("p_b", "p_p", "l_b1")),
        "r_c1": term(nd, p_c, pp, p_e, l_c1, names=("p_c", "p_p", "p_e", "l_c1")),
        "r_m1": term(n_m, p_m, pp, p_e, l_m1, names=("p_m", "p_p", "p_e", "l_m1")),
        "r_u": term(n_l_plus_n_dj, p_u, pp, l_ut, names=("p_u", "p_p", "l_ut")),
        "r_v1": term(n_l_plus_n_dj, p_v, pp, l_v1, names=("p_v", "p_p", "l_v1")),
        "r_w1": term(n_l_plus_n_dj, p_w, pp, p_e, l_w1, names=("p_w", "p_p", "p_e", "l_w1")),
        "r_z1": term(n_i, p_z, pp, p_e, l_z1, names=("p_z", "p_p", "p_e", "l_z1")),
    }
