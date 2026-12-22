"""IEC 62305-2:2024 Annex A dangerous-event frequency equations.

These functions intentionally calculate event frequencies only. They do not infer
risk probabilities, loss factors, risk zones, adjacent-structure contributions, or
compliance. Inputs use metres, square metres, kV, events/km²/year and dimensionless
factors as indicated by IEC 62305-2:2024 Annex A.
"""

from __future__ import annotations

import math


def _finite_nonnegative(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        result = float(value)
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite non-negative number.") from exc
    if not math.isfinite(result) or result < 0.0:
        raise ValueError(f"{name} must be a finite non-negative number.")
    return result


def _probability(name: str, value: float) -> float:
    result = _finite_nonnegative(name, value)
    if result > 1.0:
        raise ValueError(f"{name} must be in [0, 1].")
    return result


def _positive_finite(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite positive number.")
    try:
        result = float(value)
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite positive number.") from exc
    if not math.isfinite(result) or result <= 0.0:
        raise ValueError(f"{name} must be a finite positive number.")
    return result


def structure_collection_area_m2(length_m: float, width_m: float, height_m: float) -> float:
    """Rectangular isolated structure collection area, IEC 62305-2:2024 Eq. (A.3)."""
    length = _positive_finite("length_m", length_m)
    width = _positive_finite("width_m", width_m)
    height = _positive_finite("height_m", height_m)
    return length * width + 6.0 * height * (length + width) + 9.0 * math.pi * height**2


def annual_events_to_structure(
    nsg_per_km2_year: float, collection_area_m2: float, location_factor_cd: float
) -> float:
    """Annual dangerous events due to flashes to structure, Eq. (A.5)."""
    nsg = _positive_finite("nsg_per_km2_year", nsg_per_km2_year)
    area = _positive_finite("collection_area_m2", collection_area_m2)
    cd = _positive_finite("location_factor_cd", location_factor_cd)
    return nsg * area * cd * 1e-6


def near_structure_collection_area_m2(
    length_m: float, width_m: float, equipment_uw_kv: float
) -> float:
    """Equivalent area for flashes near a structure, Eqs. (A.7)–(A.8).

    IEC 62305-2:2024 gives r_M = 350/U_w metres and
    A_M = 2*r_M*(L+W) + pi*r_M**2 for a rectangular plan.
    """
    length = _positive_finite("length_m", length_m)
    width = _positive_finite("width_m", width_m)
    uw = _positive_finite("equipment_uw_kv", equipment_uw_kv)
    r_m = 350.0 / uw
    return 2.0 * r_m * (length + width) + math.pi * r_m**2


def annual_events_near_structure(
    nsg_per_km2_year: float,
    collection_area_am_m2: float,
    ng_to_nsg_factor: float,
) -> float:
    """Annual events due to flashes near structure, Eq. (A.7).

    The standard's 1/k factor is applied to N_SG. In this model k is the explicit
    N_G-to-N_SG conversion factor supplied by the LLS/national source, or its
    Annex A.1 NOTE 1 fallback of 2.
    """
    nsg = _positive_finite("nsg_per_km2_year", nsg_per_km2_year)
    area = _positive_finite("collection_area_am_m2", collection_area_am_m2)
    factor = _positive_finite("ng_to_nsg_factor", ng_to_nsg_factor)
    return (nsg / factor) * area * 1e-6


def line_installation_factor(routing_type: str) -> float:
    """IEC 62305-2:2024 Table A.2 installation factor C_I."""
    values = {"aerial": 1.0, "buried": 0.3, "buried_meshed_earth": 0.01}
    if not isinstance(routing_type, str):
        raise ValueError(f"Unsupported line routing type: {routing_type!r}.")
    try:
        return values[routing_type]
    except KeyError as exc:
        raise ValueError(f"Unsupported line routing type: {routing_type!r}.") from exc


def annual_events_to_line(
    nsg_per_km2_year: float,
    collection_area_al_m2: float,
    installation_factor_ci: float,
    line_type_factor_ct: float,
    environmental_factor_ce: float,
) -> float:
    """Annual flashes producing ≥1 kV overvoltages on a line, Eqs. (A.9)–(A.10)."""
    nsg = _positive_finite("nsg_per_km2_year", nsg_per_km2_year)
    area = _positive_finite("collection_area_al_m2", collection_area_al_m2)
    ci = _positive_finite("installation_factor_ci", installation_factor_ci)
    ct = _positive_finite("line_type_factor_ct", line_type_factor_ct)
    ce = _positive_finite("environmental_factor_ce", environmental_factor_ce)
    return nsg * area * ci * ct * ce * 1e-6


def near_line_collection_area_m2(line_length_m: float, equipment_uw_kv: float) -> float:
    """Equivalent area for flashes near a line, Eq. (A.12)."""
    length = _positive_finite("line_length_m", line_length_m)
    uw = _positive_finite("equipment_uw_kv", equipment_uw_kv)
    r_i = 2000.0 / math.pow(uw, 1.8)
    return 2.0 * r_i * length


def annual_events_near_line(
    nsg_per_km2_year: float,
    collection_area_ai_m2: float,
    ng_to_nsg_factor: float,
    installation_factor_ci: float,
    line_type_factor_ct: float,
    environmental_factor_ce: float,
) -> float:
    """Annual events due to flashes near a line, Eq. (A.11)."""
    nsg = _positive_finite("nsg_per_km2_year", nsg_per_km2_year)
    area = _positive_finite("collection_area_ai_m2", collection_area_ai_m2)
    factor = _positive_finite("ng_to_nsg_factor", ng_to_nsg_factor)
    ci = _positive_finite("installation_factor_ci", installation_factor_ci)
    ct = _positive_finite("line_type_factor_ct", line_type_factor_ct)
    ce = _positive_finite("environmental_factor_ce", environmental_factor_ce)
    return (nsg / factor) * area * ci * ct * ce * 1e-6


def frequency_of_damage_components(
    *,
    n_d: float,
    n_m: float,
    n_l: float,
    n_dj: float,
    n_i: float,
    p_c: float,
    p_m: float,
    p_w: float,
    p_z: float,
    p_e: float,
) -> dict[str, float]:
    """Calculate Clause 9.2/Table 4 partial frequencies from explicit inputs.

    This pure calculation does not estimate any event rate or probability. In
    particular, ``n_dj`` (adjacent-structure events) must be independently
    established, and each probability and P_e must come from the applicable
    Annex B method for the target equipment/system. Returns F_C, F_M, F_W, F_Z,
    and their arithmetic total F in events/year.
    """
    event_rates = {
        name: _finite_nonnegative(name, value)
        for name, value in (
            ("n_d", n_d),
            ("n_m", n_m),
            ("n_l", n_l),
            ("n_dj", n_dj),
            ("n_i", n_i),
        )
    }
    probabilities = {
        name: _probability(name, value)
        for name, value in (
            ("p_c", p_c),
            ("p_m", p_m),
            ("p_w", p_w),
            ("p_z", p_z),
            ("p_e", p_e),
        )
    }
    f_c = event_rates["n_d"] * probabilities["p_c"] * probabilities["p_e"]
    f_m = event_rates["n_m"] * probabilities["p_m"] * probabilities["p_e"]
    f_w = (event_rates["n_l"] + event_rates["n_dj"]) * probabilities["p_w"] * probabilities["p_e"]
    f_z = event_rates["n_i"] * probabilities["p_z"] * probabilities["p_e"]
    return {
        "f_c": f_c,
        "f_m": f_m,
        "f_w": f_w,
        "f_z": f_z,
        "f_total": f_c + f_m + f_w + f_z,
    }


def frequency_of_damage_is_tolerable(f_total: float, f_t: float) -> bool:
    """Compare F with the explicitly selected tolerable frequency F_T (Clause 9.3)."""
    total = _finite_nonnegative("f_total", f_total)
    tolerable = _positive_finite("f_t", f_t)
    return total <= tolerable
