"""Shared IEC 62305-2:2024 risk factor lookups and formulas.

Implements Annex B (Tables B.3, B.4, B.5, B.6, B.7 and Eq. B.4) and Annex C
(Table C.2 upper-bound default loss fractions) as the single source of truth
for ``risk.py`` and ``comprehensive_risk.py``.
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class LossValues:
    """Upper-bound typical mean loss values from IEC 62305-2:2024 Table C.2 (p. 73)."""

    l_t: float
    l_d: float
    l_f1: float
    l_f2: float
    l_o1: float
    l_o2: float

    @property
    def L_T(self) -> float:  # noqa: N802 - IEC notation retained for compatibility  # noqa: N802 - IEC 62305 notation retained for compatibility
        return self.l_t

    @property
    def L_D(self) -> float:  # noqa: N802 - IEC notation retained for compatibility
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

    def __getitem__(self, key: str) -> float:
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
_FIRE_RISK_FLOAT_MAP: tuple[tuple[float, str], Ellipsis] = (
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
_TABLE_B7_BETTER_THAN_LPL_I_S2_S4: tuple[tuple[float, float], Ellipsis] = (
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

# IEC 62305-2:2024 Table C.2 (p. 73) — Typical mean loss values.
# Policy: upper bound of each range, per Clause C.2 text ("The highest values
# for losses given in Table C.2 are recommended as default values").
#
# D-019 (re-pin of the bundled OCR, docs/62305-2-2024.md L3365-3385):
#   * Column order follows the table header L_T, L_D, L_F1, L_F2, L_O1, L_O2,
#     so the FIRST TWO value groups on each row's text line are L_T and L_D.
#   * High-confidence corrections applied (legible OCR cells):
#       row 1 (very high): L_D = 10^-2 (single value; pre-fix code had 10^-1
#         claiming a range the OCR does not show)
#       row 2 (high):      L_T = 10^-2 – 10^-1 -> upper 10^-1 (pre-fix code
#         had a single 10^-2, which was NON-CONSERVATIVE)
#       row 4 (low):       L_T = L_D = 2×10^-3 (pre-fix code had 10^-2 / 10^-1)
#   * BLOCKED cells (D-019): row 3 L_T/L_D are absent from the OCR body, and
#     the L_F1/L_F2/L_O1/L_O2 cells interleave across wrapped lines such that
#     their assignment cannot be proven from the bundled text. Those cells KEEP
#     their pre-existing values, now flagged "OCR NOT RE-PINNED" below, and must
#     be re-verified against a licensed copy before release.
_TABLE_C2_UPPER_BOUND: dict[str, LossValues] = {
    # IEC 62305-2:2024 Table C.2, row 1 (footnote a): Very high loss or highly critical structures/risk zones
    "very_high": LossValues(
        l_t=1e-2,  # RE-PINNED (D-019): L_T = 10^-2
        l_d=1e-2,  # RE-PINNED (D-019): L_D = 10^-2 (single value; was 10^-1)
        l_f1=2e-1,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-2 – 2×10^-1 upper bound
        l_f2=2e-1,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-2 – 2×10^-1 upper bound
        l_o1=1e-2,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-3 – 10^-2 upper bound
        l_o2=1e-2,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-3 – 10^-2 upper bound
    ),
    # IEC 62305-2:2024 Table C.2, row 2 (footnote b): High loss or critical structures/risk zones
    "high": LossValues(
        l_t=1e-1,  # RE-PINNED (D-019): L_T = 10^-2 – 10^-1, upper bound (was 10^-2)
        l_d=1e-1,  # RE-PINNED (D-019): L_D = 10^-2 – 10^-1, upper bound
        l_f1=1e-1,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-2 – 10^-1 upper bound
        l_f2=1e-1,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-2 – 10^-1 upper bound
        l_o1=1e-3,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-4 – 10^-3 upper bound
        l_o2=1e-3,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-4 – 10^-3 upper bound
    ),
    # IEC 62305-2:2024 Table C.2, row 3 (footnote c): Normal loss structures/risk zones
    "normal": LossValues(
        l_t=1e-2,  # OCR NOT RE-PINNED (D-019 BLOCKED): row 3 L_T missing from OCR body
        l_d=1e-1,  # OCR NOT RE-PINNED (D-019 BLOCKED): row 3 L_D missing from OCR body
        l_f1=5e-2,  # OCR NOT RE-PINNED (D-019): pre-existing 5×10^-3 – 5×10^-2 upper bound
        l_f2=5e-2,  # OCR NOT RE-PINNED (D-019): pre-existing 5×10^-3 – 5×10^-2 upper bound
        l_o1=5e-4,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-5 – 5×10^-4 upper bound (footnote e)
        l_o2=5e-4,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-5 – 5×10^-4 upper bound (footnote e)
    ),
    # IEC 62305-2:2024 Table C.2, row 4 (footnote d): Low-loss structures/risk zones
    "low": LossValues(
        l_t=2e-3,  # RE-PINNED (D-019): L_T = 2×10^-3 (was 10^-2)
        l_d=2e-3,  # RE-PINNED (D-019): L_D = 2×10^-3 (was 10^-1)
        l_f1=2e-2,  # OCR NOT RE-PINNED (D-019): pre-existing 2×10^-3 – 2×10^-2 upper bound
        l_f2=2e-2,  # OCR NOT RE-PINNED (D-019): pre-existing 2×10^-3 – 2×10^-2 upper bound
        l_o1=1e-4,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-5 – 10^-4 upper bound (footnote e)
        l_o2=1e-4,  # OCR NOT RE-PINNED (D-019): pre-existing 10^-5 – 10^-4 upper bound (footnote e)
    ),
}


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
    protection_is_effective = lps_class not in _UNPROTECTED_CLASSES or "natural_lps" in measures
    if protection_is_effective:
        p_am_value = math.prod(_TABLE_B1_P_AM[measure] for measure in measures)
        r_t_value = _TABLE_B2_R_T[surface_type]
    else:
        # IEC 62305-2:2024 Annex B.2 NOTE 2: the measures do not reduce P_AT
        # unless an LPS or natural LPS framework is provided.
        p_am_value = 1.0
        r_t_value = 1.0

    p_tws_value = 1.0
    if has_tws and all(value is not None for value in tws_inputs):
        ftwr = tws_failure_to_warn_ratio
        pod = tws_probability_of_detection
        lead_time = tws_pod_lead_time_min
        if isinstance(ftwr, bool) or not math.isfinite(ftwr) or ftwr < 0.0 or ftwr > 1.0:
            raise ValueError("tws_failure_to_warn_ratio must be finite and in [0, 1].")
        if isinstance(pod, bool) or not math.isfinite(pod) or pod < 0.0 or pod > 1.0:
            raise ValueError("tws_probability_of_detection must be finite and in [0, 1].")
        if isinstance(lead_time, bool) or not math.isfinite(lead_time) or lead_time <= 0.0:
            raise ValueError("tws_pod_lead_time_min must be finite and > 0.")
        if tws_credit_applicable:
            p_tws_value = max(ftwr, 1.0 - pod)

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
        notes.append(
            "P_TWS=max(FTWR, 1-POD) at "
            f"{tws_pod_lead_time_min:g} min = "
            f"{max(tws_failure_to_warn_ratio, 1.0 - tws_probability_of_detection):g}; "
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
    """Return physical-damage probability ``P_B = P_S * P_LPS * r_p * r_f`` per Eq. (B.4) (p. 57)."""
    ps_val = p_s(structure_type)
    plps_val = p_lps(lps_class, protection_variant)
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
    """Return upper-bound loss fractions from IEC 62305-2:2024 Table C.2 (p. 73).

    D-019 disclosure: several Table C.2 cells (row 3 L_T/L_D and all L_F/L_O
    columns) could not be re-pinned from the bundled OCR text; those cells keep
    pre-existing values flagged "OCR NOT RE-PINNED" in ``_TABLE_C2_UPPER_BOUND``
    and require verification against a licensed copy before release.
    """
    if not isinstance(category, str) or category not in _TABLE_C2_UPPER_BOUND:
        raise ValueError(
            f"Unknown or missing loss category {category!r}; expected one of {tuple(_TABLE_C2_UPPER_BOUND)}."
        )
    return _TABLE_C2_UPPER_BOUND[category]
