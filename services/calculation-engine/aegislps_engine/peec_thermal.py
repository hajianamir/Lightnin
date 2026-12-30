import math
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, field_validator

_VALID_LPS_CLASSES = ("I", "II", "III", "IV")
_VALID_THERMAL_MATERIALS = (
    "copper",
    "aluminum",
    "aluminium",
    "steel",
    "stainless_steel",
)

_ALUMINIUM_CONSTANTS: dict[str, float] = {
    # IEC 62305-1:2024 Table D.2 (D-008: pre-fix values were rho 2.82e-8,
    # alpha 4.03e-3, c_w 900 — none of which match the table).
    "rho_0": 2.9e-8,
    "alpha": 4.0e-3,
    "gamma": 2700.0,
    "c_w": 908.0,
}


def _check_finite_float(name: str, v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float, np.number)):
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


def _validate_point3(name: str, v: Any) -> tuple[float, float, float]:
    if isinstance(v, (str, bytes)) or not isinstance(v, (list, tuple, np.ndarray)):
        raise ValueError(f"{name} must be a 3-element (x, y, z) sequence, got {v!r}.")
    if len(v) != 3:
        raise ValueError(f"{name} must have length 3, got {len(v)}.")
    return (
        _check_finite_float(f"{name}[0]", v[0]),
        _check_finite_float(f"{name}[1]", v[1]),
        _check_finite_float(f"{name}[2]", v[2]),
    )


class ConductorThermalProperties(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    material: str  # copper, aluminum, aluminium, steel, stainless_steel
    cross_section_mm2: float
    # Default 20.0 °C - grounded citation (H9-b).
    # IEC 62305-1:2024 Annex D, Eq. (D.7) (docs/62305-1-2024.md L2117): "θ_u is the
    #   ambient temperature (°C)"; the tabulated material constants in Table D.2 are
    #   convention values taken at a 20 °C reference ambient.
    # IEEE Std 80-2013 (docs/80-2013.md L2125-L2127) states the convention explicitly for
    #   conductor thermal calculations: "αr and ρr are both to be found at the same
    #   reference temperature of Tr °C. Table 1 provides data for αr and ρr at 20 °C."
    # 20 °C is therefore the correct reference ambient for the tabulated ρ_0 / α / γ / C_w
    # values used by evaluate_thermal_and_electrodynamic_stress.
    initial_temperature_c: float = 20.0

    @field_validator("material", mode="before")
    @classmethod
    def _validate_material(cls, v: Any) -> str:
        if not isinstance(v, str) or v not in _VALID_THERMAL_MATERIALS:
            raise ValueError(
                f"Unknown conductor material {v!r}; expected one of {_VALID_THERMAL_MATERIALS}."
            )
        return v

    @field_validator("cross_section_mm2", mode="before")
    @classmethod
    def _validate_cross_section(cls, v: Any) -> float:
        return _check_positive_finite_float("cross_section_mm2", v)

    @field_validator("initial_temperature_c", mode="before")
    @classmethod
    def _validate_initial_temp(cls, v: Any) -> float:
        val = _check_finite_float("initial_temperature_c", v)
        if val <= -273.15:
            raise ValueError(f"initial_temperature_c must be > -273.15 °C, got {v!r}.")
        return val


class ConductorStressResult(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    material: str
    cross_section_mm2: float
    action_integral_w_over_r_mj_per_ohm: float
    adiabatic_temp_rise_delta_theta_k: float
    final_temperature_c: float
    max_permitted_temp_c: float | None = None
    """Caller-supplied absolute limit; None = no limit supplied (IEC 62305-1
    Table D.2 has no maximum-temperature column — D-008)."""
    thermal_stress_safe: bool | None = None
    """None when no absolute limit was supplied: only the temperature RISE is
    established (Eq. D.7), which is not a pass/fail verdict."""
    peak_repulsive_force_n_per_m: float
    recommended_fastener_spacing_m: float | None = None
    """Maximum pitch (m). None when no fastener holder capacity was supplied
    (IEC 62561-4 type-test forces are not an installed-holder rating — D-009)."""
    status: str
    engineering_insights: list[str] = Field(default_factory=list)


class SkewSegment3D(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    start: tuple[float, float, float]
    end: tuple[float, float, float]

    @field_validator("start", "end", mode="before")
    @classmethod
    def _validate_endpoints(cls, v: Any, info) -> tuple[float, float, float]:
        return _validate_point3(info.field_name, v)


class PEECThermalEngine:
    """
    Advanced PEEC Mutual Inductance, Conductor Thermal Heating, and Electrodynamic Force Engine.

    Implements:
    - Neumann's double integral formulation for mutual inductance M_ij between 3D skew segments:
      M_ij = (mu_0 / 4pi) * oint oint (dl_i . dl_j) / r_ij
    - IEC 62305-1 Annex D adiabatic conductor heating:
      theta_f = theta_0 + (1 / alpha) * [ exp( (W/R) * (alpha * rho_0 / (q^2 * gamma * C_w)) ) - 1 ]
    - Peak electrodynamic Lorentz repulsion / attraction forces:
      F = (mu_0 / 2pi) * (i_1 * i_2) / d
    - Dynamic fastener pitch calculation preventing conductor mechanical detachment under short-circuit impulse forces.
    """

    MU_0 = 4.0 * np.pi * 1e-7

    # Material constants — IEC 62305-1:2024 Table D.2 exactly (D-008: the
    # pre-fix steel/aluminium/stainless values did not match the table).
    # NOTE: Table D.2 has NO maximum-temperature column; Eq. (D.7) yields a
    # temperature RISE only.  Absolute-limit verdicts therefore require an
    # explicit caller-supplied limit (see max_permitted_temperature_c).
    MATERIAL_CONSTANTS: dict[str, dict[str, float]] = {
        "copper": {
            "rho_0": 1.78e-8,  # Table D.2: 17,8e-9 ohm.m
            "alpha": 3.92e-3,  # Table D.2: 3,92e-3 1/K
            "gamma": 8920.0,  # Table D.2: 8 920 kg/m3
            "c_w": 385.0,  # Table D.2: 385 J/(kg.K)
        },
        "aluminum": _ALUMINIUM_CONSTANTS,
        "aluminium": _ALUMINIUM_CONSTANTS,
        "steel": {
            "rho_0": 1.20e-7,  # Table D.2: 120e-9 ohm.m (was 1.50e-7)
            "alpha": 6.50e-3,  # Table D.2: 6,5e-3 1/K (was 4.50e-3)
            "gamma": 7700.0,  # Table D.2: 7 700 kg/m3 (was 7800)
            "c_w": 469.0,  # Table D.2: 469 J/(kg.K) (was 460)
        },
        "stainless_steel": {
            "rho_0": 7.00e-7,  # Table D.2: 700e-9 ohm.m
            "alpha": 0.80e-3,  # Table D.2: 0,8e-3 1/K (was 1.00e-3)
            "gamma": 8000.0,  # Table D.2: 8 000 kg/m3 (was 7900)
            "c_w": 500.0,  # Table D.2: 500 J/(kg.K)
        },
    }

    W_OVER_R_TABLE: dict[str, float] = {
        "I": 10.0e6,
        "II": 5.6e6,
        "III": 2.5e6,
        "IV": 2.5e6,
    }
    I_PEAK_TABLE: dict[str, float] = {
        "I": 200e3,
        "II": 150e3,
        "III": 100e3,
        "IV": 100e3,
    }

    @staticmethod
    def _gauss_legendre_unit_square_rule(
        order: int,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        nodes, weights = np.polynomial.legendre.leggauss(order)
        u = 0.5 * (nodes + 1.0)
        w = 0.5 * weights
        uu, vv = np.meshgrid(u, u, indexing="ij")
        return uu.ravel(), vv.ravel(), (w[:, None] * w[None, :]).ravel()

    @classmethod
    def _adaptive_neumann_unit_square_integral(
        cls,
        p1: np.ndarray,
        vec_i: np.ndarray,
        q1: np.ndarray,
        vec_j: np.ndarray,
        n_gauss: int,
        rtol: float = 1e-8,
        max_depth: int = 30,
        max_active_boxes: int = 16384,
    ) -> float:
        """
        Convergence-checked adaptive 2-D Gauss-Legendre quadrature of
        int_0^1 int_0^1 ds dt / ||(p1 + s * vec_i) - (q1 + t * vec_j)||
        without any distance clamp. Raises ValueError if a quadrature node
        hits zero distance or if subdivision fails to converge within budget.
        """
        n_root = max(n_gauss, 8)
        if n_root % 2 == 1:
            n_root += 1
        n_sub = min(n_root, 12)

        u_root, v_root, w_root = cls._gauss_legendre_unit_square_rule(n_root)
        u_sub, v_sub, w_sub = (
            (u_root, v_root, w_root)
            if n_sub == n_root
            else cls._gauss_legendre_unit_square_rule(n_sub)
        )

        def _eval_boxes(
            s0: np.ndarray,
            ds: np.ndarray,
            t0: np.ndarray,
            dt: np.ndarray,
            uu: np.ndarray,
            vv: np.ndarray,
            ww: np.ndarray,
        ) -> np.ndarray:
            s = s0[:, None] + ds[:, None] * uu[None, :]
            t = t0[:, None] + dt[:, None] * vv[None, :]
            diff = (
                p1[None, None, :]
                + s[:, :, None] * vec_i[None, None, :]
                - q1[None, None, :]
                - t[:, :, None] * vec_j[None, None, :]
            )
            dist = np.linalg.norm(diff, axis=-1)
            if np.any(dist <= 0.0):
                raise ValueError(
                    "Neumann quadrature encountered zero inter-segment distance "
                    "(singular filament configuration)."
                )
            return (ds * dt) * np.sum(ww[None, :] / dist, axis=1)

        s0 = np.array([0.0], dtype=np.float64)
        ds = np.array([1.0], dtype=np.float64)
        t0 = np.array([0.0], dtype=np.float64)
        dt = np.array([1.0], dtype=np.float64)
        est = _eval_boxes(s0, ds, t0, dt, u_root, v_root, w_root)
        accepted_sum = 0.0
        accepted_err = 0.0

        for _ in range(max_depth):
            m = len(s0)
            if m == 0:
                return float(accepted_sum)

            hs = 0.5 * ds
            ht = 0.5 * dt
            cs0 = np.concatenate([s0, s0 + hs, s0, s0 + hs])
            cds = np.concatenate([hs, hs, hs, hs])
            ct0 = np.concatenate([t0, t0, t0 + ht, t0 + ht])
            cdt = np.concatenate([ht, ht, ht, ht])

            c_est = _eval_boxes(cs0, cds, ct0, cdt, u_sub, v_sub, w_sub).reshape(4, m)
            refined = np.sum(c_est, axis=0)
            err = np.abs(refined - est)

            total_est = abs(accepted_sum + float(np.sum(refined)))
            target_tol = rtol * max(total_est, 1e-30)
            if accepted_err + float(np.sum(err)) <= target_tol:
                return float(accepted_sum + float(np.sum(refined)))

            order = np.argsort(err)
            cum_err = accepted_err + np.cumsum(err[order])
            accept_sorted = cum_err <= 0.25 * target_tol
            keep = np.ones(m, dtype=bool)
            keep[order[accept_sorted]] = False

            accepted_sum += float(np.sum(refined[~keep]))
            accepted_err += float(np.sum(err[~keep]))
            if not np.any(keep):
                return float(accepted_sum)

            n_keep = int(np.sum(keep))
            if 4 * n_keep > max_active_boxes:
                raise ValueError(
                    "Neumann adaptive quadrature did not converge within panel budget; "
                    "filament segments are too close relative to their length."
                )

            idx = np.nonzero(keep)[0]
            s0 = np.concatenate([s0[idx], s0[idx] + hs[idx], s0[idx], s0[idx] + hs[idx]])
            ds = np.concatenate([hs[idx], hs[idx], hs[idx], hs[idx]])
            t0 = np.concatenate([t0[idx], t0[idx], t0[idx] + ht[idx], t0[idx] + ht[idx]])
            dt = np.concatenate([ht[idx], ht[idx], ht[idx], ht[idx]])
            est = np.concatenate([c_est[0, idx], c_est[1, idx], c_est[2, idx], c_est[3, idx]])

        raise ValueError(
            f"Neumann adaptive quadrature did not converge to relative tolerance {rtol} "
            f"within max_depth={max_depth}."
        )

    @classmethod
    def calculate_mutual_inductance_neumann(
        cls,
        seg_i: SkewSegment3D,
        seg_j: SkewSegment3D,
        num_gauss_points: int = 10,
    ) -> float:
        """
        Calculates mutual inductance M_ij (Henry) between two 3D thin-filament
        linear conductor segments via convergence-checked adaptive 2-D
        Gauss-Legendre quadrature of Neumann's magnetostatic double integral.

        Formula basis:
            M_ij = (mu_0 / (4 * pi)) * int_{C_i} int_{C_j} (dl_i . dl_j) / ||r_i - r_j||
                 = (mu_0 / (4 * pi)) * (u_i . u_j) * L_i * L_j
                   * int_0^1 int_0^1 ds dt / ||(p1 + s*(p2 - p1)) - (q1 + t*(q2 - q1))||

        Source note:
            No primary source text for Neumann's mutual-inductance formula is
            bundled in `docs/` (`docs/62305-1..-4-2024.md`, `docs/80-2013.md`,
            `docs/81-2025.md`, `docs/142-2007.md`); the formula is verified
            against an independent closed form in
            `tests/test_peec_m2_verification.py` (superseded audit notes were
            removed with the audit-cycle cleanup; see `docs/vv/`).

        Singularity handling:
            - Touching or overlapping collinear filament segments have a non-integrable
              1/|s - s_0| kernel on the shared endpoint / overlap, causing logarithmic
              divergence; this method raises ValueError explicitly.
            - All other configurations are integrated without any silent distance clamp
              using convergence-checked dyadic 2-D Gauss-Legendre subdivision, raising
              ValueError if quadrature cannot converge within tolerance.
        """
        if isinstance(num_gauss_points, bool) or not isinstance(
            num_gauss_points, (int, np.integer)
        ):
            raise ValueError(
                f"num_gauss_points must be a strict int >= 1, not bool; got {num_gauss_points!r}."
            )
        n_gauss = int(num_gauss_points)
        if n_gauss < 1:
            raise ValueError(f"num_gauss_points must be >= 1, got {num_gauss_points!r}.")

        p1 = np.array(_validate_point3("seg_i.start", seg_i.start), dtype=np.float64)
        p2 = np.array(_validate_point3("seg_i.end", seg_i.end), dtype=np.float64)
        q1 = np.array(_validate_point3("seg_j.start", seg_j.start), dtype=np.float64)
        q2 = np.array(_validate_point3("seg_j.end", seg_j.end), dtype=np.float64)

        vec_i = p2 - p1
        vec_j = q2 - q1
        len_i = float(np.linalg.norm(vec_i))
        len_j = float(np.linalg.norm(vec_j))

        if not math.isfinite(len_i) or not math.isfinite(len_j) or len_i <= 0.0 or len_j <= 0.0:
            raise ValueError(
                "Zero-length conductor segment is invalid for Neumann mutual inductance."
            )

        u_i = vec_i / len_i
        u_j = vec_j / len_j
        dot_product = float(np.dot(u_i, u_j))

        # Touching or overlapping collinear filaments diverge logarithmically.
        char_len = max(len_i, len_j)
        sin_theta = float(np.linalg.norm(np.cross(u_i, u_j)))
        delta = q1 - p1
        perp_offset = float(np.linalg.norm(delta - float(np.dot(delta, u_i)) * u_i))
        if sin_theta <= 1e-9 and perp_offset <= 1e-12 * char_len:
            b_start = float(np.dot(q1 - p1, u_i))
            b_end = float(np.dot(q2 - p1, u_i))
            b0 = min(b_start, b_end)
            b1 = max(b_start, b_end)
            axial_gap = max(0.0 - b1, b0 - len_i)
            if axial_gap <= 1e-12 * char_len:
                raise ValueError(
                    "Neumann filament integral has a logarithmic divergence for "
                    "touching or overlapping collinear segments."
                )

        if abs(dot_product) == 0.0:
            return 0.0

        integral = cls._adaptive_neumann_unit_square_integral(p1, vec_i, q1, vec_j, n_gauss)
        m_ij = (cls.MU_0 / (4.0 * np.pi)) * dot_product * len_i * len_j * integral
        return float(m_ij)

    @classmethod
    def evaluate_thermal_and_electrodynamic_stress(
        cls,
        props: ConductorThermalProperties,
        lps_class: str,
        parallel_conductor_spacing_m: float,
        *,
        max_permitted_temperature_c: float | None = None,
        fastener_holder_capacity_n: float | None = None,
    ) -> ConductorStressResult:
        """
        Calculates adiabatic temperature rise and Lorentz peak magnetic forces under lightning impulse.

        ``max_permitted_temperature_c``: optional ABSOLUTE temperature limit supplied
        by the caller (IEC 62305-1 Table D.2 provides no temperature limit, so no
        default is assumed — D-008).  When omitted, no pass/fail thermal verdict
        is produced.

        ``fastener_holder_capacity_n``: optional holder pull-out capacity of the
        actual fastener product (IEC 62561-4 type-test forces are not an
        installed-holder rating, so no default is assumed — D-009).  When omitted, no fastener pitch is produced.
        """
        if not isinstance(props.material, str) or props.material not in cls.MATERIAL_CONSTANTS:
            raise ValueError(
                f"Unknown conductor material {props.material!r}; expected one of {_VALID_THERMAL_MATERIALS}."
            )
        area_mm2 = _check_positive_finite_float("cross_section_mm2", props.cross_section_mm2)
        init_temp_c = _check_finite_float("initial_temperature_c", props.initial_temperature_c)
        if init_temp_c <= -273.15:
            raise ValueError(
                f"initial_temperature_c must be > -273.15 °C, got {props.initial_temperature_c!r}."
            )
        if not isinstance(lps_class, str) or lps_class not in cls.W_OVER_R_TABLE:
            raise ValueError(
                f"Unknown LPS class {lps_class!r}; expected one of {_VALID_LPS_CLASSES}."
            )
        d_m = _check_positive_finite_float(
            "parallel_conductor_spacing_m", parallel_conductor_spacing_m
        )

        mat = cls.MATERIAL_CONSTANTS[props.material]
        w_over_r = cls.W_OVER_R_TABLE[lps_class]
        i_peak = cls.I_PEAK_TABLE[lps_class]
        q_m2 = area_mm2 * 1e-6  # Conductor cross-section in m2

        # Adiabatic exponential formulation from IEC 62305-1 Annex D Eq. (D.7)
        exponent = (w_over_r * mat["alpha"] * mat["rho_0"]) / (
            (q_m2**2) * mat["gamma"] * mat["c_w"]
        )
        # D-044 (audit A-01): for cross-sections far below IEC 62305-1 Table A.4
        # minima the Eq. (D.7) exponent exceeds the float64 range and np.exp
        # returned inf silently (invalid JSON downstream). Reject out-of-domain
        # inputs with a domain error instead of emitting inf.
        if not math.isfinite(exponent) or exponent > 690.0:
            raise ValueError(
                f"cross_section_mm2={area_mm2} is implausibly small for the IEC 62305-1 "
                f"Annex D Eq. (D.7) adiabatic model at LPS Class {lps_class} "
                f"(exponent={exponent!r}); check the conductor against the minimum "
                f"cross-sections of IEC 62305-1 Table A.4."
            )
        delta_theta = float((1.0 / mat["alpha"]) * (np.exp(exponent) - 1.0))
        if not math.isfinite(delta_theta):
            raise ValueError(
                f"cross_section_mm2={area_mm2} produces a non-finite Eq. (D.7) "
                f"temperature rise at LPS Class {lps_class}; check the conductor "
                f"against the minimum cross-sections of IEC 62305-1 Table A.4."
            )
        final_temp = float(init_temp_c + delta_theta)

        # D-008: absolute-limit verdict only when the caller supplies a limit.
        # IEC 62305-1 Eq. (D.7) establishes the temperature RISE; Table D.2
        # contains no maximum-temperature column, so no default limit exists.
        if max_permitted_temperature_c is None:
            is_safe: bool | None = None
            status = "TEMPERATURE_RISE_ONLY_NO_LIMIT_SUPPLIED"
        else:
            if (
                isinstance(max_permitted_temperature_c, bool)
                or not isinstance(max_permitted_temperature_c, (int, float))
                or not math.isfinite(float(max_permitted_temperature_c))
            ):
                raise ValueError(
                    "max_permitted_temperature_c must be a finite number when supplied."
                )
            limit_c = float(max_permitted_temperature_c)
            is_safe = final_temp <= limit_c
            status = "WITHIN_USER_SUPPLIED_LIMIT" if is_safe else "LIMIT_EXCEEDED"

        # Electrodynamic repulsion force F/L = (mu_0 / 2pi) * (i_1 * i_2 / d).
        # D-009 disclosure: the split i1 = i2 = i_peak / 2 assumes EQUAL current
        # sharing between two parallel conductors (symmetric arrangement like the
        # IEC 62305-1:2024 D.4.2.2 corner example); unequal sharing is not
        # evaluated by this engine.
        i_branch = i_peak / 2.0
        f_per_m = float((cls.MU_0 / (2.0 * np.pi)) * (i_branch**2) / d_m)

        # D-009: fastener pitch only when the caller supplies the holder
        # capacity of the actual product (IEC 62561-4 defines fastener type tests,
        # not an installed rating; the pre-fix 500 N default was unsourced).
        if fastener_holder_capacity_n is None:
            fastener_pitch_m: float | None = None
        else:
            if (
                isinstance(fastener_holder_capacity_n, bool)
                or not isinstance(fastener_holder_capacity_n, (int, float))
                or not math.isfinite(float(fastener_holder_capacity_n))
                or float(fastener_holder_capacity_n) <= 0.0
            ):
                raise ValueError(
                    "fastener_holder_capacity_n must be a finite number > 0 when supplied."
                )
            # D-025: the pitch is an upper bound, so it may only be reduced. The
            # former 0.2 m floor raised it above capacity / (F/L) and overloaded
            # each holder. Truncate (never round up) to 0.1 mm for reporting.
            capacity_n = float(fastener_holder_capacity_n)
            pitch_limit_m = min(1.0, capacity_n / max(1.0, f_per_m))
            truncated_m = math.floor(pitch_limit_m * 1e4 + 1e-9) / 1e4
            fastener_pitch_m = truncated_m if truncated_m > 0.0 else pitch_limit_m

        insights = [
            f"Action integral W/R: {w_over_r * 1e-6:.2f} MJ/ohm for LPS Class {lps_class} "
            "(IEC 62305-1:2024 Table C.1).",
            f"Adiabatic heating per Eq. (D.7): Delta_theta = +{delta_theta:.1f} K -> "
            f"Final Temp = {final_temp:.1f} °C."
            + (
                f" (Caller-supplied limit: {max_permitted_temperature_c:.0f} °C.)"
                if max_permitted_temperature_c is not None
                else " (No absolute limit supplied; Table D.2 provides none — "
                "pass/fail NOT CALCULABLE.)"
            ),
            f"Peak electrodynamic repulsion force: {f_per_m:.1f} N/m at spacing {d_m * 100:.1f} cm "
            "(Eq. D.10 form, equal i1 = i2 = i_peak/2 sharing assumed; unequal "
            "sharing not evaluated).",
            (
                f"Recommended mechanical support clip spacing: <= {fastener_pitch_m:.4g} m "
                "for the supplied holder capacity."
                + (
                    " This pitch is governed by the electrodynamic force; if it cannot be "
                    "installed, increase the conductor separation or the holder capacity."
                    if fastener_pitch_m < 1.0
                    else ""
                )
                if fastener_pitch_m is not None
                else "Fastener pitch NOT CALCULABLE: holder capacity not supplied "
                "(IEC 62561-4 type-test forces are not an installed-holder rating)."
            ),
        ]

        return ConductorStressResult(
            material=props.material,
            cross_section_mm2=area_mm2,
            action_integral_w_over_r_mj_per_ohm=round(w_over_r * 1e-6, 2),
            adiabatic_temp_rise_delta_theta_k=round(delta_theta, 1),
            final_temperature_c=round(final_temp, 1),
            max_permitted_temp_c=(
                float(max_permitted_temperature_c)
                if max_permitted_temperature_c is not None
                else None
            ),
            thermal_stress_safe=is_safe,
            peak_repulsive_force_n_per_m=round(f_per_m, 1),
            recommended_fastener_spacing_m=fastener_pitch_m,
            status=status,
            engineering_insights=insights,
        )
