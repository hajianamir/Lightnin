"""Explicit, versioned standards profiles (Phase 4 of the V&V brief).

Design rules enforced by this module and by tests/test_standards_profiles.py:

* Every standards framework used by first-party calculations is declared here with an
  explicit edition and scope.  No calculation may claim results under a framework that
  is not registered.
* IEC, IEEE and NFPA frameworks are kept strictly separated: a profile id never mixes
  frameworks, and no code path may combine equations from different frameworks into a
  single "compliant" verdict.
* IEEE Std 80 AC touch/step equations are registered under ``ieee-80-2013`` only and
  must never be presented as lightning-impulse safety calculations.
* Profiles whose primary text is unavailable to this repository are registered with
  ``calculation_status="NOT APPLICABLE"`` so they cannot be used to support claims.

This module is the single source of truth for profile metadata consumed by the API,
the reports and the GUI.
"""

from __future__ import annotations

from typing import Any, Literal

ProfileFramework = Literal["IEC", "IEEE", "NFPA", "EN"]
CalculationStatus = Literal["VERIFIED", "NOT APPLICABLE", "OUT OF SCOPE"]


class StandardsProfile(dict[str, Any]):
    """Read-only-ish profile record (plain dict for easy JSON serialisation)."""


_PROFILES: dict[str, dict[str, Any]] = {
    "iec-62305-1:2024": {
        "profile_id": "iec-62305-1:2024",
        "framework": "IEC",
        "standard": "IEC 62305-1:2024",
        "title": "Protection against lightning — Part 1: General principles",
        "edition": "2024",
        "scope": (
            "Lightning threat parameters, material characteristics (Table D.2), "
            "temperature-rise example (Table D.3, Eq. D.7), mechanical effects (Eq. D.10)."
        ),
        "calculation_status": "VERIFIED",
        "engines": ["peec_thermal"],
    },
    "iec-62305-2:2024": {
        "profile_id": "iec-62305-2:2024",
        "framework": "IEC",
        "standard": "IEC 62305-2:2024",
        "title": "Protection against lightning — Part 2: Risk management",
        "edition": "2024",
        "scope": (
            "Risk assessment R1 components (Table 3), Annex A frequencies, "
            "Annex B probabilities, Annex C losses (Tables C.1/C.2), Eq. (B.14)."
        ),
        "calculation_status": "VERIFIED",
        "engines": ["risk", "comprehensive_risk"],
    },
    "iec-62305-3:2024": {
        "profile_id": "iec-62305-3:2024",
        "framework": "IEC",
        "standard": "IEC 62305-3:2024",
        "title": "Protection against lightning — Part 3: Physical damage to structures and life hazard",
        "edition": "2024",
        "scope": (
            "External LPS design: air termination (rolling sphere/protection angle/mesh, "
            "Table 2), down conductors, earth termination (5.4, Tables 7-10, Figure 5), "
            "separation distance (6.3, Eqs 5/6, Tables 11-13), Annex D maintenance."
        ),
        "calculation_status": "VERIFIED",
        "engines": [
            "separation",
            "earthing",
            "rolling_sphere",
            "protective_angle",
            "mesh_method",
            "mesh_rolling_sphere",
            "bom",
            "earth_rod_sizing",
            "earth_pit",
            "pv_clearance",
        ],
    },
    "iec-62305-4:2024": {
        "profile_id": "iec-62305-4:2024",
        "framework": "IEC",
        "standard": "IEC 62305-4:2024",
        "title": "Protection against lightning — Part 4: Electrical and electronic systems",
        "edition": "2024",
        "scope": (
            "LPZ concept, SPD coordination (Annex C, Eqs C.1-C.5), induced voltage "
            "(Annex H, Eqs H.1-H.3, Tables H.1-H.3), multi-service ports (C.2.6), "
            "SPD inspection (9.3.2.2)."
        ),
        "calculation_status": "VERIFIED",
        "engines": [
            "spd_coordination",
            "spd_multiservice",
            "induced_voltage",
            "lemp",
        ],
    },
    "ieee-80-2013": {
        "profile_id": "ieee-80-2013",
        "framework": "IEEE",
        "standard": "IEEE Std 80-2013",
        "title": "IEEE Guide for Safety in AC Substation Grounding",
        "edition": "2013",
        "scope": (
            "AC power-frequency (50/60 Hz) tolerable touch and step voltages, "
            "Eqs (30)/(31), surface-layer C_s Eq. (27). NOT a lightning-impulse "
            "safety standard: results must never be labelled as lightning safety."
        ),
        "calculation_status": "VERIFIED",
        "engines": ["touch_step"],
        "explicit_restriction": (
            "AC power-frequency scope only. Do not feed lightning-impulse GPR into "
            "this profile's equations without a separate, clearly labelled study."
        ),
    },
    "ieee-142-2007": {
        "profile_id": "ieee-142-2007",
        "framework": "IEEE",
        "standard": "IEEE Std 142-2007 (Green Book)",
        "title": "IEEE Recommended Practice for Grounding of Industrial and Commercial Power Systems",
        "edition": "2007",
        "scope": (
            "Grounding practice: single/multiple rod resistance (Table 4-5), "
            "multi-rod factor F (Table 4-6), soil resistivity tables. "
            "Table 4-5 formula bodies are image-only in the bundled extract, so "
            "flat-strip resistance remains NOT CALCULABLE in this build."
        ),
        "calculation_status": "VERIFIED",
        "engines": ["nodal", "earthing"],
    },
    "nfpa-780": {
        "profile_id": "nfpa-780",
        "framework": "NFPA",
        "standard": "NFPA 780",
        "title": "Standard for the Installation of Lightning Protection Systems",
        "edition": "unspecified",
        "scope": (
            "No primary text is available to this repository; registered so the "
            "framework separation is explicit. Must not be used to support any "
            "calculation claim in this build."
        ),
        "calculation_status": "NOT APPLICABLE",
        "engines": [],
    },
    "en-124": {
        "profile_id": "en-124",
        "framework": "EN",
        "standard": "EN 124",
        "title": "Gully tops and manhole tops for vehicular and pedestrian areas",
        "edition": "unspecified",
        "scope": (
            "Load-class designations (A15/B125/D400) used by the earth-pit "
            "sizer. Class names are referenced only; no EN 124 dimensional "
            "requirements are implemented."
        ),
        "calculation_status": "VERIFIED",
        "engines": ["earth_pit"],
    },
}


def get_profile(profile_id: str) -> dict[str, Any]:
    """Return one registered profile or raise KeyError with the valid ids."""
    if profile_id not in _PROFILES:
        raise KeyError(
            f"Unknown standards profile {profile_id!r}; registered profiles: {sorted(_PROFILES)}"
        )
    return dict(_PROFILES[profile_id])


def list_profiles() -> list[dict[str, Any]]:
    """All registered profiles as plain dicts (stable order)."""
    return [dict(_PROFILES[pid]) for pid in sorted(_PROFILES)]


def profile_for_engine(engine: str) -> dict[str, Any]:
    """Exactly one profile must own an engine id (strict separation)."""
    owners = [p for p in _PROFILES.values() if engine in p["engines"]]
    if len(owners) != 1:
        raise ValueError(
            f"Engine {engine!r} must belong to exactly one standards profile, "
            f"found {[o['profile_id'] for o in owners]}"
        )
    return dict(owners[0])


def profiles_by_framework() -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for p in _PROFILES.values():
        grouped.setdefault(p["framework"], []).append(p["profile_id"])
    for fw in grouped:
        grouped[fw] = sorted(grouped[fw])
    return grouped
