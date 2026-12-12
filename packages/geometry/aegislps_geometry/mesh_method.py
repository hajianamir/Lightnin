import math
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

_VALID_LPS_CLASSES = ("I", "II", "III", "IV")


def _check_finite_float(name: str, v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"{name} must be a finite number, not bool; got {v!r}.")
    val = float(v)
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite, got {v!r}.")
    return val


def _check_nonnegative_finite_float(name: str, v: Any) -> float:
    val = _check_finite_float(name, v)
    if val < 0.0:
        raise ValueError(f"{name} must be >= 0, got {v!r}.")
    return val


def _check_positive_finite_float(name: str, v: Any) -> float:
    val = _check_finite_float(name, v)
    if val <= 0.0:
        raise ValueError(f"{name} must be > 0, got {v!r}.")
    return val


class RoofProtrusion(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    id: str
    x: float
    y: float
    z: float
    height_above_roof_m: float
    is_metallic: bool = True
    # Optional roof-fixture dimensions for the four IEC 62305-3:2024
    # §D.5.2.6.1 criteria (height > 0,3 m / area > 1,0 m2 / length > 2,0 m /
    # within 1 m of ridge or edge).  None = criterion NOT EVALUATED (D-013).
    area_m2: float | None = None
    length_m: float | None = None
    distance_to_ridge_or_edge_m: float | None = None

    @field_validator("x", "y", "z", mode="before")
    @classmethod
    def _validate_coords(cls, v: Any, info) -> float:
        return _check_finite_float(info.field_name, v)

    @field_validator("height_above_roof_m", mode="before")
    @classmethod
    def _validate_height(cls, v: Any) -> float:
        return _check_nonnegative_finite_float("height_above_roof_m", v)

    @field_validator("is_metallic", mode="before")
    @classmethod
    def _validate_is_metallic(cls, v: Any) -> bool:
        if not isinstance(v, bool):
            raise ValueError(f"is_metallic must be a strict boolean, got {v!r}.")
        return v

    @field_validator("area_m2", "length_m", "distance_to_ridge_or_edge_m", mode="before")
    @classmethod
    def _validate_optional_fixture_dims(cls, v: Any, info) -> float | None:
        if v is None:
            return None
        return _check_nonnegative_finite_float(info.field_name, v)


class MeshMethodInput(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    lps_class: str  # I: 5x5m, II: 10x10m, III: 15x15m, IV: 20x20m
    # roof_length_m and roof_width_m are unused in validate_mesh_design; required for API consistency.
    roof_length_m: float
    roof_width_m: float
    mesh_grid_dx_m: float
    mesh_grid_dy_m: float
    has_perimeter_conductor: bool
    protrusions: list[RoofProtrusion] = Field(default_factory=list)

    @field_validator("lps_class", mode="before")
    @classmethod
    def _validate_lps_class(cls, v: Any) -> str:
        if not isinstance(v, str) or v not in _VALID_LPS_CLASSES:
            raise ValueError(f"Unknown LPS class {v!r}; expected one of {_VALID_LPS_CLASSES}.")
        return v

    @field_validator(
        "roof_length_m",
        "roof_width_m",
        "mesh_grid_dx_m",
        "mesh_grid_dy_m",
        mode="before",
    )
    @classmethod
    def _validate_positive_dimensions(cls, v: Any, info) -> float:
        return _check_positive_finite_float(info.field_name, v)

    @field_validator("has_perimeter_conductor", mode="before")
    @classmethod
    def _validate_perimeter_flag(cls, v: Any) -> bool:
        if not isinstance(v, bool):
            raise ValueError(f"has_perimeter_conductor must be a strict boolean, got {v!r}.")
        return v


class MeshValidationResult(BaseModel):
    lps_class: str
    max_permitted_mesh_dim_m: float
    actual_mesh_dimensions: tuple[float, float]
    mesh_size_compliant: bool
    perimeter_conductor_compliant: bool
    unprotected_protrusions_count: int
    is_fully_compliant: bool
    status: str
    warnings: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    unevaluated_criteria: list[str] = Field(default_factory=list)
    """IEC 62305-3:2024 §5.2.2.4 conditions (or §D.5.2.6.1 fixture criteria)
    that this input cannot evaluate — reported instead of assumed satisfied
    (D-013)."""


class MeshMethodEngine:
    """
    IEC 62305-3:2024 §5.2.2.4 Mesh Method Design & Validation Engine
    (D-013: the pre-fix build cited a fabricated "Section 5.2.3", which is
    actually "Air terminations against flashes to the side of tall structures").

    §5.2.2.4 states a mesh protects the whole flat surface only when ALL of
    conditions a)-f) are fulfilled:
      a) conductors on roof edge lines / overhangs / ridge lines (slope > 1/10)
      b) mesh dimensions per Table 2 (+25 % on ONE dimension allowed provided
         the mesh cell perimeter is not increased)
      c) lightning current always has >= 2 distinct metal routes to earth
      d) no installation protrudes outside the protected volume
      e) roof-surface metal installations at earth potential protected by the
         air termination unless they qualify as natural air terminations
      f) air-termination conductors follow the shortest, most direct routes

    This engine evaluates only what its input supports: condition (b) mesh
    dimensions, the perimeter-conductor aspect of (a), and the protrusion
    height aspect of (d) plus whichever §D.5.2.6.1 fixture dimensions are
    supplied.  Everything else is reported in ``unevaluated_criteria`` —
    NEVER assumed satisfied.
    """

    MAX_MESH_DIMENSIONS = {
        "I": 5.0,
        "II": 10.0,
        "III": 15.0,
        "IV": 20.0,
    }

    def validate_mesh_design(self, inp: MeshMethodInput) -> MeshValidationResult:
        if not isinstance(inp.lps_class, str) or inp.lps_class not in self.MAX_MESH_DIMENSIONS:
            raise ValueError(
                f"Unknown LPS class {inp.lps_class!r}; expected one of {_VALID_LPS_CLASSES}."
            )
        _check_positive_finite_float("roof_length_m", inp.roof_length_m)
        _check_positive_finite_float("roof_width_m", inp.roof_width_m)
        dx = _check_positive_finite_float("mesh_grid_dx_m", inp.mesh_grid_dx_m)
        dy = _check_positive_finite_float("mesh_grid_dy_m", inp.mesh_grid_dy_m)
        if not isinstance(inp.has_perimeter_conductor, bool):
            raise ValueError(
                f"has_perimeter_conductor must be a strict boolean, got {inp.has_perimeter_conductor!r}."
            )

        max_dim = self.MAX_MESH_DIMENSIONS[inp.lps_class]
        actual_dims = (dx, dy)

        # Table 2 base limit, plus the NOTE below Table 2 (D-013): one
        # dimension may be increased by at most +25 % PROVIDED the mesh cell
        # perimeter is not increased (2*(dx+dy) <= 4*max_dim).
        base_ok = (dx <= max_dim) and (dy <= max_dim)
        used_25pct = False
        if not base_ok:
            for a, b in ((dx, dy), (dy, dx)):
                if a <= 1.25 * max_dim and b <= max_dim and (a + b) <= 2.0 * max_dim:
                    used_25pct = True
                    break
        mesh_ok = base_ok or used_25pct
        perimeter_ok = inp.has_perimeter_conductor

        warnings = []
        recommendations = []
        unevaluated = [
            "§5.2.2.4 a): conductor routing on roof edge lines, overhangs and "
            "ridge lines (slope > 1/10) — requires the conductor layout drawing.",
            "§5.2.2.4 c): >= 2 distinct metal routes from any strike point to the "
            "earth termination — requires the full LPS topology.",
            "§5.2.2.4 e): whether roof-surface metal installations qualify as "
            "natural air terminations (5.2.5) — requires installation data.",
            "§5.2.2.4 f): shortest/most-direct conductor routing — requires the "
            "conductor layout drawing.",
        ]
        if used_25pct:
            warnings.append(
                f"One mesh dimension relies on the Table 2 NOTE allowance (+25 %, "
                f"cell perimeter not increased) for LPS Class {inp.lps_class}."
            )

        if not mesh_ok:
            warnings.append(
                f"Mesh grid spacing ({inp.mesh_grid_dx_m}m x {inp.mesh_grid_dy_m}m) exceeds "
                f"Table 2 maximum ({max_dim}m x {max_dim}m, incl. the +25 % one-dimension "
                f"perimeter-preserving allowance) for LPS Class {inp.lps_class}."
            )
            recommendations.append(
                f"Reduce mesh conductor spacing to <= {max_dim}m x {max_dim}m "
                f"(one dimension may reach {1.25 * max_dim:g} m if the cell perimeter "
                f"does not increase)."
            )

        if not perimeter_ok:
            warnings.append(
                "Perimeter conductor along the outer roof edge not declared "
                "(§5.2.2.4 a) roof edge lines)."
            )
            recommendations.append(
                "Install closed continuous loop conductor at the roof perimeter."
            )

        # Protrusion / roof-fixture evaluation (§5.2.2.4 d) + §D.5.2.6.1).
        # The height criterion (0,3 m) is always evaluated; the other three
        # §D.5.2.6.1 criteria are evaluated only when the input supplies them.
        fixture_criteria_missing = False
        unprotected_protrusions = 0
        for prot in inp.protrusions:
            h_prot = _check_nonnegative_finite_float(
                "height_above_roof_m", prot.height_above_roof_m
            )
            reasons = []
            if h_prot > 0.3:
                reasons.append(f"height {h_prot:.2f} m > 0,3 m above roof level")
            if prot.area_m2 is not None:
                if prot.area_m2 > 1.0:
                    reasons.append(f"area {prot.area_m2:g} m2 > 1,0 m2")
            else:
                fixture_criteria_missing = True
            if prot.length_m is not None:
                if prot.length_m > 2.0:
                    reasons.append(f"length {prot.length_m:g} m > 2,0 m")
            else:
                fixture_criteria_missing = True
            if prot.distance_to_ridge_or_edge_m is not None:
                if prot.distance_to_ridge_or_edge_m < 1.0:
                    reasons.append(
                        f"{prot.distance_to_ridge_or_edge_m:g} m from ridge/edge (< 1 m)"
                    )
            else:
                fixture_criteria_missing = True
            if reasons:
                unprotected_protrusions += 1
                warnings.append(
                    f"Protrusion '{prot.id}' meets §D.5.2.6.1 protection criteria: "
                    + "; ".join(reasons)
                    + ". It protrudes outside the volume protected by the mesh alone "
                    "(§5.2.2.4 d)) — protect with air-termination rods/bonding per "
                    "§D.5.2.6.1."
                )
        if fixture_criteria_missing and inp.protrusions:
            unevaluated.append(
                "§D.5.2.6.1 fixture criteria (area > 1,0 m2 / length > 2,0 m / "
                "within 1 m of ridge or edge): not supplied for every protrusion — "
                "NOT EVALUATED for those entries."
            )

        # Scoped verdict: only the evaluated criteria decide pass/fail; the
        # unevaluated §5.2.2.4 conditions are disclosed, never assumed met.
        fully_compliant = mesh_ok and perimeter_ok and (unprotected_protrusions == 0)
        status = "PASS" if fully_compliant else "FAIL"

        return MeshValidationResult(
            lps_class=inp.lps_class,
            max_permitted_mesh_dim_m=max_dim,
            actual_mesh_dimensions=actual_dims,
            mesh_size_compliant=mesh_ok,
            perimeter_conductor_compliant=perimeter_ok,
            unprotected_protrusions_count=unprotected_protrusions,
            is_fully_compliant=fully_compliant,
            status=status,
            warnings=warnings,
            recommendations=recommendations,
            unevaluated_criteria=unevaluated,
        )
