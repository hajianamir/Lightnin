import math
from collections.abc import Mapping

from aegislps_domain.models import (
    CalculationStatus,
    ConductorNode,
    Project,
    SeparationCalculationResult,
    SeparationPoint,
    SeparationRouteSegment,
)
from aegislps_standards.repository import StandardsRepository

STANDARD_KEY = "IEC 62305-3:2024"


class SeparationDistanceEngine:
    """
    Two methods from IEC 62305-3:2024 Clause 6.3 are implemented:

    * **Eq. (6)** — Clause 6.3.2 "Simplified approach" (the default):
          s = (k_i / k_m) x k_c x l
      with k_i from Table 11, k_m from Table 12, k_c from Table 13, and
      "l is the length, in metres, along the air termination and the down
      conductor from the point, where the separation distance shall be
      considered, to the nearest equipotential bonding point or the earth
      termination". Table 13: "If the earth resistances of single earth
      electrodes differ by more than a factor of 2, k_c = 1 shall be assumed."

    * **Eq. (5)** — Clause 6.3.1 "General approach" (multi-segment), used
      automatically when the separation point's route is split into segments:
          s = (k_i / k_m) x (k_c1*l_1 + k_c2*l_2 + ... + k_cn*l_n)
      This is the general form: each segment carries its own partial-current
      coefficient k_cn, which is how the standard accounts for the current
      dividing between the air termination and the down conductor. Eq. (6) is
      the special case of a single segment.

    Clause 6.3.1 NOTE 1 is also implemented: "The length, l, along the air
    termination can be disregarded in structures with continuous metal roof
    acting as a natural air-termination system." Such segments are excluded
    from the sum and the exclusion is disclosed in the formula trace.
    """

    def __init__(self, standards_repo: StandardsRepository | None = None) -> None:
        self.standards_repo = standards_repo or StandardsRepository()

    def _require_parameter(self, param_id: str) -> float:
        param = self.standards_repo.get_parameter(STANDARD_KEY, param_id)
        if param is None:
            raise ValueError(
                f"Missing required parameter {param_id!r} in StandardsRepository for {STANDARD_KEY!r}."
            )
        return float(param.value)

    def _get_ki(self, lps_class: str) -> float:
        if not isinstance(lps_class, str):
            raise ValueError(
                f"Unknown LPS class {lps_class!r}. Expected 'I', 'II', 'III', or 'IV' (IEC 62305-3:2024 Table 11)."
            )
        if lps_class == "I":
            return self._require_parameter("ki_class_I")
        if lps_class == "II":
            return self._require_parameter("ki_class_II")
        if lps_class in ("III", "IV"):
            return self._require_parameter("ki_class_III_IV")
        raise ValueError(
            f"Unknown LPS class {lps_class!r}. Expected 'I', 'II', 'III', or 'IV' (IEC 62305-3:2024 Table 11)."
        )

    def _get_km(self, medium: str) -> float:
        if not isinstance(medium, str):
            raise ValueError(
                f"Unknown insulation medium {medium!r}. Expected 'air', 'solid', or 'insulating_standoff' (IEC 62305-3:2024 Table 12)."
            )
        if medium == "air":
            return self._require_parameter("km_air")
        if medium == "solid":
            return self._require_parameter("km_solid")
        if medium == "insulating_standoff":
            return self._require_parameter("km_insulating_standoff")
        raise ValueError(
            f"Unknown insulation medium {medium!r}. Expected 'air', 'solid', or 'insulating_standoff' (IEC 62305-3:2024 Table 12)."
        )

    def _resolve_kc(self, project: Project) -> tuple[float, str, list[str]]:
        n = project.down_conductor_count
        within_factor_2 = project.earth_resistances_within_factor_2
        warnings: list[str] = []

        if n is None or within_factor_2 is None or within_factor_2 is False:
            kc = self._require_parameter("kc_earth_resistance_fallback")
            if n is None:
                warnings.append(
                    "down_conductor_count was not given; kc = 1.0 assumed per Table 13"
                )
            elif within_factor_2 is None:
                warnings.append(
                    "earth_resistances_within_factor_2 was not given; kc = 1.0 assumed per Table 13"
                )
            else:
                warnings.append(
                    "earth resistances of single earth electrodes differ by more than a factor of 2; kc = 1.0 assumed per Table 13"
                )
            if n == 1:
                warnings.append(
                    "n = 1 in Table 13 applies only in the case of an isolated LPS"
                )
            return kc, "Table 13 fallback (kc=1.0)", warnings

        if n == 1:
            kc = self._require_parameter("kc_n_1_isolated")
            warnings.append(
                "n = 1 in Table 13 applies only in the case of an isolated LPS"
            )
            return kc, "Table 13 (n=1, isolated LPS)", warnings

        if n == 2:
            kc = self._require_parameter("kc_n_2")
            return kc, "Table 13 (n=2)", warnings

        kc = self._require_parameter("kc_n_3_or_more")
        return kc, f"Table 13 (n={n}, 3 and more)", warnings

    def _resolve_length_l(
        self,
        sp: SeparationPoint,
        project: Project,
        node_map: Mapping[str, ConductorNode],
    ) -> tuple[float, str, list[str]]:
        if sp.route_length_to_bonding_m is not None:
            if (
                isinstance(sp.route_length_to_bonding_m, bool)
                or not isinstance(sp.route_length_to_bonding_m, (int, float))
                or not math.isfinite(float(sp.route_length_to_bonding_m))
                or float(sp.route_length_to_bonding_m) <= 0.0
            ):
                raise ValueError(
                    f"route_length_to_bonding_m must be finite and > 0, got {sp.route_length_to_bonding_m!r}."
                )
            return (
                float(sp.route_length_to_bonding_m),
                "route_length_to_bonding_m",
                [],
            )

        if not isinstance(sp.associated_node_id, str) or not sp.associated_node_id:
            raise ValueError(
                f"SeparationPoint {sp.id!r}: associated_node_id is required when route_length_to_bonding_m is not given."
            )
        assoc_node = node_map.get(sp.associated_node_id)
        if assoc_node is None:
            raise ValueError(
                f"SeparationPoint {sp.id!r}: associated_node_id {sp.associated_node_id!r} not found in project nodes."
            )

        if (
            isinstance(assoc_node.z, bool)
            or not isinstance(assoc_node.z, (int, float))
            or not math.isfinite(float(assoc_node.z))
            or float(assoc_node.z) <= 0.0
        ):
            raise ValueError("associated node must be above ground for route length")

        l_m = float(assoc_node.z)
        l_source = f"node.z vertical approximation (node {assoc_node.id})"
        reason = (
            "route length was not given; approximated l = max(0, node.z), "
            "valid only for a straight vertical down conductor from the point to earth"
        )
        return l_m, l_source, [reason]

    def _resolve_segments(
        self, sp: SeparationPoint
    ) -> tuple[list[tuple[float | None, float, bool]], list[str]]:
        """Resolve typed Eq. (5) route segments.

        Returns ``[(kc_n | None, length_m, along_air_termination), ...]``; an
        absent coefficient means the project-level Table 13 value must be used.
        Returns an empty list when Eq. (6)'s single-length path applies. The typed
        domain model validates numerical fields; this engine boundary still checks
        object identity because callers can bypass Pydantic with ``model_construct``
        or low-level attribute assignment.
        """
        if not isinstance(sp.continuous_metal_roof_natural_air_termination, bool):
            raise ValueError(
                f"SeparationPoint {sp.id!r}: continuous_metal_roof_natural_air_termination "
                "must be a boolean attestation."
            )
        raw = sp.segments
        if not raw:
            return [], []

        resolved: list[tuple[float | None, float, bool]] = []
        for idx, segment in enumerate(raw, start=1):
            if not isinstance(segment, SeparationRouteSegment):
                raise ValueError(
                    f"SeparationPoint {sp.id!r} segment {idx}: expected a validated "
                    f"SeparationRouteSegment, got {segment!r}."
                )
            resolved.append(
                (
                    segment.kc,
                    float(segment.length_m),
                    segment.along_air_termination,
                )
            )
        if any(excluded for _, _, excluded in resolved) and not (
            sp.continuous_metal_roof_natural_air_termination
        ):
            raise ValueError(
                f"SeparationPoint {sp.id!r}: Clause 6.3.1 NOTE 1 requires an explicit "
                "continuous metal roof natural air-termination attestation."
            )
        return resolved, []

    def calculate_project(self, project: Project) -> list[SeparationCalculationResult]:
        if not isinstance(project.bonding_network_iec_62305_4_5_3_installed, bool):
            raise ValueError(
                "Project.bonding_network_iec_62305_4_5_3_installed must be a boolean attestation."
            )
        if project.building is None:
            raise ValueError("Project.building is required.")

        results: list[SeparationCalculationResult] = []
        ki = self._get_ki(project.lps_class)
        kc, kc_source, kc_warnings = self._resolve_kc(project)

        node_map = {n.id: n for n in project.nodes}

        for sp in project.separation_points:
            if (
                isinstance(sp.physical_distance_m, bool)
                or not isinstance(sp.physical_distance_m, (int, float))
                or not math.isfinite(float(sp.physical_distance_m))
                or float(sp.physical_distance_m) < 0.0
            ):
                raise ValueError(
                    f"physical_distance_m must be finite and >= 0, got {sp.physical_distance_m!r}."
                )
            km = self._get_km(sp.insulation_medium)

            if project.bonding_network_iec_62305_4_5_3_installed:
                # IEC 62305-3:2024 Clause 6.3.1 basic case 2 explicitly states that
                # no separation distance is required when an IEC 62305-4 Clause 5.3
                # bonding network is installed. This is an installation property, so
                # accept only the explicit project attestation and preserve that
                # limitation in the result instead of inferring it from geometry.
                note = (
                    "Clause 6.3.1 bonding-network case applied: user attests that an "
                    "IEC 62305-4:2024 Clause 5.3 bonding network is installed; no "
                    "separation distance is required. Installation conformity is not "
                    "independently verified by this geometry calculation."
                )
                results.append(
                    SeparationCalculationResult(
                        separation_point_id=sp.id,
                        required_distance_s_m=0.0,
                        actual_distance_m=float(sp.physical_distance_m),
                        pass_compliance=True,
                        safety_margin_m=float(sp.physical_distance_m),
                        lps_class=project.lps_class,
                        ki_used=None,
                        kc_used=None,
                        km_used=None,
                        length_l_m=0.0,
                        formula_trace=f"IEC 62305-3:2024 Clause 6.3.1: {note}",
                        status=CalculationStatus.WARNING,
                    )
                )
                continue

            segments, seg_warnings = self._resolve_segments(sp)

            if segments:
                # --- Clause 6.3.1 general approach, Eq. (5) ----------------------
                # s = (k_i / k_m) * (kc1*l1 + kc2*l2 + ... + kcn*ln)
                note1_excluded = [
                    idx
                    for idx, (_, _, excluded) in enumerate(segments, start=1)
                    if excluded
                ]
                included_segments = [
                    (kc_seg, length)
                    for kc_seg, length, excluded in segments
                    if not excluded
                ]
                if note1_excluded and not included_segments:
                    raise ValueError(
                        f"SeparationPoint {sp.id!r}: all segments are along the air "
                        "termination (Clause 6.3.1 NOTE 1 exemption), so the separation "
                        "distance is 0 m. Remove the point or supply a down-conductor segment."
                    )
                if note1_excluded:
                    seg_warnings.append(
                        "Clause 6.3.1 NOTE 1: segment(s) along the air termination "
                        f"{note1_excluded} disregarded under the declared continuous metal "
                        "roof natural air-termination system."
                    )
                weighted_sum = 0.0
                l_m = 0.0
                terms: list[str] = []
                for idx, (kc_seg, length) in enumerate(included_segments, start=1):
                    effective_kc = kc if kc_seg is None else kc_seg
                    if kc_seg is None:
                        seg_warnings.append(
                            f"segment {idx} has no kc; Table 13 project kc={kc} used"
                        )
                    weighted_sum += effective_kc * length
                    l_m += length
                    terms.append(f"{effective_kc}*{length:.2f}m")
                s_m = (ki / km) * weighted_sum
                segment_expr = " + ".join(terms)
                l_source = f"Eq. (5) segments ({segment_expr})"
                l_warnings = seg_warnings
                base_trace = (
                    f"IEC 62305-3:2024 Clause 6.3.1 Eq. (5): "
                    f"s = (ki / km) * SUM(kc_n * l_n) = ({ki} / {km}) * "
                    f"({segment_expr}) = {s_m:.4f}m "
                    f"[total l = {l_m:.2f}m; kc per segment from Figure B.3/B.4]"
                )
            else:
                l_m, l_source, l_warnings = self._resolve_length_l(sp, project, node_map)
                # IEC 62305-3:2024, Clause 6.3.2, Eq. (6): s = (k_i / k_m) * k_c * l
                s_m = (ki / km) * kc * l_m
                l_warnings = seg_warnings + l_warnings
                base_trace = (
                    f"IEC 62305-3:2024 Clause 6.3.2 Eq. (6): "
                    f"s = (ki / km) * kc * l = ({ki} / {km}) * {kc} * {l_m:.2f}m = {s_m:.4f}m "
                    f"[kc: {kc_source}; l: {l_source}]"
                )

            actual_m = float(sp.physical_distance_m)
            pass_comp = actual_m >= s_m
            margin_m = actual_m - s_m

            all_warnings = kc_warnings + l_warnings
            status = (
                CalculationStatus.WARNING
                if all_warnings
                else CalculationStatus.CALCULATED
            )

            trace = (
                f"{base_trace} | WARNING: {'; '.join(all_warnings)}"
                if all_warnings
                else base_trace
            )

            res = SeparationCalculationResult(
                separation_point_id=sp.id,
                required_distance_s_m=s_m,
                actual_distance_m=actual_m,
                pass_compliance=pass_comp,
                safety_margin_m=margin_m,
                lps_class=project.lps_class,
                ki_used=ki,
                kc_used=kc,
                km_used=km,
                length_l_m=l_m,
                formula_trace=trace,
                status=status,
            )
            results.append(res)

        return results
