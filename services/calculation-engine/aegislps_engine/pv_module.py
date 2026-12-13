import math
from typing import Any

from aegislps_standards.repository import StandardsRepository
from pydantic import BaseModel, ConfigDict, Field, field_validator

STANDARD_KEY = "IEC 62305-3:2024"
_VALID_LPS_CLASSES = ("I", "II", "III", "IV")
_VALID_INSULATION_MEDIA = ("air", "solid", "insulating_standoff")

_STANDARDS_REPO: StandardsRepository | None = None


def _get_standards_repo() -> StandardsRepository:
    global _STANDARDS_REPO
    if _STANDARDS_REPO is None:
        _STANDARDS_REPO = StandardsRepository()
    return _STANDARDS_REPO


def _check_finite_float(name: str, v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"{name} must be a finite number, not bool; got {v!r}.")
    val = float(v)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite, got {v!r}.")
    return val


def _check_positive_finite_float(name: str, v: Any) -> float:
    val = _check_finite_float(name, v)
    if val <= 0.0:
        raise ValueError(f"{name} must be > 0, got {v!r}.")
    return val


def _check_nonnegative_finite_float(name: str, v: Any) -> float:
    val = _check_finite_float(name, v)
    if val < 0.0:
        raise ValueError(f"{name} must be >= 0, got {v!r}.")
    return val


class PVArraySpecification(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    id: str = "pv-array-1"
    tilt_angle_deg: float
    panel_count: int
    array_length_m: float
    array_width_m: float
    metallic_frame_bonded: bool = True
    separation_to_lps_m: float
    lps_class: str
    down_conductor_length_l_m: float
    insulation_medium: str  # validated against StandardsRepository km keys
    # Optional number of down conductors. When supplied, kc is resolved per IEC 62305-3:2024
    # Table 13 (n=1 -> 1.0, n=2 -> 0.66, n>=3 -> 0.44). When omitted, kc falls back to 1.0
    # (Table 13 fallback) and the result carries an explicit warning: 1.0 is the most
    # conservative Table 13 value, because kc scales the required separation distance.
    down_conductor_count: int | None = None

    @field_validator("tilt_angle_deg", mode="before")
    @classmethod
    def _validate_tilt(cls, v: Any) -> float:
        val = _check_finite_float("tilt_angle_deg", v)
        if val < 0.0 or val > 90.0:
            raise ValueError(f"tilt_angle_deg must satisfy 0 <= tilt_angle_deg <= 90, got {v!r}.")
        return val

    @field_validator("panel_count", mode="before")
    @classmethod
    def _validate_panel_count(cls, v: Any) -> int:
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError(f"panel_count must be a strict int >= 1, not bool; got {v!r}.")
        if v < 1:
            raise ValueError(f"panel_count must be >= 1, got {v!r}.")
        return v

    @field_validator("array_length_m", "array_width_m", "down_conductor_length_l_m", mode="before")
    @classmethod
    def _validate_positive_lengths(cls, v: Any, info) -> float:
        return _check_positive_finite_float(info.field_name, v)

    @field_validator("separation_to_lps_m", mode="before")
    @classmethod
    def _validate_separation(cls, v: Any) -> float:
        return _check_nonnegative_finite_float("separation_to_lps_m", v)

    @field_validator("metallic_frame_bonded", mode="before")
    @classmethod
    def _validate_bonded_bool(cls, v: Any) -> bool:
        if not isinstance(v, bool):
            raise ValueError(f"metallic_frame_bonded must be a strict boolean, got {v!r}.")
        return v

    @field_validator("down_conductor_count", mode="before")
    @classmethod
    def _validate_down_conductor_count(cls, v: Any) -> Any:
        if v is None:
            return v
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError(f"down_conductor_count must be a strict int >= 1 or None, got {v!r}.")
        if v < 1:
            raise ValueError(f"down_conductor_count must be >= 1, got {v!r}.")
        return v

    @field_validator("lps_class", mode="before")
    @classmethod
    def _validate_lps_class(cls, v: Any) -> str:
        if not isinstance(v, str) or v not in _VALID_LPS_CLASSES:
            raise ValueError(f"Unknown LPS class {v!r}; expected one of {_VALID_LPS_CLASSES}.")
        return v

    @field_validator("insulation_medium", mode="before")
    @classmethod
    def _validate_insulation_medium(cls, v: Any) -> str:
        if not isinstance(v, str) or v not in _VALID_INSULATION_MEDIA:
            raise ValueError(
                f"Unknown insulation_medium {v!r}; expected one of {_VALID_INSULATION_MEDIA}."
            )
        param = _get_standards_repo().get_parameter(STANDARD_KEY, f"km_{v}")
        if param is None:
            raise ValueError(
                f"Missing km parameter 'km_{v}' in StandardsRepository for {STANDARD_KEY!r}."
            )
        return v


class PVClearanceResult(BaseModel):
    required_separation_s_m: float
    actual_clearance_m: float
    is_isolated_lps_sufficient: bool
    requires_equipotential_bonding: bool
    loop_area_risk: str
    status: str
    # kc actually applied and where it came from, so the separation distance is auditable
    # rather than silently derived from a default.
    kc_used: float
    kc_source: str
    warnings: list[str] = Field(default_factory=list)
    engineering_recommendations: list[str] = Field(default_factory=list)


class PVEngineeringModule:
    """
    Advanced PV Rooftop Engineering Module (IEC 62305-3 Supplement 5 & CLC/TS 50539-12).

    Evaluates:
    - Separation distance s to metallic solar module support frameworks
    - Direct flashover hazard vs. isolated LPS requirements
    - Inductive surge loop area minimization rules for DC string cabling
    """

    def __init__(self, standards_repo: StandardsRepository | None = None):
        self.standards_repo = standards_repo or _get_standards_repo()

    def _resolve_ki(self, lps_class: str) -> float:
        if not isinstance(lps_class, str) or lps_class not in _VALID_LPS_CLASSES:
            raise ValueError(
                f"Unknown LPS class {lps_class!r}; expected one of {_VALID_LPS_CLASSES}."
            )
        if lps_class == "I":
            param_id = "ki_class_I"
        elif lps_class == "II":
            param_id = "ki_class_II"
        else:
            param_id = "ki_class_III_IV"
        param = self.standards_repo.get_parameter(STANDARD_KEY, param_id)
        if param is None:
            raise ValueError(
                f"Missing parameter {param_id!r} in StandardsRepository for {STANDARD_KEY!r}."
            )
        return float(param.value)

    def _resolve_kc(self, down_conductor_count: int | None) -> tuple[float, str, list[str]]:
        """Resolve kc per IEC 62305-3:2024 Table 13 from the down-conductor count.

        n = 1 -> 1.0 (isolated LPS only), n = 2 -> 0.66, n >= 3 -> 0.44.

        When the count is not supplied, kc falls back to 1.0 (the Table 13 fallback,
        matching SeparationDistanceEngine._resolve_kc) and a warning is returned. 1.0 is
        the MOST conservative Table 13 value, not the least: kc multiplies the required
        separation distance s = ki * (kc / km) * l, so a smaller kc asks for less
        clearance. The previous fixed default of 0.5 under-required s by a factor of 2
        against an unknown-conductor arrangement and did so silently.
        """
        if down_conductor_count is None:
            kc = self._require_kc_parameter("kc_earth_resistance_fallback")
            warnings = [
                "down_conductor_count was not given; kc = 1.0 assumed per Table 13 "
                "(most conservative value; supply down_conductor_count to resolve kc exactly)"
            ]
            return kc, "Table 13 fallback (kc=1.0)", warnings

        if down_conductor_count == 1:
            kc = self._require_kc_parameter("kc_n_1_isolated")
            warnings = ["n = 1 in Table 13 applies only in the case of an isolated LPS"]
            return kc, "Table 13 (n=1, isolated LPS)", warnings

        if down_conductor_count == 2:
            kc = self._require_kc_parameter("kc_n_2")
            return kc, "Table 13 (n=2)", []

        kc = self._require_kc_parameter("kc_n_3_or_more")
        return kc, f"Table 13 (n={down_conductor_count}, 3 and more)", []

    def _require_kc_parameter(self, param_id: str) -> float:
        param = self.standards_repo.get_parameter(STANDARD_KEY, param_id)
        if param is None:
            raise ValueError(
                f"Missing parameter {param_id!r} in StandardsRepository for {STANDARD_KEY!r}."
            )
        return float(param.value)

    def _resolve_km(self, medium: str) -> float:
        if not isinstance(medium, str) or medium not in _VALID_INSULATION_MEDIA:
            raise ValueError(
                f"Unknown insulation_medium {medium!r}; expected one of {_VALID_INSULATION_MEDIA}."
            )
        param = self.standards_repo.get_parameter(STANDARD_KEY, f"km_{medium}")
        if param is None:
            raise ValueError(
                f"Missing parameter 'km_{medium}' in StandardsRepository for {STANDARD_KEY!r}."
            )
        return float(param.value)

    def evaluate_pv_installation(self, pv: PVArraySpecification) -> PVClearanceResult:
        tilt = _check_finite_float("tilt_angle_deg", pv.tilt_angle_deg)
        if tilt < 0.0 or tilt > 90.0:
            raise ValueError(
                f"tilt_angle_deg must satisfy 0 <= tilt_angle_deg <= 90, got {pv.tilt_angle_deg!r}."
            )
        if (
            isinstance(pv.panel_count, bool)
            or not isinstance(pv.panel_count, int)
            or pv.panel_count < 1
        ):
            raise ValueError(
                f"panel_count must be a strict int >= 1, not bool; got {pv.panel_count!r}."
            )
        _check_positive_finite_float("array_length_m", pv.array_length_m)
        _check_positive_finite_float("array_width_m", pv.array_width_m)
        sep_m = _check_nonnegative_finite_float("separation_to_lps_m", pv.separation_to_lps_m)
        l_m = _check_positive_finite_float(
            "down_conductor_length_l_m", pv.down_conductor_length_l_m
        )

        ki = self._resolve_ki(pv.lps_class)
        km = self._resolve_km(pv.insulation_medium)
        # kc from down-conductor count per IEC 62305-3:2024 Table 13; falls back to kc = 1.0
        # (the most conservative Table 13 value) with an explicit warning when the count is
        # not supplied.
        kc, kc_source, warnings = self._resolve_kc(pv.down_conductor_count)

        # s = ki * (kc / km) * l
        s_req = float(ki * (kc / km) * l_m)
        is_isolated = sep_m >= s_req

        recommendations = []
        if is_isolated:
            # D-018: the pre-fix text over-claimed "Isolated LPS achieved: No
            # direct lightning current will enter PV framework" from a single
            # distance comparison.
            recommendations.append(
                f"Separation distance satisfied for this calculation "
                f"({sep_m:.2f} m >= s = {s_req:.2f} m): direct lightning current into the "
                "PV framework is not indicated BY THIS CALCULATION. This is not a "
                "certified isolation claim — it depends on the completeness of the "
                "kc and l inputs (see kc_source above)."
            )
            recommendations.append(
                "Bond PV metallic frames to the nearest bonding bar with >= 6 mm2 Cu "
                "(IEC 62305-3:2024 Table 10: internal metal installations -> bonding bar; "
                "Al >= 10 mm2, steel >= 16 mm2)."
            )
            recommendations.append(
                "Bond the bonding bar to the earth-termination system with >= 16 mm2 Cu "
                "(IEC 62305-3:2024 Table 9: bonding bars / bonding bar -> earth-termination; "
                "Al >= 25 mm2, steel >= 50 mm2)."
            )
            requires_bonding_to_lps = False
        else:
            recommendations.append(
                f"Separation distance violated (Actual: {sep_m:.2f}m < Req: {s_req:.2f}m): "
                "bond the PV metallic frame to the LPS equipotential bonding system — "
                "frame -> bonding bar with >= 6 mm2 Cu (IEC 62305-3:2024 Table 10) and "
                "bonding bar -> earth-termination with >= 16 mm2 Cu (Table 9)."
            )
            recommendations.append(
                "Install DC SPDs tested to Class I (10/350 us) at the inverter DC inputs "
                "due to the direct-flashover risk; SPD type selection is governed by "
                "IEC 62305-4 SPD coordination and the SPD product standard "
                "(IEC 61643-11/-12) — validate against the project threat parameters; "
                "this recommendation is not an SPD certification (D-018)."
            )
            requires_bonding_to_lps = True

        # Inductive loop area advisory
        recommendations.append(
            "Route DC+ and DC- string cables in direct physical contact to minimize inductive loop area."
        )

        if warnings:
            recommendations[:0] = [
                f"kc = {kc:.2f} assumed ({kc_source}); the required separation distance "
                f"s = {s_req:.2f} m is derived from that assumption."
            ]

        return PVClearanceResult(
            required_separation_s_m=round(s_req, 3),
            actual_clearance_m=round(sep_m, 3),
            is_isolated_lps_sufficient=is_isolated,
            requires_equipotential_bonding=requires_bonding_to_lps,
            loop_area_risk="LOW" if is_isolated else "HIGH",
            status="ISOLATED_PASS" if is_isolated else "BONDING_MANDATORY",
            kc_used=round(float(kc), 4),
            kc_source=kc_source,
            warnings=warnings,
            engineering_recommendations=recommendations,
        )
