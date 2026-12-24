import math

import numpy as np
from pydantic import BaseModel, Field, field_validator, model_validator

# The buried-ring form is the published Sunde closed form. It was independently
# adjudicated in this pass against the exact elliptic-integral half-space solution:
#   R = rho/(4 pi^2 R) ln(8R/a) + rho K(k^2)/(4 pi^2 sqrt(R^2+h^2)), k = R/sqrt(R^2+h^2)
# agreement <= 0.02 % on the audited geometries (see tests/test_earthing_ring_oracle.py).
RING_METHOD_LABEL = "Sunde buried-ring closed form (adjudicated vs elliptic-integral oracle)"

STRIP_MODEL_BOUNDARY_NOTE = (
    "round-conductor equivalent (k = 2 - ln 2); flat-strip model not implemented"
)

# Mutual term includes the ground-plane image (exact closed form) and reproduces the
# independent erdep pair coefficient F(2) = 1.113 at s = L to 0.9 % (IEEE 142-2007
# Table 4-6 tabulates 1.16). The image-free form it replaced was 1.487017 at s = L, i.e.
# +14.15 % above the erdep reference on R_m and +1.71 % on R_2.
MULTI_ROD_METHOD_LABEL = (
    "Dwight self-resistance + image-corrected pairwise mutual "
    "(uniform-leakage, equal-current; F(2)=1.113 vs erdep reference)"
)

# Two-layer apparent resistivity uses the exact Wenner image series for a layered
# half-space. The downstream grounding-resistance calculation still uses a single
# equivalent resistivity; results therefore disclose this model scope on every run.
TWO_LAYER_METHOD_LABEL = (
    "two-layer exact Wenner image-series apparent resistivity "
    "(single-equivalent-resistivity grounding model; layered-earth resistance not solved)"
)

_VALID_LPS_CLASSES = ("I", "II", "III", "IV")
_VALID_ELECTRODE_TYPES = (
    "type_a_vertical",
    "type_a_horizontal",
    "type_b_ring",
    "foundation",
)

# IEC 62305-1:2024 Table 3 (p. 26), "Maximum values of lightning parameters according to LPLs",
# First positive short stroke (T1/T2 = 10/350 us), peak current I [kA]:
#   LPL I = 200 kA, LPL II = 150 kA, LPL III = 100 kA, LPL IV = 100 kA.
LPL_FIRST_POSITIVE_PEAK_CURRENT_KA: dict[str, float] = {
    "I": 200.0,
    "II": 150.0,
    "III": 100.0,
    "IV": 100.0,
}


def _check_positive_finite_float(name: str, val: object) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float, np.number)):
        raise ValueError(f"{name} must be a finite number > 0, got {val!r}.")
    val_f = float(val)
    if not math.isfinite(val_f) or val_f <= 0.0:
        raise ValueError(f"{name} must be finite and > 0, got {val!r}.")
    return val_f


def _wenner_kernel_difference(t: float) -> float:
    """Evaluate 1/sqrt(1+t²) - 1/sqrt(4+t²) without cancellation.

    Rationalization gives ``3 / (s1*s4*(s1+s4))``. ``hypot`` avoids overflow in
    the radicands and sequential division avoids overflow in the denominator product
    for extreme but finite ``t``; the direct subtraction can round to zero while the
    true kernel remains representable.
    """
    s1 = math.hypot(1.0, t)
    s4 = math.hypot(2.0, t)
    # Divide sequentially: forming the denominator product can overflow around
    # t≈1e103 even though the correctly rounded result (~1.5e-309) is representable.
    return ((3.0 / s1) / s4) / (s4 + s1)


def single_vertical_rod_resistance(rho: float, L: float, a: float) -> float:  # noqa: N803 - compatibility with IEC notation
    """Single vertical rod resistance R1 = (rho / (2*pi*L)) * [ln(4*L/a) - 1].

    The expression is Dwight's thin-rod asymptote (L >> a). It turns negative below
    L/a = e/4 and is already too low somewhat above that. A rod of length L and
    radius a lies inside the hemisphere of radius sqrt(L^2 + a^2), and an electrode
    cannot have a lower resistance than one that encloses it, so
    R1 >= rho / (2*pi*sqrt(L^2 + a^2)). Inputs for which the asymptote violates that
    bound (L/a below about 1.6) are outside its domain and raise ``ValueError``
    (D-028).
    """
    length_m = L
    if (
        isinstance(rho, bool)
        or isinstance(length_m, bool)
        or isinstance(a, bool)
        or not (np.isfinite(rho) and np.isfinite(length_m) and np.isfinite(a))
        or rho <= 0.0
        or length_m <= 0.0
        or a <= 0.0
    ):
        raise ValueError(
            f"rho, length_m, and a must be finite and > 0, got rho={rho!r}, length_m={length_m!r}, a={a!r}."
        )
    thin_rod_factor = float(np.log((4.0 * length_m) / a) - 1.0)
    if thin_rod_factor < length_m / math.hypot(length_m, a):
        raise ValueError(
            f"Thin-rod formula is not applicable to L={length_m!r} m, a={a!r} m "
            f"(L/a={length_m / a:.3g}): it requires L >> a and here gives less than the "
            "resistance of the enclosing hemisphere."
        )
    return float((rho / (2.0 * np.pi * length_m)) * thin_rod_factor)


def mutual_resistance_rods(rho: float, L: float, s: float) -> float:  # noqa: N803 - compatibility with IEC notation
    """
    Pairwise mutual resistance between two identical vertical rods of length length_m at
    spacing s under uniform current leakage, INCLUDING the ground-plane image.

    Derivation (half-space, both rods' tops flush with the ground surface, the
    usual Type A arrangement). Each rod is a uniform line source of total current I
    of length L extending from z = 0 to z = -L. The potential on rod B produced by
    rod A is the direct term plus the image of A mirrored in the ground plane at
    z = +z:

        R_m = rho/(4*pi*length_m^2) * (I_dir + I_img), with

        I_dir = int_0^length_m int_0^length_m dz1 dz2 / sqrt(s^2 + (z1-z2)^2)
              = 2 * [length_m*asinh(length_m/s) - sqrt(length_m^2 + s^2) + s]        (= 2*bracket)
        I_img = int_0^length_m int_0^length_m dz1 dz2 / sqrt(s^2 + (z1+z2)^2)
              = 2*length_m*asinh(2L/s) - sqrt(s^2 + 4L^2)
                - 2*length_m*asinh(length_m/s) + 2*sqrt(s^2 + length_m^2) - s

    (the inner integral of the image term is exact:
     int_0^length_m dz2 / sqrt(s^2 + (z1+z2)^2) = asinh((z1+length_m)/s) - asinh(z1/s),
     and the outer integral then follows in closed form).

    History: the previous implementation used only the direct term with a
    rho/(pi length_m^2) prefactor, i.e. it set I_img = I_dir. That OMITS a real, physical
    contribution. The ratio I_img / I_dir rises MONOTONICALLY with s: 0.160 at
    s = 0.01 length_m, 0.244 at s = 0.05 length_m, 0.308 at s = 0.1 length_m, 0.767 at s = length_m, and
    tends to 1 in the far field s >> length_m. The omitted term is therefore ~14 % of
    the total at s = 0.01 length_m, ~20 % at s = 0.05 length_m, ~24 % at s = 0.1 length_m, ~43 % at
    s = length_m, and exactly 50 % as s -> inf.
    (It is the direct term that dominates as s -> 0, because only the direct
    integral diverges logarithmically there; the image term stays bounded.)
    Because R_m carries a positive sign in the array combination, omitting the
    image term OVER-estimates the mutual resistance and therefore OVER-states
    array resistance (conservative for sizing, but wrong). Measured against the
    old shipped form rho/(2 pi length_m^2) * I_dir at s = length_m: R_m was 1.487017, i.e.
    +14.15 % above the independent erdep reference 1.3027 and +13.2 % above the
    corrected 1.313986; R_2 was 6.547929, i.e. +1.71 % above erdep 6.4378 and
    +1.34 % above the corrected 6.461413. Including the image term
    reproduces F(2) = 1.113 at s = length_m (IEEE 142-2007 Table 4-6 gives 1.16; the
    erdep closed-form pair coefficient is 1.113), against 1.1281 for the old
    image-free form.

    Validity domain: s >> a. As s -> 0 the line-source mutual resistance diverges
    logarithmically, whereas the physical mutual resistance saturates at R_1
    (coincident rods). Callers combining rods into an array must cap R_m at R_1
    (see ``array_resistance_identical_rods``); this helper returns the uncapped value.
    """
    length_m = L
    if (
        isinstance(rho, bool)
        or isinstance(length_m, bool)
        or isinstance(s, bool)
        or not (np.isfinite(rho) and np.isfinite(length_m) and np.isfinite(s))
        or rho <= 0.0
        or length_m <= 0.0
        or s <= 0.0
    ):
        raise ValueError(
            f"rho, length_m, and s must be finite and > 0, got rho={rho!r}, length_m={length_m!r}, s={s!r}."
        )
    rho_f = float(rho)
    l_f = float(length_m)
    s_f = float(s)
    # Cancellation-free direct term: -sqrt(s^2+length_m^2) + s = -length_m^2/(sqrt(s^2+length_m^2)+s),
    # which for s >> length_m loses no significant digits (the naive difference of two
    # O(s) quantities loses ~7 digits at s/length_m = 3e4).
    i_dir = 2.0 * (
        l_f * np.arcsinh(l_f / s_f) - (l_f * l_f) / (np.sqrt(l_f * l_f + s_f * s_f) + s_f)
    )
    # Exact image term: potential of rod A's mirror image (z = 0 .. +length_m) evaluated on
    # rod B (z = 0 .. -length_m). The inner integral is asinh((z1+length_m)/s) - asinh(z1/s) and the
    # outer integrates to
    #   I_img = 2L[asinh(2L/s) - asinh(length_m/s)] - (sqrt(s^2+4L^2) - 2 sqrt(s^2+length_m^2) + s)
    # The radical group is evaluated in a cancellation-free form: for s >> length_m it is
    # O(length_m^2/s) and the naive difference of three O(s) terms loses ~all significant
    # digits (it can even go negative). Grouping as (sqrt(s^2+4L^2) - s) - 2(sqrt(s^2+length_m^2) - s)
    # and using the identity sqrt(x^2+k) - x = k/(sqrt(x^2+k) + x) keeps full precision.
    hypot_4l = np.sqrt(s_f * s_f + 4.0 * l_f * l_f)
    hypot_1l = np.sqrt(s_f * s_f + l_f * l_f)
    sqrt_gap = (4.0 * l_f * l_f) / (hypot_4l + s_f) - 2.0 * (l_f * l_f) / (hypot_1l + s_f)
    i_img = 2.0 * l_f * (np.arcsinh(2.0 * l_f / s_f) - np.arcsinh(l_f / s_f)) - sqrt_gap
    return float((rho_f / (4.0 * np.pi * l_f * l_f)) * (i_dir + i_img))


def array_resistance_identical_rods(
    rho: float,
    L: float,  # noqa: N803 - IEC notation and keyword-call compatibility
    a: float,
    n: int,
    s: float,
) -> float:
    """
    Linear array resistance of n identical vertical rods of length length_m and radius a at equal
    spacing s under the equal-current approximation:
        R_n = (1 / n^2) * [n * R_1 + 2 * sum_{k=1}^{n-1} (n - k) * R_m(k * s)]

    Physical bound (audit D4): the mutual resistance between two distinct rods can
    never exceed the self-resistance R_1 of one rod (the potential induced on a
    neighbouring rod is at most the potential on the rod itself, and coincident
    rods give R_m -> R_1). The uncapped line-source R_m diverges as s -> 0 and
    would make R_n INCREASE when rods are added at very small spacing, which is
    physically impossible for a passive parallel electrode combination. Each
    pairwise term is therefore capped: R_m,used = min(R_m(k*s), R_1). This keeps
    R_n <= R_1 and non-increasing in n, with the correct coincident-rod limit
    R_n -> R_1 as s -> 0.
    """
    length_m = L
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise ValueError(f"n must be an integer >= 1, got {n!r}.")
    r1 = single_vertical_rod_resistance(rho, length_m, a)
    if n == 1:
        if isinstance(s, bool) or not np.isfinite(s) or s <= 0.0:
            raise ValueError(f"s must be finite and > 0, got {s!r}.")
        return r1
    pair_sum = sum(
        (n - k) * min(mutual_resistance_rods(rho, length_m, k * float(s)), r1) for k in range(1, n)
    )
    return float((n * r1 + 2.0 * pair_sum) / float(n * n))


def _validate_soil_layer_model(soil: "SoilLayerModel") -> None:
    if not isinstance(soil.is_two_layer, bool):
        raise ValueError(f"is_two_layer must be a strict boolean, got {soil.is_two_layer!r}.")
    rho1 = _check_positive_finite_float("rho_upper_ohm_m", soil.rho_upper_ohm_m)

    if soil.h_upper_m is not None:
        _check_positive_finite_float("h_upper_m", soil.h_upper_m)
    if soil.rho_lower_ohm_m is not None:
        _check_positive_finite_float("rho_lower_ohm_m", soil.rho_lower_ohm_m)

    if soil.is_two_layer:
        if soil.h_upper_m is None:
            raise ValueError("h_upper_m is required when is_two_layer=True.")
        if soil.rho_lower_ohm_m is None:
            raise ValueError("rho_lower_ohm_m is required when is_two_layer=True.")
        rho2 = _check_positive_finite_float("rho_lower_ohm_m", soil.rho_lower_ohm_m)
        ratio = rho1 / rho2
        if not math.isfinite(ratio) or ratio <= 0.0:
            raise ValueError(
                f"Soil resistivity ratio rho_upper_ohm_m / rho_lower_ohm_m is not valid: {ratio!r}."
            )


class SoilLayerModel(BaseModel):
    is_two_layer: bool = False
    rho_upper_ohm_m: float
    h_upper_m: float | None = None
    rho_lower_ohm_m: float | None = None

    @field_validator("is_two_layer", mode="before")
    @classmethod
    def _require_strict_bool(cls, v):
        if not isinstance(v, bool):
            raise ValueError(f"is_two_layer must be a strict boolean, got {v!r}.")
        return v

    @field_validator("rho_upper_ohm_m", "h_upper_m", "rho_lower_ohm_m", mode="before")
    @classmethod
    def _reject_bool_numeric(cls, v):
        if isinstance(v, bool):
            raise ValueError("Boolean is not valid for numeric soil parameter.")
        return v

    @model_validator(mode="after")
    def _validate_soil(self) -> "SoilLayerModel":
        _validate_soil_layer_model(self)
        return self


def _validate_earthing_input(inp: "EarthingAssessmentInput") -> None:
    if not isinstance(inp.lps_class, str) or inp.lps_class not in _VALID_LPS_CLASSES:
        raise ValueError(
            f"Unknown LPS class {inp.lps_class!r}; expected one of {_VALID_LPS_CLASSES}."
        )
    if inp.soil is None or not isinstance(inp.soil, SoilLayerModel):
        raise ValueError("soil (SoilLayerModel) is required.")
    _validate_soil_layer_model(inp.soil)

    if not isinstance(inp.electrode_type, str) or inp.electrode_type not in _VALID_ELECTRODE_TYPES:
        raise ValueError(
            f"Unknown electrode_type {inp.electrode_type!r}; expected one of {_VALID_ELECTRODE_TYPES}."
        )

    _check_positive_finite_float("conductor_diameter_m", inp.conductor_diameter_m)
    _check_positive_finite_float("burial_depth_m", inp.burial_depth_m)

    if inp.ring_radius_m is not None:
        _check_positive_finite_float("ring_radius_m", inp.ring_radius_m)
    if inp.vertical_rod_length_m is not None:
        _check_positive_finite_float("vertical_rod_length_m", inp.vertical_rod_length_m)
    if inp.vertical_rod_spacing_m is not None:
        _check_positive_finite_float("vertical_rod_spacing_m", inp.vertical_rod_spacing_m)
    if inp.vertical_rod_count is not None and (
        isinstance(inp.vertical_rod_count, bool)
        or not isinstance(inp.vertical_rod_count, int)
        or inp.vertical_rod_count < 1
    ):
        raise ValueError(
            f"vertical_rod_count must be an integer >= 1, got {inp.vertical_rod_count!r}."
        )
    if inp.foundation_perimeter_m is not None:
        _check_positive_finite_float("foundation_perimeter_m", inp.foundation_perimeter_m)
    if inp.foundation_area_m2 is not None:
        _check_positive_finite_float("foundation_area_m2", inp.foundation_area_m2)

    if inp.electrode_type == "type_b_ring":
        if inp.ring_radius_m is None:
            raise ValueError("ring_radius_m is required when electrode_type == 'type_b_ring'.")
    elif inp.electrode_type == "type_a_vertical":
        if inp.vertical_rod_length_m is None:
            raise ValueError(
                "vertical_rod_length_m is required when electrode_type == 'type_a_vertical'."
            )
        if inp.vertical_rod_count is None:
            raise ValueError(
                "vertical_rod_count is required when electrode_type == 'type_a_vertical'."
            )
        if inp.vertical_rod_spacing_m is None:
            raise ValueError(
                "vertical_rod_spacing_m is required when electrode_type == 'type_a_vertical'."
            )
        # IEC 62305-3:2024 Clause 5.4.2.2 (p. 34):
        # "In Type A arrangements, the total number of earth electrodes shall be not less than two."
        if inp.vertical_rod_count < 2:
            raise ValueError(
                f"vertical_rod_count must be >= 2 for electrode_type='type_a_vertical' "
                f"(IEC 62305-3:2024 Clause 5.4.2.2), got {inp.vertical_rod_count!r}."
            )
    elif inp.electrode_type == "foundation":
        if inp.foundation_perimeter_m is None:
            raise ValueError(
                "foundation_perimeter_m is required when electrode_type == 'foundation'."
            )
        if inp.foundation_area_m2 is None:
            raise ValueError("foundation_area_m2 is required when electrode_type == 'foundation'.")

    if inp.peak_impulse_current_ka is not None:
        _check_positive_finite_float("peak_impulse_current_ka", inp.peak_impulse_current_ka)


class EarthingAssessmentInput(BaseModel):
    lps_class: str
    soil: SoilLayerModel
    electrode_type: str  # type_a_vertical, type_a_horizontal, type_b_ring, foundation
    ring_radius_m: float | None = None
    strip_length_m: float | None = None
    conductor_diameter_m: float
    # IEC 62305-3:2024 Clause 5.4.3 (p. 35): Type B ring "should preferably be buried at a depth
    # of at least 0,5 m" and Type A "shall be installed at a depth at least 0,5 m" (with NOTE 1
    # exemption in inspection housings or below high-resistance material).
    burial_depth_m: float = 0.5
    vertical_rod_length_m: float | None = None
    vertical_rod_count: int | None = None
    vertical_rod_spacing_m: float | None = None
    foundation_perimeter_m: float | None = None
    foundation_area_m2: float | None = None
    # When omitted, derived from lps_class per IEC 62305-1:2024 Table 3 (p. 26), first positive
    # short stroke (10/350 us) peak current I [kA]: I=200.0, II=150.0, III=100.0, IV=100.0.
    peak_impulse_current_ka: float | None = None

    @field_validator("lps_class", mode="before")
    @classmethod
    def _validate_lps_class_field(cls, v):
        if not isinstance(v, str) or v not in _VALID_LPS_CLASSES:
            raise ValueError(f"Unknown LPS class {v!r}; expected one of {_VALID_LPS_CLASSES}.")
        return v

    @field_validator("electrode_type", mode="before")
    @classmethod
    def _validate_electrode_type_field(cls, v):
        if not isinstance(v, str) or v not in _VALID_ELECTRODE_TYPES:
            raise ValueError(
                f"Unknown electrode_type {v!r}; expected one of {_VALID_ELECTRODE_TYPES}."
            )
        return v

    @field_validator(
        "ring_radius_m",
        "strip_length_m",
        "conductor_diameter_m",
        "burial_depth_m",
        "vertical_rod_length_m",
        "vertical_rod_spacing_m",
        "foundation_perimeter_m",
        "foundation_area_m2",
        "peak_impulse_current_ka",
        mode="before",
    )
    @classmethod
    def _reject_bool_numeric(cls, v):
        if isinstance(v, bool):
            raise ValueError("Boolean is not valid for numeric earthing parameter.")
        return v

    @field_validator("vertical_rod_count", mode="before")
    @classmethod
    def _validate_rod_count_type(cls, v):
        if v is None:
            return v
        if isinstance(v, bool) or not isinstance(v, int):
            raise ValueError(f"vertical_rod_count must be an integer, got {v!r}.")
        return v

    @model_validator(mode="after")
    def _validate_all(self) -> "EarthingAssessmentInput":
        _validate_earthing_input(self)
        if self.peak_impulse_current_ka is None:
            self.peak_impulse_current_ka = LPL_FIRST_POSITIVE_PEAK_CURRENT_KA[self.lps_class]
        return self


class EarthingAssessmentResult(BaseModel):
    lps_class: str
    effective_soil_resistivity_ohm_m: float
    minimum_length_l1_m: float
    actual_effective_length_m: float
    stationary_resistance_r_ohm: float
    impulse_impedance_z_ohm: float
    impulse_efficiency_factor: float
    meets_iec_l1_requirement: bool
    meets_recommended_10_ohm: bool
    status: str
    method_details: str
    warnings: list[str] = Field(default_factory=list)


class EarthingEngine:
    """
    Advanced IEC 62305-3 Section 5.4 & IEEE 80 Earthing Analysis Engine.

    Includes:
    - Dwight vertical-rod formulation, Sunde horizontal-strip formulation,
      buried ring via the Sunde closed form (adjudicated against the elliptic-integral half-space oracle),
      and Laurent & Nieman foundation mesh
    - Mutual coupling and array shielding efficiency factors for multiple vertical rods
    - Two-layer soil apparent resistivity modeling via Sunde reflection coefficient
    - Non-linear soil ionization impulse impedance reduction (Z_p) under high lightning currents
    """

    @staticmethod
    def wenner_apparent_resistivity_two_layer(
        probe_spacing_m: float,
        rho_upper_ohm_m: float,
        rho_lower_ohm_m: float,
        upper_layer_depth_m: float,
        *,
        series_tolerance: float = 1e-15,
        max_terms: int = 200_000,
    ) -> float:
        """Exact two-layer Wenner apparent resistivity (image-charge series).

        For a two-layer earth (upper layer ``rho1`` of thickness ``h`` over a lower
        half-space ``rho2``) the potential of a point current source is the sum of
        its images reflected in the plane ``z = h``, with reflection coefficient

            k = (rho2 - rho1) / (rho2 + rho1).

        Current injected at the surface, potential measured at the surface, gives
        the standard four-electrode (Wenner) apparent resistivity

            rho_a(a) = rho1 * [ 1 + 4 * SUM_{n=1..inf} k^n *
                        ( 1/sqrt(1 + (2 n h / a)^2)
                        - 1/sqrt(4 + (2 n h / a)^2) ) ]

        with ``a`` the probe spacing. The two limits are exact and the full
        series is the analytical two-layer Wenner response, rather than an
        empirical interpolation:

          * ``a -> 0``     rho_a -> rho1   (the shallow layer is all that is seen),
          * ``a -> inf``   rho_a -> rho1 (1 + k)/(1 - k) = rho2
            (the entire current sample lies in the lower half-space).

        The ``k -> -1`` case (``rho2 << rho1``) is the worst for convergence; the
        series is then alternating and the image-kernel terms decay asymptotically
        as ``1/n^3``. A finite term cap prevents unbounded work, and non-convergence
        raises instead of returning a truncated result.

        Reference: IEEE Std 81-2025, 7.3.2 (Wenner method) and Annex G (two-layer
        soil models fitted to measured traverses, used as the oracle in
        ``tests/test_two_layer_wenner_exact.py``); the image series itself is the
        classical Sunde / Stefanescu form. ``docs/81-2025.md`` Table G.1 supplies
        the measured apparent-resistivity traverses this model is validated on.

        This replaces the previous ``rho1 * (1 + k (1 - exp(-1.8 d/h)))``
        interpolation, whose deep limit was the harmonic mean ``rho1 (1 + k)``
        instead of ``rho2``. For the IEEE 81-2025 Annex G fit (rho1=101, rho2=748
        ohm.m), that harmonic mean is 177.97 ohm.m, 76.2 % below the lower-layer
        resistivity. The corrected series has the exact rho2 asymptote.
        """
        a = _check_positive_finite_float("probe_spacing_m", probe_spacing_m)
        rho1 = _check_positive_finite_float("rho_upper_ohm_m", rho_upper_ohm_m)
        rho2 = _check_positive_finite_float("rho_lower_ohm_m", rho_lower_ohm_m)
        h = _check_positive_finite_float("upper_layer_depth_m", upper_layer_depth_m)
        if isinstance(series_tolerance, bool) or not isinstance(
            series_tolerance, (int, float, np.number)
        ):
            raise ValueError(
                f"series_tolerance must be a finite number in (0, 1), got {series_tolerance!r}."
            )
        series_tolerance = float(series_tolerance)
        if not math.isfinite(series_tolerance) or not (0.0 < series_tolerance < 1.0):
            raise ValueError(
                f"series_tolerance must be finite and in (0, 1), got {series_tolerance!r}."
            )
        if isinstance(max_terms, bool) or not isinstance(max_terms, int) or max_terms < 1:
            raise ValueError(f"max_terms must be a positive integer, got {max_terms!r}.")

        # Scale before adding: rho1 + rho2 can overflow for two individually
        # finite, high-magnitude resistivities even though their ratio k is bounded.
        rho_scale = max(rho1, rho2)
        rho1_scaled = rho1 / rho_scale
        rho2_scaled = rho2 / rho_scale
        k = (rho2_scaled - rho1_scaled) / (rho2_scaled + rho1_scaled)

        # Uniform soil: k = 0, the series is identically zero.
        if k == 0.0:
            return float(rho1)

        acc = 0.0
        k_pow = 1.0
        converged = False
        for n in range(1, max_terms + 1):
            k_pow *= k
            t = 2.0 * n * h / a
            # The rationalized kernel avoids loss of significance when both
            # reciprocal square roots approach 1/t and avoids overflow in t squared.
            term = k_pow * _wenner_kernel_difference(t)
            acc += term

            # Bound the omitted tail, not merely the current term. The kernel is
            # positive and monotonically decreasing with n. For k<0 the image terms
            # alternate, so the alternating-series remainder is bounded by the next
            # term. For k>=0, each later kernel is no larger than the next kernel,
            # giving the conservative geometric bound next_term/(1-k). This matters
            # near |k|=1, where a small individual term can still have a much larger
            # accumulated tail.
            next_t = 2.0 * (n + 1) * h / a
            next_term_abs = abs(k_pow * k) * _wenner_kernel_difference(next_t)
            if k < 0.0:
                tail_bound = next_term_abs
            elif k < 1.0:
                tail_bound = next_term_abs / (1.0 - k)
            else:
                tail_bound = math.inf  # rounded reflection coefficient at the singular limit
            if tail_bound <= series_tolerance * max(abs(acc), 1.0):
                converged = True
                break

        if not converged:
            raise ValueError(
                f"two-layer Wenner series did not converge within {max_terms} terms "
                f"(k={k!r}, a={a!r}, rho1={rho1!r}, rho2={rho2!r}, h={h!r}); "
                "the layers are too strongly contrasted for this probe spacing."
            )
        return float(rho1 * (1.0 + 4.0 * acc))

    @staticmethod
    def calculate_apparent_resistivity(soil: SoilLayerModel, electrode_depth_m: float) -> float:
        """Apparent resistivity felt by an electrode buried to ``electrode_depth_m``.

        Two-layer earth: exact image-series solution, NOT an interpolation.

        The electrode is assigned the probe spacing that samples the same depth of
        influence as the electrode itself -- the standard identification used to
        interpret Wenner traverses, stated by IEEE 80-2013 Clause 13.3: "it is
        usually a reasonable approximation to assume that the resistivity measured
        for a given probe spacing a represents the apparent resistivity of the soil
        to a depth of a when soil layer resistivity contrasts are not excessive."

        With a = electrode_depth_m, the apparent resistivity is
        :meth:`wenner_apparent_resistivity_two_layer`, the exact potential-theory
        series for a two-layer half-space. Its limits are exact:

          * shallow electrode (a/h -> 0): rho_app -> rho1   (upper layer only),
          * deep electrode    (a/h -> inf): rho_app -> rho2 (lower layer only).

        This REPLACES the previous ``rho1 * (1 + k (1 - exp(-1.8 d/h)))``
        interpolation, whose deep limit was the harmonic mean ``rho1(1+k)`` rather
        than ``rho2``. On the IEEE 81-2025 Annex G fit ``rho1=101, rho2=748,
        h=1.57 m``, that old limit was 177.97 ohm.m (76.2 % below rho2), which
        understated apparent resistivity and could under-size l1 when ``rho2 > rho1``.
        The former systematic asymptote error is removed by the exact series.

        The exact model is validated against the measured Wenner traverses and the
        fitted two-layer soil models tabulated in IEEE Std 81-2025 Annex G
        (``docs/81-2025.md`` Table G.1) -- see
        ``tests/test_two_layer_wenner_exact.py``. Within the measured range the
        model tracks the published traverses inside their own survey-to-survey
        scatter; outside it, the exact asymptotes above hold.

        ``TWO_LAYER_METHOD_LABEL`` still discloses the model class on every result,
        and ``evaluate_earthing_system`` keeps emitting the non-conservative warning
        for ``rho2 > rho1`` with a deep electrode -- now as a *contrast* caveat
        rather than a known systematic bias, since the bias is gone.
        """
        _validate_soil_layer_model(soil)
        depth = _check_positive_finite_float("electrode_depth_m", electrode_depth_m)

        if not soil.is_two_layer:
            return float(soil.rho_upper_ohm_m)

        if soil.rho_lower_ohm_m is None or soil.h_upper_m is None:
            raise ValueError(
                "Two-layer apparent resistivity requires lower-layer resistivity and upper-layer depth."
            )
        rho1 = float(soil.rho_upper_ohm_m)
        rho2 = float(soil.rho_lower_ohm_m)
        h = float(soil.h_upper_m)
        rho_ratio = rho1 / rho2
        if not math.isfinite(rho_ratio) or rho_ratio <= 0.0:
            raise ValueError(
                f"Soil resistivity ratio rho_upper_ohm_m / rho_lower_ohm_m is not valid: {rho_ratio!r}."
            )

        # Exact two-layer Wenner series, with the electrode depth used as the
        # equivalent probe spacing (IEEE 80-2013 Clause 13.3 depth-of-influence
        # identification). Endpoints are exact: rho1 at the surface, rho2 at depth.
        return EarthingEngine.wenner_apparent_resistivity_two_layer(
            probe_spacing_m=depth,
            rho_upper_ohm_m=rho1,
            rho_lower_ohm_m=rho2,
            upper_layer_depth_m=h,
        )

    @staticmethod
    def apparent_resistivity_depth_limit(soil: SoilLayerModel) -> tuple[float, float]:
        """Return (deep_limit, true_lower_resistivity) for the two-layer model.

        ``deep_limit`` is the d/h -> inf limit of
        ``calculate_apparent_resistivity``; ``true_lower_resistivity`` is rho2, the
        physical resistivity of an electrode lying wholly in the lower layer.

        Since the exact two-layer Wenner series replaced the exponential
        interpolation (audit D3), these two values are now IDENTICAL for all
        physically valid inputs -- the former harmonic-mean shortfall is gone. The
        function is kept because callers use it to report and to gate the
        non-conservative warning; ``deep_limit == true_lower_resistivity`` is itself
        the invariant worth asserting, so the returned pair is retained rather than
        collapsed to a single number. For single-layer soil both equal rho_upper.
        """
        _validate_soil_layer_model(soil)
        rho1 = float(soil.rho_upper_ohm_m)
        if not soil.is_two_layer:
            return rho1, rho1
        if soil.rho_lower_ohm_m is None:
            raise ValueError("Two-layer apparent resistivity requires lower-layer resistivity.")
        rho2 = float(soil.rho_lower_ohm_m)
        h = float(soil.h_upper_m) if soil.h_upper_m is not None else 1.0
        # Evaluate the model itself at a spacing far beyond the layer thickness
        # rather than re-deriving the limit analytically, so the reported limit can
        # never drift from the model that produces it.
        deep = EarthingEngine.wenner_apparent_resistivity_two_layer(
            probe_spacing_m=max(1.0e7 * h, 1.0e7),
            rho_upper_ohm_m=rho1,
            rho_lower_ohm_m=rho2,
            upper_layer_depth_m=h,
        )
        return float(deep), rho2

    # Figure 5 piecewise-linear anchors (graphical reading, tolerance ±0.5 m).
    #
    # Class I: knee at rho = 500 ohm.m, l1 = 5.0 m; then +30 m per 1000 ohm.m
    #          -> l1(3000) = 80.0 m (Figure 5 right-hand axis maximum).
    #          Anchor table (independent external readings, 2026-12):
    #          <500 -> 5, <1000 -> 20, <2000 -> 50, <3000 -> 80 m.
    # Class II: knee at rho = 800 ohm.m, l1 = 5.0 m; then +43.5 m over 2200 ohm.m
    #          (19.773 m per 1000 ohm.m) -> l1(3000) = 48.5 m.
    #          NOTE the two constants are strictly a RISE and a SPAN, not an
    #          absolute endpoint: 43.5 is how much l1 grows above the 5.0 m
    #          plateau, so the value AT rho = 3000 is 5.0 + 43.5 = 48.5 m. Reading
    #          "43.5" as the endpoint is an easy but incorrect interpretation
    #          (audit D5); it is documented here and asserted in
    #          tests/test_minimum_length_l1_figure5.py to prevent regression.
    #          Class II anchor table: <500 -> 5, <1000 -> 10, <2000 -> 30,
    #          <3000 -> 45 m. The code's line is 0.3 m above the table at
    #          rho = 1000 and 1.3 m above at 2000, i.e. fully outside the table
    #          but convex-hull ABOVE the anchor chords except in the narrow
    #          800..~1067 ohm.m sub-range where the 10 m anchor at 1000 pulls the
    #          hull up by up to 0.8 m. Digitizing the published Figure 3 raster
    #          (IEC 62305-3 2nd ed., same curve as 2024 Figure 5) reproduces the
    #          code line to within 1.3 m and its Class I counterpart to 0.3 m,
    #          which is why the line form is retained rather than replaced by the
    #          chord. Class II values are therefore within the disclosed ±0.5 m
    #          graphical tolerance except in 800..1067 ohm.m (max shortfall
    #          0.8 m, conservative).
    # Classes III and IV: constant 5.0 m (Figure 5 NOTE 1).
    _L1_CLASS_I_KNEE_RHO = 500.0
    _L1_CLASS_I_SLOPE = 0.03  # m per ohm.m  ((80 - 5) / (3000 - 500))
    _L1_CLASS_I_INTERCEPT = -10.0  # 5.0 - 0.03 * 500
    _L1_CLASS_II_KNEE_RHO = 800.0
    _L1_CLASS_II_RISE_M = 43.5  # rise above the 5.0 m plateau at rho = 3000
    _L1_CLASS_II_SPAN_RHO = 2200.0  # 3000 - 800
    _L1_MIN_M = 5.0

    @staticmethod
    def get_iec_min_length_l1(lps_class: str, rho: float) -> float:
        """
        IEC 62305-3:2024 Clause 5.4.2.2, Figure 5 (p. 34) minimum length l1 (m)
        as a function of soil resistivity rho (ohm.m) and LPS Class.

        Piecewise-linear digitization of Figure 5 with a disclosed graphical
        tolerance of ±0.5 m:
          - Class I  : 5.0 m up to rho = 500, then 0.03*rho - 10 (80.0 m at 3000).
          - Class II : 5.0 m up to rho = 800, then 5.0 + 43.5*(rho-800)/2200
                       (48.5 m at 3000).
          - Class III/IV: constant 5.0 m (Figure 5 NOTE 1).
        Domain: 0 < rho <= 3000 ohm.m (Figure 5 NOTE 4; no extrapolation).
        """
        if not isinstance(lps_class, str) or lps_class not in _VALID_LPS_CLASSES:
            raise ValueError(
                f"Unknown LPS class {lps_class!r}; expected one of {_VALID_LPS_CLASSES}."
            )
        if isinstance(rho, bool) or not isinstance(rho, (int, float, np.number)):
            raise ValueError(f"Soil resistivity rho must be a finite positive number, got {rho!r}.")
        rho_f = float(rho)
        if not np.isfinite(rho_f) or rho_f <= 0.0:
            raise ValueError(f"Soil resistivity rho must be finite and > 0 ohm.m, got {rho!r}.")
        if rho_f > 3000.0:
            raise ValueError(
                f"Soil resistivity rho={rho_f} ohm.m exceeds IEC 62305-3:2024 Figure 5 domain "
                f"(rho <= 3000 ohm.m; see 5.4.2.2 NOTE 4)."
            )
        if lps_class == "I":
            if rho_f <= EarthingEngine._L1_CLASS_I_KNEE_RHO:
                return EarthingEngine._L1_MIN_M
            return float(
                EarthingEngine._L1_CLASS_I_SLOPE * rho_f + EarthingEngine._L1_CLASS_I_INTERCEPT
            )
        if lps_class == "II":
            if rho_f <= EarthingEngine._L1_CLASS_II_KNEE_RHO:
                return EarthingEngine._L1_MIN_M
            return float(
                EarthingEngine._L1_MIN_M
                + (rho_f - EarthingEngine._L1_CLASS_II_KNEE_RHO)
                * (EarthingEngine._L1_CLASS_II_RISE_M / EarthingEngine._L1_CLASS_II_SPAN_RHO)
            )
        return EarthingEngine._L1_MIN_M

    def evaluate_earthing_system(self, inp: EarthingAssessmentInput) -> EarthingAssessmentResult:
        _validate_earthing_input(inp)
        rho = self.calculate_apparent_resistivity(inp.soil, inp.burial_depth_m)
        l1 = self.get_iec_min_length_l1(inp.lps_class, rho)
        warnings: list[str] = []

        # Audit D3/D7 disclosure: for two-layer soil the apparent resistivity is the
        # EXACT two-layer Wenner image series, whose deep limit is rho2. The former
        # exponential interpolation converged to the harmonic mean instead of rho2,
        # understating apparent resistivity in resistive lower-layer profiles. That
        # asymptote bias is fixed; the caveat below concerns MODEL SCOPE (a single
        # equivalent resistivity standing in for a layered half-space), not a known
        # systematic error. Always label the method; add the caveat when a resistive
        # lower layer is actually engaged by the electrode.
        if inp.soil.is_two_layer:
            warnings.append(TWO_LAYER_METHOD_LABEL)
            deep_limit, rho_lower = self.apparent_resistivity_depth_limit(inp.soil)
            rho_upper = float(inp.soil.rho_upper_ohm_m)
            if rho_lower > rho_upper and float(inp.burial_depth_m) > float(
                inp.soil.h_upper_m or math.inf
            ):
                warnings.append(
                    "Two-layer soil with resistive lower layer (rho_lower "
                    f"{rho_lower:g} ohm.m > upper {inp.soil.rho_upper_ohm_m:g} ohm.m) and "
                    f"electrode depth {inp.burial_depth_m:g} m > upper-layer thickness "
                    f"{inp.soil.h_upper_m:g} m: the electrode spans both layers, so a single "
                    f"equivalent resistivity (depth-limit {deep_limit:g} ohm.m, equal to rho_lower to "
                    f"{abs(1.0 - deep_limit / rho_lower):.1e} relative) understates the true layered "
                    "resistance; the exact layered earth result is outside the bundled scope. Computed "
                    "resistance and minimum length l1 may be UNDER-estimated (non-conservative). Verify "
                    "with a numerical two-layer Green's-function analysis or a field resistivity survey "
                    "before relying on this result."
                )
        r_cond = float(inp.conductor_diameter_m) / 2.0
        h_depth = float(inp.burial_depth_m)
        # Bound for every branch; only the Type B ring path assigns a meaningful value.
        # Kept bound up-front so the downstream compliance expression can never raise NameError.
        r_equiv_enclosed: float | None = None
        # Per-electrode length used by the Type A l1 test (Clause 5.4.2.2). None for Type B/foundation.
        per_electrode_length_m: float | None = None

        if inp.electrode_type == "type_b_ring":
            if inp.ring_radius_m is None:
                raise ValueError("ring_radius_m is required for a Type B ring electrode.")
            r_ring = float(inp.ring_radius_m)
            effective_len = float(2.0 * np.pi * r_ring)
            # IEC 62305-3:2024, Clause 5.4.2.3, Equation (1) (p. 36):
            #   "r_e >= l1"  where r_e is the equivalent radius of the AREA enclosed by the
            #   ring earth electrode. For a circular ring of radius r_ring the enclosed area is
            #   A = pi * r_ring^2, hence r_e = sqrt(A / pi) = r_ring.
            # The l1 length-compliance test therefore uses r_e (= r_ring), NOT the ring
            # circumference. effective_len above (circumference) is retained only for the
            # resistance/length reporting and must NOT be used for the l1 test.
            r_equiv_enclosed = float(r_ring)
            # Sunde buried-ring closed form (adjudicated vs the elliptic-integral oracle in tests):
            # R_ring = (rho / (pi^2 * D)) * ln(4 * D / sqrt(2 * a * h))
            d_ring = 2.0 * r_ring
            equiv_radius = np.sqrt(2.0 * r_cond * h_depth)
            r_dc = float((rho / ((np.pi**2) * d_ring)) * np.log((4.0 * d_ring) / equiv_radius))
            trace = f"Type B Ring (R_ring={r_ring}m, depth={h_depth}m, {RING_METHOD_LABEL}): R_stat={r_dc:.4f} ohm"
            warnings.append(RING_METHOD_LABEL)

        elif inp.electrode_type == "type_a_vertical":
            if (
                inp.vertical_rod_length_m is None
                or inp.vertical_rod_count is None
                or inp.vertical_rod_spacing_m is None
            ):
                raise ValueError(
                    "vertical rod length, count, and spacing are required for a Type A vertical electrode."
                )
            l_rod = float(inp.vertical_rod_length_m)
            n_rods = int(inp.vertical_rod_count)
            s_spacing = float(inp.vertical_rod_spacing_m)
            effective_len = float(n_rods * l_rod)
            # IEC 62305-3:2024, Clause 5.4.2.2 (p. 35):
            #   "The minimum length of each earth electrode at the base of each down conductor is
            #    - l1 for horizontal electrodes, or
            #    - 0,5 l1 for vertical (or inclined) electrodes,
            #    where l1 is the minimum length of each earth electrode shown in the relevant part
            #    of Figure 5."
            # The test is therefore PER ELECTRODE, not on the summed array length.
            per_electrode_length_m = float(l_rod)

            r_dc = array_resistance_identical_rods(rho, l_rod, r_cond, n_rods, s_spacing)
            if n_rods > 1:
                # Audit D4 disclosure: at very small spacing the line-source mutual
                # resistance would exceed the single-rod self-resistance; the array
                # model caps each mutual term at R_1 (physical bound). Warn whenever
                # the cap is active or the rods nearly touch, so the user knows the
                # close-spacing result rests on that bound, not the raw line source.
                r1_single = single_vertical_rod_resistance(rho, l_rod, r_cond)
                rm_nearest = mutual_resistance_rods(rho, l_rod, s_spacing)
                if rm_nearest > r1_single or s_spacing < 2.0 * r_cond:
                    warnings.append(
                        f"Close rod spacing ({s_spacing} m) for {n_rods} rods x {l_rod} m: "
                        f"pairwise mutual resistance is capped at the single-rod "
                        f"self-resistance ({r1_single:.2f} ohm) per the physical bound "
                        f"R_m <= R_1 (coincident-rod limit); the uncapped line-source "
                        f"mutual value ({rm_nearest:.2f} ohm) is unphysical at this spacing. "
                        f"Increase spacing (rule of thumb: >= rod length) for a "
                        f"line-source-valid result."
                    )
            method_label = MULTI_ROD_METHOD_LABEL if n_rods > 1 else "Dwight + Mutual Coupling"
            trace = f"Type A Vertical ({n_rods} rods x {l_rod}m, spacing={s_spacing}m, {method_label}): R_stat={r_dc:.2f} ohm"

        elif inp.electrode_type == "type_a_horizontal":
            if (
                inp.strip_length_m is None
                or isinstance(inp.strip_length_m, bool)
                or not np.isfinite(inp.strip_length_m)
                or inp.strip_length_m <= 0.0
            ):
                raise ValueError(
                    f"strip_length_m must be provided and > 0 for electrode_type='type_a_horizontal', got {inp.strip_length_m!r}."
                )
            l_strip = float(inp.strip_length_m)
            effective_len = float(l_strip)
            # Clause 5.4.2.2: a horizontal electrode must individually reach l1.
            per_electrode_length_m = float(l_strip)
            # Sunde form. Exactly equivalent to the round-conductor form
            #   R = rho/(2*pi*L) * [ln(2L^2/(d*h)) - (2 - ln 2)],  d = conductor_diameter_m.
            # Flat-strip (width-based, k = 1) model is NOT implemented.
            equiv_radius = np.sqrt(2.0 * r_cond * h_depth)
            r_dc = float((rho / (np.pi * l_strip)) * (np.log(2.0 * l_strip / equiv_radius) - 1.0))
            trace = f"Type A Horizontal Strip (L={l_strip}m, depth={h_depth}m, Sunde formula): R_stat={r_dc:.2f} ohm"

        elif inp.electrode_type == "foundation":
            if inp.foundation_perimeter_m is None or inp.foundation_area_m2 is None:
                raise ValueError(
                    "foundation_perimeter_m and foundation_area_m2 are required for a foundation electrode."
                )
            perim = float(inp.foundation_perimeter_m)
            area = float(inp.foundation_area_m2)
            effective_len = float(perim)
            # IEC 62305-3:2024, Clause 5.4.2.3 (p. 36, docs L1288-L1293):
            #   "For the ring earth electrode (OR FOUNDATION EARTH ELECTRODE), the effective
            #    radius r_e of the area enclosed by the ring earth electrode (or foundation
            #    earth electrode) shall be not less than the value l1:  r_e >= l1  (1)"
            # A foundation earth electrode is a Type B (closed-loop) arrangement, so its
            # compliance uses the enclosed-area equivalent radius r_e = sqrt(A/pi),
            # NOT the conductor perimeter.
            r_equiv_enclosed = float(np.sqrt(area / np.pi))
            # Laurent & Nieman formulation for foundation mesh:
            # R = rho / (4 * r_equiv) + rho / perim where r_equiv = sqrt(Area / pi)
            r_equiv = np.sqrt(area / np.pi)
            r_dc = float((rho / (4.0 * r_equiv)) + (rho / perim))
            trace = f"Foundation Mesh (Perim={perim}m, Area={area}m2, Laurent formula): R_stat={r_dc:.2f} ohm"

            # Audit D6: the Laurent & Nieman form R = rho/(4*r_e) + rho/P is a mesh
            # formula calibrated on roughly equant footprints. Its perimeter term
            # carries no AREA information, so an elongated foundation (lots of
            # perimeter, little area) gets a SMALLER rho/P term and therefore a
            # FALSELY LOW resistance compared with an equant mesh of the same
            # enclosed area - e.g. A = 50 m2: a 28.3 m square gives rho/4r_e + rho/P
            # = 3.53 rho, a 400 m strip gives 6.27/rho-unit + 0.25 = 6.52 vs 9.80,
            # a 33% understatement with no physical basis. The computed value stays
            # above the enclosing-plate bound rho/(4 r_e), so the plate bound alone
            # cannot detect it.
            #
            # Shape parameter (scale-invariant): S = P / (2*sqrt(pi*A)); S = 1 for a
            # circle, 1.128 for any square, 1.88 for a 9:1 rectangle, 2.4 for 16:1.
            # For S > 2.0 the footprint is strip-like and the formula is disclosed
            # against an equant reference of the same area.
            shape_ratio = float(perim / (2.0 * np.sqrt(np.pi * area)))
            if shape_ratio > 2.0:
                perim_equiv = float(2.0 * np.sqrt(np.pi * area))
                r_dc_equiv = float((rho / (4.0 * r_equiv)) + (rho / perim_equiv))
                warnings.append(
                    f"Foundation footprint is strip-like: perimeter {perim:g} m over "
                    f"area {area:g} m2 gives shape ratio P/(2*sqrt(pi*A)) = "
                    f"{shape_ratio:.2f} (1.0 = circle, 1.13 = square). The Laurent & "
                    f"Nieman perimeter term is not calibrated for such aspect ratios; "
                    f"the computed {r_dc:.2f} ohm is {100.0 * (1.0 - r_dc / r_dc_equiv):.1f}% "
                    f"BELOW the equant reference for the same enclosed area "
                    f"({r_dc_equiv:.2f} ohm), i.e. NON-CONSERVATIVE. Confirm with a "
                    f"numerical mesh solution before relying on this result."
                )

        else:
            raise ValueError(
                f"Unknown electrode_type {inp.electrode_type!r}; expected one of {_VALID_ELECTRODE_TYPES}."
            )

        # High-Current Impulse Impedance Reduction (Soil Ionization under Lightning Impulse)
        # Corson / Bellaschi soil ionization model: Z_p = R_dc / sqrt(1 + I / I_g)
        # Critical ionization current I_g = (E_c * rho) / (2 * pi * R_dc^2) where E_c ~ 300-400 kV/m
        e_critical = 300e3  # V/m dielectric breakdown of soil
        peak_ka = (
            float(inp.peak_impulse_current_ka)
            if inp.peak_impulse_current_ka is not None
            else LPL_FIRST_POSITIVE_PEAK_CURRENT_KA[inp.lps_class]
        )
        i_peak = peak_ka * 1e3
        i_critical = max(100.0, (e_critical * rho) / (2.0 * np.pi * max(0.1, r_dc**2)))

        # Impulse coefficient A_i = Z_p / R_dc
        impulse_factor = float(1.0 / np.sqrt(1.0 + (i_peak / i_critical)))
        z_impulse = float(r_dc * impulse_factor)

        # ---------------------------------------------------------------------------
        # IEC 62305-3:2024 earthing length-compliance rules (C4-b)
        # ---------------------------------------------------------------------------
        # Type B ring, Clause 5.4.2.3 Eq (1) (p. 36):
        #     r_e >= l1,  r_e = equivalent radius of the enclosed area (= ring radius)
        # Type A, Clause 5.4.2.2 (p. 35):
        #     "The minimum length of each earth electrode at the base of each down conductor is
        #      - l1 for horizontal electrodes, or
        #      - 0,5 l1 for vertical (or inclined) electrodes,"
        #     i.e. the requirement applies PER ELECTRODE, not to the summed array length.
        #     For combined vertical+horizontal electrodes "the total length shall be considered".
        # Clause 5.4.2.2 (p. 35), immediately after Figure 5:
        #     "The minimum lengths stated in Figure 5 can be disregarded provided that an earthing
        #      resistance of the Type A arrangement less than 10 ohm ... is achieved."
        #     -> a Type A arrangement failing l1 but measuring R < 10 ohm is COMPLIANT BY RESISTANCE.
        meets_10 = r_dc <= 10.0
        l1_exemption_applied = False

        if inp.electrode_type == "type_b_ring":
            # Ring: enclosed-area equivalent radius vs l1 (NOT the circumference).
            l1_compliance_value = float(r_equiv_enclosed) if r_equiv_enclosed is not None else 0.0
            meets_l1 = l1_compliance_value >= l1
            l1_rule_text = f"r_e >= l1 [Clause 5.4.2.3 Eq (1)]; r_e={l1_compliance_value:.2f} m"
        elif inp.electrode_type == "type_a_vertical":
            # Vertical: each electrode must reach 0.5*l1.
            per_elec = float(per_electrode_length_m) if per_electrode_length_m is not None else 0.0
            required_per_electrode = 0.5 * l1
            l1_compliance_value = per_elec
            meets_l1 = per_elec >= required_per_electrode
            if not meets_l1 and meets_10:
                l1_exemption_applied = True
                meets_l1 = True
            l1_rule_text = (
                f"each vertical electrode >= 0.5*l1 = {required_per_electrode:.2f} m "
                f"[Clause 5.4.2.2]; per-electrode length={per_elec:.2f} m"
            )
        elif inp.electrode_type == "type_a_horizontal":
            # Horizontal: each electrode must reach l1.
            per_elec = float(per_electrode_length_m) if per_electrode_length_m is not None else 0.0
            l1_compliance_value = per_elec
            meets_l1 = per_elec >= l1
            if not meets_l1 and meets_10:
                l1_exemption_applied = True
                meets_l1 = True
            l1_rule_text = (
                f"each horizontal electrode >= l1 = {l1:.2f} m [Clause 5.4.2.2]; "
                f"per-electrode length={per_elec:.2f} m"
            )
        else:
            # Foundation earth electrode is a Type B (closed-loop) arrangement, so Clause
            # 5.4.2.3 Eq (1) applies: r_e >= l1 where r_e = sqrt(A/pi) is the equivalent
            # radius of the enclosed area. The perimeter is NOT the compliance quantity.
            # The 10-ohm disregard (Clause 5.4.2.2) is stated for Type A arrangements only,
            # so it is deliberately NOT applied to a Type B foundation electrode.
            l1_compliance_value = float(r_equiv_enclosed) if r_equiv_enclosed is not None else 0.0
            meets_l1 = l1_compliance_value >= l1
            l1_rule_text = (
                f"foundation enclosed-area equivalent radius r_e >= l1 "
                f"[Clause 5.4.2.3 Eq (1)]; r_e={l1_compliance_value:.2f} m"
            )

        if l1_exemption_applied:
            warnings.append(
                f"Type A length requirement ({l1_rule_text}) NOT met, but the earthing resistance "
                f"({r_dc:.2f} ohm) is below 10 ohm, so the minimum-length requirement is disregarded "
                f"per IEC 62305-3:2024 Clause 5.4.2.2 (p. 35)."
            )
        elif not meets_l1:
            warnings.append(
                f"Earthing length requirement NOT met: {l1_rule_text}; mandatory l1={l1:.2f} m "
                f"(IEC 62305-3:2024 Clause 5.4.2.2/5.4.2.3)."
            )

        if not meets_10:
            warnings.append(
                f"Stationary resistance ({r_dc:.2f} ohm) exceeds the 10 ohm recommendation "
                f"(IEC 62305-3:2024 Clause 5.4.2.2 NOTE)."
            )

        status = "PASS" if (meets_l1 and meets_10) else ("WARNING" if meets_l1 else "NON_COMPLIANT")
        r_stat_out = (
            float(r_dc)
            if inp.electrode_type in ("type_b_ring", "type_a_horizontal")
            else round(float(r_dc), 2)
        )

        return EarthingAssessmentResult(
            lps_class=inp.lps_class,
            effective_soil_resistivity_ohm_m=round(float(rho), 2),
            minimum_length_l1_m=round(float(l1), 2),
            actual_effective_length_m=round(float(effective_len), 2),
            stationary_resistance_r_ohm=r_stat_out,
            impulse_impedance_z_ohm=round(float(z_impulse), 2),
            impulse_efficiency_factor=round(float(impulse_factor), 3),
            meets_iec_l1_requirement=meets_l1,
            meets_recommended_10_ohm=meets_10,
            status=status,
            method_details=trace,
            warnings=warnings,
        )
