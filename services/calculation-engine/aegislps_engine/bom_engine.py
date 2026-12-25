import math
from typing import Any

from pydantic import BaseModel, Field

_VALID_LPS_CLASSES = ("I", "II", "III", "IV")


def _require_positive_finite_float(name: str, val: Any) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{name} must be a finite number > 0, not bool; got {val!r}.")
    fval = float(val)
    if not math.isfinite(fval) or fval <= 0.0:
        raise ValueError(f"{name} must be finite and > 0, got {val!r}.")
    return fval


def _require_positive_int(name: str, val: Any) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"{name} must be a strict int >= 1, not bool; got {val!r}.")
    if val < 1:
        raise ValueError(f"{name} must be >= 1, got {val!r}.")
    return val


class BOMItem(BaseModel):
    category: (
        str  # air_termination, down_conductor, earthing, fasteners (no "spd": see D-012 follow-up)
    )
    item_code: str
    description: str
    quantity: float
    unit: str  # m, pcs, sets


class InspectionChecklistItem(BaseModel):
    clause: str
    item: str
    criterion: str
    frequency_years: int
    inspection_method: str  # visual, electrical_continuity, soil_resistance


class ProjectBOMResult(BaseModel):
    project_name: str
    lps_class: str
    items: list[BOMItem]
    inspection_schedule: list[InspectionChecklistItem]
    total_components_count: int
    assumptions_notes: list[str] = Field(default_factory=list)
    """Disclosures of every heuristic/placeholder quantity in this takeoff
    (D-012: excluded SPD line items, waste allowances, fastener pitch basis)."""


class BOMAndLifecycleEngine:
    """
    Automated Bill of Materials (BOM) Takeoff & IEC 62305-3:2024 §D.7.2.2 Periodic Inspection Checklist Engine.
    """

    def generate_project_bom(
        self,
        project_name: str,
        lps_class: str,
        building_length_m: float,
        building_width_m: float,
        building_height_m: float,
        rod_count: int,
        down_conductor_count: int,
    ) -> ProjectBOMResult:
        if not isinstance(project_name, str) or not project_name.strip():
            raise ValueError(f"project_name must be a non-empty string, got {project_name!r}.")
        if not isinstance(lps_class, str) or lps_class not in _VALID_LPS_CLASSES:
            raise ValueError(
                f"Unknown LPS class {lps_class!r}; expected one of {_VALID_LPS_CLASSES}."
            )
        b_len = _require_positive_finite_float("building_length_m", building_length_m)
        b_wid = _require_positive_finite_float("building_width_m", building_width_m)
        b_hgt = _require_positive_finite_float("building_height_m", building_height_m)
        n_rods = _require_positive_int("rod_count", rod_count)
        n_dc = _require_positive_int("down_conductor_count", down_conductor_count)

        items = []

        # 1. Air Termination
        items.append(
            BOMItem(
                category="air_termination",
                item_code="AT-ROD-3M-CU",
                description="Air termination rod 3.0m copper-clad steel (16mm dia)",
                quantity=float(n_rods),
                unit="pcs",
            )
        )
        roof_perim_m = 2.0 * (b_len + b_wid)
        items.append(
            BOMItem(
                category="air_termination",
                item_code="COND-50CU-RND",
                description="Copper round conductor 8mm (50 mm2) for roof perimeter ring",
                quantity=round(roof_perim_m * 1.1, 1),
                unit="m",
            )
        )

        # 2. Down Conductors
        dc_len_total = n_dc * b_hgt
        items.append(
            BOMItem(
                category="down_conductor",
                item_code="COND-50CU-RND",
                description="Copper round conductor 8mm (50 mm2) for down conductors",
                quantity=round(dc_len_total * 1.1, 1),
                unit="m",
            )
        )
        items.append(
            BOMItem(
                category="fasteners",
                item_code="CLAMP-DC-SCREW",
                description="Heavy duty conductor fasteners with expansion anchors "
                "(Table D.1 fixing centres, 1 000 mm round solid)",
                quantity=float(int(dc_len_total / 1.0)),
                unit="pcs",
            )
        )
        items.append(
            BOMItem(
                category="down_conductor",
                item_code="TEST-JOINT-CU",
                description="Measuring / disconnect test joint box (IP65 rated)",
                quantity=float(n_dc),
                unit="pcs",
            )
        )

        # 3. Earthing System
        # Type B ring at a 1 m offset from the external walls (IEC 62305-3:2024, Clause 5.4.3,
        # p. 36: the ring "should preferably be buried at a depth of at least 0,5 m and at a
        # distance of about 1 m away from the external walls").
        # A 1 m offset all round gives a ring of (b_len + 2) x (b_wid + 2), so the perimeter is
        # 2 * (b_len + 2 + b_wid + 2) = 2 * (b_len + b_wid + 4.0).
        earth_ring_len = 2.0 * (b_len + b_wid + 4.0)  # 1 m offset all round (per IEC 62305-3 5.4.3)
        items.append(
            BOMItem(
                category="earthing",
                item_code="EARTH-STRIP-CU",
                description="Type B copper earthing strip 30x3.5mm buried at 0.5m",
                quantity=round(earth_ring_len * 1.05, 1),
                unit="m",
            )
        )
        items.append(
            BOMItem(
                category="earthing",
                item_code="EARTH-ROD-3M",
                description="Type A vertical earth rod 3.0m with driving stud",
                quantity=float(n_dc),
                unit="pcs",
            )
        )

        # 4. SPDs — deliberately NOT line items (D-012 follow-up, 2026-12-23):
        # SPD counts/ratings depend on the coordination design at each service
        # entrance and LPZ boundary and cannot be derived from this takeoff's
        # inputs (name, class, dimensions, rod/down-conductor counts). The
        # previous build emitted fixed invented counts (1x Type 1 + 2x Type 2
        # with example ratings); a labelled placeholder is still an invented
        # quantity in a bill of materials, so the items are excluded and the
        # exclusion is disclosed in assumptions_notes. Use the SPD
        # coordination assessment (spd_coordination endpoint) for selection.

        # Periodic inspection — IEC 62305-3:2024 §D.7.2.2 (D-012: the pre-fix
        # build cited a fabricated "Table E.2" with class-dependent 1/2 and 2/4
        # year frequencies; the standard's selectable default is 1 year visual
        # and 3 years complete, independent of LPS class).
        #   - visual inspection: 1 year
        #   - complete inspection incl. electrical testing: 3 years
        #   - (if visual is NOT performed at least every year -> complete every 2 years)
        #   - severe-weather/exposure: visual 6 months, complete+testing 1 year
        #   - explosion-risk structures: visual 1 year AND electrical testing 1 year
        vis_freq = 1
        elec_freq = 3

        checklist = [
            InspectionChecklistItem(
                clause="IEC 62305-3:2024 §D.7.2.2",
                item="Visual conductor inspection",
                criterion="No mechanical detachment, corrosion, or flashover witness marks on conductors",
                frequency_years=vis_freq,
                inspection_method="visual",
            ),
            InspectionChecklistItem(
                clause="IEC 62305-3:2024 §D.5.3.5.2.2",
                item="Overall LPS conductor path resistance",
                criterion="Overall resistance between the air-termination system and the "
                "equipotential bonding bar <= 0,2 ohm (four-lead measurement, ~10 A)",
                frequency_years=elec_freq,
                inspection_method="electrical_continuity",
            ),
            InspectionChecklistItem(
                clause="IEC 62305-3:2024 §5.4.2.2",
                item="Earthing resistance measurement",
                criterion="Report measured resistance of the Type A arrangement; < 10 ohm "
                "(measured off power frequency) permits disregarding the minimum electrode "
                "lengths of Figure 5 — it is NOT a universal pass/fail limit",
                frequency_years=elec_freq,
                inspection_method="soil_resistance",
            ),
            InspectionChecklistItem(
                clause="IEC 62305-3:2024 §D.7.2.2 (frequency); IEC 62305-4:2024 (SPD requirements)",
                item="SPD status indicator check",
                criterion="Optical status flags green, no blown surge protection cartridges",
                frequency_years=vis_freq,
                inspection_method="visual",
            ),
        ]

        assumptions_notes = [
            "Inspection frequencies follow IEC 62305-3:2024 §D.7.2.2 selectable defaults "
            "(1 yr visual / 3 yr complete); severe-weather (6 mo / 1 yr) and explosion-risk "
            "(1 yr / 1 yr) variants are NOT modelled — select them per the clause.",
            "SPD line items are not included in this takeoff: SPD counts and ratings "
            "depend on the coordination design at each service entrance/LPZ boundary "
            "and cannot be derived from building dimensions (D-012 follow-up, "
            "2026-12-23). Assess SPDs with the SPD coordination endpoint before "
            "procurement; do not procure from this BOM.",
            "Conductor quantities include a 10 % (roof/down conductor) and 5 % (earth ring) "
            "waste allowance — an engineering practice heuristic, not an IEC requirement.",
            "Fastener quantities use Table D.1 fixing centres (1 000 mm for round solid "
            "conductors) (D-012: pre-fix 0.8 m pitch was unsourced).",
        ]

        return ProjectBOMResult(
            project_name=project_name,
            lps_class=lps_class,
            items=items,
            inspection_schedule=checklist,
            total_components_count=len(items),
            assumptions_notes=assumptions_notes,
        )
