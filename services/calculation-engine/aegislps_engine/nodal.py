import math
from collections.abc import Sequence
from typing import Any

import networkx as nx
import numpy as np
from pydantic import BaseModel, ConfigDict, field_validator
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve

# Validated node_type set: domain-model roles plus nodal network "conductor".
_VALID_NODAL_NODE_TYPES = (
    "air_termination",
    "down_conductor",
    "earth_point",
    "bonding",
    "conductor",
)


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


def _check_nonnegative_finite_float(name: str, v: Any) -> float:
    val = _check_finite_float(name, v)
    if val < 0.0:
        raise ValueError(f"{name} must be >= 0, got {v!r}.")
    return val


def _check_nonempty_str(name: str, v: Any) -> str:
    if not isinstance(v, str) or not v.strip():
        raise ValueError(f"{name} must be a non-empty string, got {v!r}.")
    return v


class NodeIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    id: str
    x: float
    y: float
    z: float
    node_type: str
    # Optional grounding-system impedance (ohm, real) to remote earth for this
    # node. When the node is listed as an earth node AND this is supplied, the
    # solver connects it through this impedance instead of pinning it to 0 V
    # (audit F-07). None (default) keeps the legacy 0 V Dirichlet boundary,
    # whose potentials are a current-distribution reference, not a physical
    # ground-potential rise. Must be > 0 when supplied; use None for the
    # ideal-earth boundary.
    grounding_impedance_ohm: float | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _validate_id(cls, v: Any) -> str:
        return _check_nonempty_str("id", v)

    @field_validator("x", "y", "z", mode="before")
    @classmethod
    def _validate_coords(cls, v: Any, info) -> float:
        return _check_finite_float(info.field_name, v)

    @field_validator("node_type", mode="before")
    @classmethod
    def _validate_node_type(cls, v: Any) -> str:
        if not isinstance(v, str) or v not in _VALID_NODAL_NODE_TYPES:
            raise ValueError(f"Unknown node_type {v!r}; expected one of {_VALID_NODAL_NODE_TYPES}.")
        return v

    @field_validator("grounding_impedance_ohm", mode="before")
    @classmethod
    def _validate_grounding_impedance(cls, v: Any) -> float | None:
        if v is None:
            return None
        return _check_positive_finite_float("grounding_impedance_ohm", v)


class SegmentIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    id: str
    start_node_id: str
    end_node_id: str
    cross_section_mm2: float
    resistivity_ohm_m: float
    z_surge: float | None = None
    length: float | None = None

    @field_validator("id", "start_node_id", "end_node_id", mode="before")
    @classmethod
    def _validate_ids(cls, v: Any, info) -> str:
        return _check_nonempty_str(info.field_name, v)

    @field_validator("cross_section_mm2", "resistivity_ohm_m", mode="before")
    @classmethod
    def _validate_positive(cls, v: Any, info) -> float:
        return _check_positive_finite_float(info.field_name, v)

    @field_validator("z_surge", mode="before")
    @classmethod
    def _validate_z_surge(cls, v: Any) -> float | None:
        if v is None:
            return None
        return _check_nonnegative_finite_float("z_surge", v)

    @field_validator("length", mode="before")
    @classmethod
    def _validate_length(cls, v: Any) -> float | None:
        if v is None:
            return None
        return _check_positive_finite_float("length", v)


class NodalCurrentSolver:
    """
    Experimental Frequency-Domain Current-Sharing Solver.

    ENGINEERING STATUS:
    - Experimental, unverified; not in IEC 62305-3:2024. Phasor AC circuit relation Z = R + jX (IEEE Std 142-2007, Clause 2.1.5).
    - Simplified frequency-domain approximation Z = R_dc + j * omega * L_eff, y = 1 / Z.
    - Note: This is a simplified single-frequency approximation representing the high-frequency
      inductive behavior of lightning transients. It omits frequency-dependent skin effect,
      capacitive coupling to ground, and non-uniform ground-return impedances.
    - Not certified as a full transient time-domain electromagnetic solver.
    """

    def __init__(
        self,
        # experimental single-frequency heuristic; not in IEC 62305-3:2024 Annex C
        equivalent_frequency_khz: float = 250.0,
    ):
        freq_khz = _check_positive_finite_float(
            "equivalent_frequency_khz", equivalent_frequency_khz
        )
        self.freq_hz = freq_khz * 1e3
        self.omega = 2.0 * np.pi * self.freq_hz
        self.graph = nx.Graph()

    def build_network(
        self,
        nodes: Sequence[NodeIn | dict[str, Any]],
        segments: Sequence[SegmentIn | dict[str, Any]],
    ) -> None:
        if not isinstance(nodes, (list, tuple)):
            raise ValueError("nodes must be a list of NodeIn items.")
        if not isinstance(segments, (list, tuple)):
            raise ValueError("segments must be a list of SegmentIn items.")

        parsed_nodes: list[NodeIn] = [
            n if isinstance(n, NodeIn) else NodeIn.model_validate(n) for n in nodes
        ]
        parsed_segments: list[SegmentIn] = [
            s if isinstance(s, SegmentIn) else SegmentIn.model_validate(s) for s in segments
        ]

        self.graph.clear()
        seen_node_ids = set()
        for n in parsed_nodes:
            if n.id in seen_node_ids:
                raise ValueError(f"Duplicate node id {n.id!r} in network.")
            seen_node_ids.add(n.id)
            self.graph.add_node(
                n.id,
                x=float(n.x),
                y=float(n.y),
                z=float(n.z),
                node_type=n.node_type,
                grounding_impedance_ohm=(
                    None if n.grounding_impedance_ohm is None else float(n.grounding_impedance_ohm)
                ),
            )

        seen_seg_ids = set()
        for s in parsed_segments:
            if s.id in seen_seg_ids:
                raise ValueError(f"Duplicate segment id {s.id!r} in network.")
            seen_seg_ids.add(s.id)

            u, v = s.start_node_id, s.end_node_id
            if u not in self.graph:
                raise ValueError(f"Segment {s.id!r} references unknown start_node_id {u!r}.")
            if v not in self.graph:
                raise ValueError(f"Segment {s.id!r} references unknown end_node_id {v!r}.")
            if u == v:
                raise ValueError(
                    f"Segment {s.id!r} has zero length (start_node_id == end_node_id == {u!r})."
                )

            if s.length is not None:
                length = float(s.length)
            else:
                dx = self.graph.nodes[u]["x"] - self.graph.nodes[v]["x"]
                dy = self.graph.nodes[u]["y"] - self.graph.nodes[v]["y"]
                dz = self.graph.nodes[u]["z"] - self.graph.nodes[v]["z"]
                length = float(np.sqrt(dx**2 + dy**2 + dz**2))

            if not math.isfinite(length) or length <= 0.0:
                raise ValueError(f"Segment {s.id!r} has zero or non-positive length ({length}).")

            cross_section_m2 = float(s.cross_section_mm2) * 1e-6
            rho = float(s.resistivity_ohm_m)

            r_dc = (rho * length) / cross_section_m2
            radius_m = max(1e-4, np.sqrt(cross_section_m2 / np.pi))
            l_inductance = max(
                1e-9,
                (2e-7) * length * max(1.0, (np.log(max(1.0, 2.0 * length / radius_m)) - 0.75)),
            )

            # Experimental, unverified; not in IEC 62305-3:2024. Phasor AC circuit relation Z = R + jX (IEEE Std 142-2007, Clause 2.1.5).
            if s.z_surge is not None:
                z_surge = float(s.z_surge)
                if not math.isfinite(z_surge) or z_surge <= 0.0:
                    raise ValueError(
                        f"Segment {s.id!r} surge impedance z_surge must be > 0, got {z_surge!r}."
                    )
                z_complex = complex(z_surge, 0.0)
            else:
                x_inductive = self.omega * l_inductance
                z_complex = complex(r_dc, x_inductive)
                z_surge = float(abs(z_complex))
                if not (
                    math.isfinite(z_complex.real)
                    and math.isfinite(z_complex.imag)
                    and math.isfinite(z_surge)
                    and z_surge > 0.0
                ):
                    raise ValueError(
                        f"Segment {s.id!r} surge impedance z_surge must be > 0, got {z_surge!r}."
                    )

            admittance = complex(1.0) / z_complex

            self.graph.add_edge(
                u,
                v,
                id=s.id,
                length_m=length,
                resistance_ohm=r_dc,
                inductance_h=l_inductance,
                impedance_ohm=z_complex,
                impedance_magnitude_ohm=z_surge,
                admittance_siemens=admittance,
            )

    def calculate_current_sharing(
        self,
        injection_node: str,
        earth_nodes: list[str],
        total_injection_current_a: float,
    ) -> dict[str, Any]:
        i_total = _check_positive_finite_float(
            "total_injection_current_a", total_injection_current_a
        )
        _check_nonempty_str("injection_node", injection_node)
        if not isinstance(earth_nodes, list) or len(earth_nodes) == 0:
            raise ValueError("earth_nodes must be a non-empty list of node IDs.")
        for en in earth_nodes:
            _check_nonempty_str("earth_nodes item", en)

        node_list = list(self.graph.nodes())
        if not node_list:
            raise ValueError("Network graph is empty; add nodes before solving.")

        if injection_node not in self.graph:
            raise ValueError(f"Injection node {injection_node!r} does not exist in network.")

        for en in earth_nodes:
            if en not in self.graph:
                raise ValueError(f"Earth node {en!r} does not exist in network.")

        connected_earth = [en for en in earth_nodes if nx.has_path(self.graph, injection_node, en)]
        if not connected_earth:
            return {
                "kc_factors": {d["id"]: 0.0 for _, _, d in self.graph.edges(data=True)},
                "segment_currents": {},
                "node_potentials": {},
                "earth_boundary_modes": {},
                "earth_node_potentials_v": {},
                "kcl_residuals": {},
                "max_kcl_residual_a": 0.0,
                "relative_residual": 1.0,
                "converged": False,
                "condition_number_estimate": 0.0,
                "warnings": [
                    f"Injection node '{injection_node}' is galvanically isolated from earth terminations"
                ],
            }

        node_count = len(node_list)
        idx = {node: i for i, node in enumerate(node_list)}
        admittance_matrix = lil_matrix((node_count, node_count), dtype=np.complex128)
        injected_current = np.zeros(node_count, dtype=np.complex128)

        injected_current[idx[injection_node]] = complex(i_total, 0.0)

        for u, v, data in self.graph.edges(data=True):
            i_u, i_v = idx[u], idx[v]
            y_elem = data["admittance_siemens"]
            admittance_matrix[i_u, i_u] += y_elem
            admittance_matrix[i_v, i_v] += y_elem
            admittance_matrix[i_u, i_v] -= y_elem
            admittance_matrix[i_v, i_u] -= y_elem

        # Earth boundary per node (audit F-07): a node with a declared
        # grounding_impedance_ohm is connected to remote earth through that
        # impedance (shunt admittance, floating potential); a node without one
        # keeps the legacy ideal-earth Dirichlet pin V = 0. The mode of every
        # connected earth node is reported in the result.
        earth_modes: dict[str, str] = {}
        for en in connected_earth:
            e_i = idx[en]
            z_g = self.graph.nodes[en].get("grounding_impedance_ohm")
            if z_g is None:
                earth_modes[en] = "dirichlet_zero_volt"
                admittance_matrix[e_i, :] = 0.0
                admittance_matrix[e_i, e_i] = 1.0 + 0.0j
                injected_current[e_i] = 0.0 + 0.0j
            else:
                earth_modes[en] = "grounding_impedance"
                admittance_matrix[e_i, e_i] += complex(1.0 / float(z_g))

        admittance_csc = admittance_matrix.tocsc()
        diag_elements = np.abs(admittance_csc.diagonal())
        diag_max = float(np.max(diag_elements)) if len(diag_elements) > 0 else 1.0
        diag_min = (
            float(np.min(diag_elements[diag_elements > 0])) if np.any(diag_elements > 0) else 1e-6
        )
        cond_estimate = diag_max / max(1e-12, diag_min)

        try:
            node_voltages = np.atleast_1d(spsolve(admittance_csc, injected_current))
        except Exception as err:
            return {
                "kc_factors": {},
                "segment_currents": {},
                "node_potentials": {},
                "earth_boundary_modes": {},
                "earth_node_potentials_v": {},
                "kcl_residuals": {},
                "max_kcl_residual_a": 0.0,
                "relative_residual": 1.0,
                "converged": False,
                "condition_number_estimate": float(cond_estimate),
                "warnings": [f"Sparse linear solver failed: {str(err)}"],
            }

        node_potentials = {node: float(abs(node_voltages[idx[node]])) for node in node_list}

        kc_factors = {}
        segment_currents = {}
        for u, v, data in self.graph.edges(data=True):
            i_u, i_v = idx[u], idx[v]
            i_branch_phasor = (node_voltages[i_u] - node_voltages[i_v]) * data["admittance_siemens"]
            i_branch = float(abs(i_branch_phasor))
            segment_currents[data["id"]] = i_branch
            kc_factors[data["id"]] = float(min(1.0, max(0.0, i_branch / i_total)))

        kcl_residuals = {}
        max_kcl_res = 0.0
        for node in node_list:
            # Dirichlet earth nodes sink whatever current KCL requires; their
            # residual is meaningless and stays unreported (legacy behaviour).
            # Impedance earth nodes have a genuine KCL balance including the
            # shunt current to remote earth, so they are reported.
            if earth_modes.get(node) == "dirichlet_zero_volt":
                continue
            n_i = idx[node]
            sum_current = 0.0 + 0.0j
            for neighbor in self.graph.neighbors(node):
                nb_i = idx[neighbor]
                y_branch = self.graph[node][neighbor]["admittance_siemens"]
                sum_current += (node_voltages[n_i] - node_voltages[nb_i]) * y_branch
            if earth_modes.get(node) == "grounding_impedance":
                z_g = float(self.graph.nodes[node]["grounding_impedance_ohm"])
                sum_current += node_voltages[n_i] / z_g
            injected = complex(i_total, 0.0) if node == injection_node else 0.0 + 0.0j
            res = float(abs(sum_current - injected))
            kcl_residuals[node] = res
            if res > max_kcl_res:
                max_kcl_res = res

        i_earth = 0.0 + 0.0j
        for en in connected_earth:
            e_i = idx[en]
            if earth_modes.get(en) == "grounding_impedance":
                z_g = float(self.graph.nodes[en]["grounding_impedance_ohm"])
                i_earth += node_voltages[e_i] / z_g
            else:
                for neighbor in self.graph.neighbors(en):
                    nb_i = idx[neighbor]
                    y_branch = self.graph[en][neighbor]["admittance_siemens"]
                    i_earth += (node_voltages[nb_i] - node_voltages[e_i]) * y_branch

        total_earth_current = float(abs(i_earth))
        conservation_residual = float(abs(complex(i_total, 0.0) - i_earth))
        rel_residual = float(conservation_residual / i_total)
        converged = bool(rel_residual < 0.02)

        warnings = [
            "Approximation: Single-frequency equivalent impedance model; unverified transient response."
        ]
        dirichlet_nodes = [n for n, m in earth_modes.items() if m == "dirichlet_zero_volt"]
        if dirichlet_nodes:
            warnings.append(
                f"Earth node(s) {dirichlet_nodes} held at 0 V (ideal-earth Dirichlet "
                "boundary): node_potentials are relative to that ideal earth and are "
                "NOT a physical ground-potential rise. Declare "
                "grounding_impedance_ohm on the earth node(s) for physical potentials "
                "(audit F-07)."
            )
        if not converged:
            warnings.append(
                f"Global current conservation residual ({rel_residual * 100:.2f}%) exceeded 2% tolerance"
            )
        if max_kcl_res > (0.05 * i_total):
            warnings.append(
                f"Local KCL residual at node ({max_kcl_res:.1f} A) indicates ill-conditioned branch"
            )

        return {
            "kc_factors": kc_factors,
            "segment_currents": segment_currents,
            "node_potentials": node_potentials,
            "earth_boundary_modes": dict(earth_modes),
            "earth_node_potentials_v": {
                en: float(abs(node_voltages[idx[en]])) for en in connected_earth
            },
            "kcl_residuals": kcl_residuals,
            "total_earth_current_a": float(total_earth_current),
            "max_kcl_residual_a": float(max_kcl_res),
            "conservation_residual_a": float(conservation_residual),
            "relative_residual": float(rel_residual),
            "condition_number_estimate": float(cond_estimate),
            "converged": converged,
            "warnings": warnings,
        }
