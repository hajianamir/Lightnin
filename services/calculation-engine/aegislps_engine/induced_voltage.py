"""IEC 62305-4:2024 Annex H — induced voltage U_i in SPD-protected circuits.

Annex H is the method Clause C.2.3.5 points at: the induced overvoltage U_i in the
loop between the equipment and the closest SPD upstream adds to U_p/f and therefore
reduces the protection efficiency of the SPD. Until this module existed, ``U_i`` was
an unquestioned caller-supplied number in ``spd_coordination.EquipmentWithstand``.

Implemented verbatim from the bundled primary source ``docs/62305-4-2024.md``
(Annex H, lines 4331-4500):

* H.2  Direct flashes to the structure (source of damage S1), Eq. (H.1):
      U_i1 = 0,7 * h * k_c * k_s2 * l_eq
      h    = 0,8 * ln[(d + w)/d] * I        kV/m  (I in kA, d and w in m)
      l'   = l_o * w * ln[(d + l_o)/d] / [l_o * ln[(d + w)/d]]
      l_eq = l_p + l'
* H.3  Flashes near the structure (S2), Eq. (H.2):
      U_i2 = k_s1 * k_s2 * S * q,   S = (l_p + l_o) * w        (may be * C_e)
* H.4  Flashes to the service (S3), Eq. (H.3):
      U_i3 = 0,7 * k_s1 * k_s2 * h * l_eq
      with l_eq = l_p + l_o as printed in H.4 — audit F-09: this differs from
      H.2's l_eq = l_p + l', and H.4's own symbol list still defines l_o'.
      Each clause's printed equation is applied as written (l_eq_s3 exposed
      separately) and the inconsistency is disclosed in the result notes.

Tables:
* H.1 q (kV/m^2 per LPL):  I = 10, II = 7,5, III/IV = 5; also q = 1/sqrt(P)
* H.2 k_c from the number of down conductors (unshielded structure):
      1 -> 1,0 ; 2 -> 0,66 ; >=3 -> 0,44
      (shielded structure: k_c = K_S1/2, half the grid-like-shield coefficient —
      D-005: the pre-fix build used K_S1 without the /2, i.e. 2x conservative)
* H.3 k_s1 = k_s2: no shield 1 ; mesh 0,12*w ; solid (>= 1 mm) 1e-4 ;
      for two or more shields k_s2 is the product of each k_s2 (Table H.3 NOTE);
      the product rule is not defined for k_s1.

The Annex also states the configurations in which h (H.2/H.4) or q (H.3) may be
taken as ZERO. Those are implemented as explicit, disclosed zeroing conditions
rather than as a silent "shielding is good enough" shortcut, and the caller is told
which condition fired.
"""

from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# --------------------------------------------------------------------------------------
# Table H.1 — induced voltage per square metre q (kV/m^2) as a function of LPL
# --------------------------------------------------------------------------------------
TABLE_H1_Q_KV_PER_M2: dict[str, float] = {
    "I": 10.0,
    "II": 7.5,
    "III": 5.0,
    "IV": 5.0,  # Table H.1 lists "III/IV" as one column
}

# Table H.2 — k_c from the number of down conductors (unshielded structure)
TABLE_H2_KC_BY_DOWN_CONDUCTORS: dict[int, float] = {1: 1.0, 2: 0.66}

VALID_LPS_CLASSES_H = ("I", "II", "III", "IV")
VALID_SHIELD_TYPES_H = ("none", "mesh", "solid")

# H.2/H.4: "It is possible to assume h = 0 in the following cases, where:"
#   - structure/zone shield with mesh width w <= 0,1 m
#   - circuit shielded or in a closed metallic duct bonded at both ends
#   - optical fibre cables without metallic elements
#   - live and PE conductor are twisted
#   - the risk assessment does not require an LPS
# H.3: "It is possible to assume q = 0 in the following cases":
#   - structure/zone shield with mesh width w <= 0,1 m
#   - circuit shielded or in a closed metallic duct bonded at both ends
#   - optical fibre cables without metallic elements
#   - live and PE conductor are twisted
#   - the active conductors are in the same cable
# D-006: the q = 0 list does NOT include "the risk assessment does not require
# an LPS" — that condition appears only in the h = 0 list.
_H_ZERO_MESH_LIMIT_M = 0.1


def kc_from_down_conductors(n_down_conductors: int) -> float:
    """IEC 62305-4:2024 Table H.2 (p. 127) — k_c for an unshielded structure."""
    if isinstance(n_down_conductors, bool) or not isinstance(n_down_conductors, int):
        raise ValueError(f"n_down_conductors must be an integer, got {n_down_conductors!r}.")
    if n_down_conductors < 1:
        raise ValueError(f"n_down_conductors must be >= 1, got {n_down_conductors!r}.")
    if n_down_conductors in TABLE_H2_KC_BY_DOWN_CONDUCTORS:
        return TABLE_H2_KC_BY_DOWN_CONDUCTORS[n_down_conductors]
    # Table H.2: ">= 3 -> 0,44" with footnote a: "k_c < 0,44 values are possible
    # (see IEC 62305-3:2024, Annex B)".
    return 0.44


def ks_coefficient(
    shield_type: str, mesh_width_m: float | None = None, n_shields: int = 1
) -> float:
    """IEC 62305-4:2024 Table H.3 (p. 127) — k_s1 and k_s2 for copper shields.

    ``shield_type``: ``"none"`` -> 1 ; ``"mesh"`` -> 0,12 * w ; ``"solid"``
    (thickness >= 1 mm) -> 1e-4. The ``n_shields`` exponent expresses the Table H.3
    NOTE product rule for identical shields; that NOTE covers k_s2 only, so callers
    evaluating k_s1 must leave ``n_shields=1``.
    """
    if not isinstance(shield_type, str) or shield_type not in VALID_SHIELD_TYPES_H:
        raise ValueError(
            f"Unknown shield_type {shield_type!r}; expected one of {VALID_SHIELD_TYPES_H}."
        )
    if isinstance(n_shields, bool) or not isinstance(n_shields, int) or n_shields < 1:
        raise ValueError(f"n_shields must be an integer >= 1, got {n_shields!r}.")

    if shield_type == "none":
        single = 1.0
    elif shield_type == "solid":
        single = 1e-4
    else:
        if mesh_width_m is None:
            raise ValueError("mesh_width_m is required when shield_type == 'mesh'.")
        if isinstance(mesh_width_m, bool) or not isinstance(mesh_width_m, (int, float)):
            raise ValueError(f"mesh_width_m must be a real number, got {mesh_width_m!r}.")
        w = float(mesh_width_m)
        if not math.isfinite(w) or w <= 0.0:
            raise ValueError(f"mesh_width_m must be finite and > 0, got {mesh_width_m!r}.")
        single = 0.12 * w

    return float(single**n_shields)


class InducedVoltageInput(BaseModel):
    """Inputs for the IEC 62305-4:2024 Annex H induced-voltage evaluation.

    All lengths in metres, currents in kA, voltages in kV (matching Annex H, whose
    ``h`` is quoted in kV/m for I in kA).
    """

    model_config = ConfigDict(allow_inf_nan=False)

    lps_class: str = "III"

    # --- circuit geometry (Figure H.1) ---
    circuit_vertical_length_m: float = Field(gt=0.0)  # l_p
    circuit_horizontal_length_m: float = Field(gt=0.0)  # l_o
    mesh_width_m: float = Field(gt=0.0)  # w
    distance_to_down_conductor_m: float = Field(gt=0.0)  # d (H.2, H.4)

    # --- lightning current (H.2 / H.4) ---
    # Default: LPL I subsequent-stroke peak current from IEC 62305-1:2024 Table 3
    # (the subsequent strokes drive the steepness, hence the induction).
    inducing_current_ka: float = 50.0

    # --- coefficients ---
    n_down_conductors: int = 1
    # Legacy single-shield declaration used for BOTH k_s1 and k_s2 roles when
    # the separate structure/circuit declarations below are omitted (disclosed
    # in the result notes — D-007).
    shield_type: str = "none"
    shield_mesh_width_m: float | None = None
    n_shields: int = 1  # identical shields in cascade for k_s2 only (Table H.3 NOTE)
    # Explicit role-separated shields (D-007): k_s1 = grid-like shield on the
    # structure (Table H.3, used in Eqs H.2/H.3); k_s2 = screening of shields
    # internal to the structure (used in Eqs H.1/H.2/H.3).  None -> fall back
    # to shield_type / shield_mesh_width_m above.
    structure_shield_type: str | None = None
    structure_shield_mesh_width_m: float | None = None
    circuit_shield_type: str | None = None
    circuit_shield_mesh_width_m: float | None = None

    # --- H.3 loop area factor (optional) ---
    environment_factor_ce: float = 1.0

    # --- zeroing conditions stated in Annex H ---
    zone_mesh_width_m: float | None = None  # <= 0,1 m -> h = 0 / q = 0
    circuit_shielded_bonded_both_ends: bool = False
    fibre_without_metal: bool = False
    live_and_pe_twisted: bool = False
    active_conductors_same_cable: bool = False
    lps_required_by_risk_assessment: bool = True

    @field_validator(
        "circuit_vertical_length_m",
        "circuit_horizontal_length_m",
        "mesh_width_m",
        "distance_to_down_conductor_m",
        "inducing_current_ka",
        "environment_factor_ce",
        mode="before",
    )
    @classmethod
    def _reject_bool(cls, v):
        if isinstance(v, bool):
            raise ValueError("Boolean is not valid for a numeric Annex H parameter.")
        return v

    @model_validator(mode="after")
    def _validate(self) -> InducedVoltageInput:
        if self.lps_class not in VALID_LPS_CLASSES_H:
            raise ValueError(
                f"Unknown lps_class {self.lps_class!r}; expected one of {VALID_LPS_CLASSES_H}."
            )
        if not math.isfinite(self.inducing_current_ka) or self.inducing_current_ka <= 0.0:
            raise ValueError(
                f"inducing_current_ka must be finite and > 0, got {self.inducing_current_ka!r}."
            )
        if self.environment_factor_ce <= 0.0:
            raise ValueError(
                f"environment_factor_ce must be > 0, got {self.environment_factor_ce!r}."
            )
        if self.shield_type not in VALID_SHIELD_TYPES_H:
            raise ValueError(
                f"Unknown shield_type {self.shield_type!r}; expected one of {VALID_SHIELD_TYPES_H}."
            )
        if self.shield_type == "mesh" and self.shield_mesh_width_m is None:
            raise ValueError("shield_mesh_width_m is required when shield_type == 'mesh'.")
        for role, rtype, rmesh in (
            (
                "structure_shield_type",
                self.structure_shield_type,
                self.structure_shield_mesh_width_m,
            ),
            ("circuit_shield_type", self.circuit_shield_type, self.circuit_shield_mesh_width_m),
        ):
            if rtype is None:
                continue
            if rtype not in VALID_SHIELD_TYPES_H:
                raise ValueError(
                    f"Unknown {role} {rtype!r}; expected one of {VALID_SHIELD_TYPES_H}."
                )
            if rtype == "mesh" and rmesh is None:
                raise ValueError(
                    f"{role.replace('_type', '_mesh_width_m')} is required when {role} == 'mesh'."
                )
            if rmesh is not None and (
                isinstance(rmesh, bool) or not math.isfinite(rmesh) or rmesh <= 0.0
            ):
                raise ValueError(
                    f"{role.replace('_type', '_mesh_width_m')} must be finite and > 0."
                )
        if self.zone_mesh_width_m is not None and (
            not math.isfinite(self.zone_mesh_width_m) or self.zone_mesh_width_m <= 0.0
        ):
            raise ValueError(
                f"zone_mesh_width_m must be finite and > 0, got {self.zone_mesh_width_m!r}."
            )
        return self


class InducedVoltageResult(BaseModel):
    """Annex H results for the three sources of damage."""

    u_i1_kv: float  # H.2 direct flashes to the structure (S1)
    u_i2_kv: float  # H.3 flashes near the structure (S2)
    u_i3_kv: float  # H.4 flashes to the service (S3)
    h_kv_per_m: float  # induced voltage per metre, Eq. (H.1)/(H.3)
    l_eq_m: float  # H.2 equivalent length l_eq = l_p + l' (used by U_i1)
    l_eq_s3_m: float  # H.4 equivalent length l_eq = l_p + l_o (used by U_i3, F-09)
    l_prime_m: float  # l' (horizontal-circuit equivalent length)
    loop_area_m2: float  # S = (l_p + l_o) * w
    kc: float
    ks1: float
    ks2: float
    h_zeroed: bool
    q_zeroed: bool
    notes: list[str] = Field(default_factory=list)

    @property
    def u_i_max_kv(self) -> float:
        """Worst (largest) of the three induced voltages — the value to use for C.1."""
        return max(self.u_i1_kv, self.u_i2_kv, self.u_i3_kv)


class InducedVoltageEngine:
    """IEC 62305-4:2024 Annex H induced-voltage calculator (informative method)."""

    @staticmethod
    def evaluate(inp: InducedVoltageInput) -> InducedVoltageResult:
        notes: list[str] = []

        # ---- Annex H zeroing conditions -------------------------------------------
        # h = 0 cases (H.2 / H.4)
        h_zero_reasons: list[str] = []
        if inp.zone_mesh_width_m is not None and inp.zone_mesh_width_m <= _H_ZERO_MESH_LIMIT_M:
            h_zero_reasons.append(
                f"shielded structure/zone with mesh width {inp.zone_mesh_width_m:g} m "
                f"<= {_H_ZERO_MESH_LIMIT_M:g} m"
            )
        if inp.circuit_shielded_bonded_both_ends:
            h_zero_reasons.append(
                "circuit shielded / in a closed metallic duct bonded at both ends"
            )
        if inp.fibre_without_metal:
            h_zero_reasons.append("optical fibre cable without metallic elements")
        if inp.live_and_pe_twisted:
            h_zero_reasons.append("live and PE conductors twisted")
        if not inp.lps_required_by_risk_assessment:
            h_zero_reasons.append("risk assessment does not require an LPS")

        # q = 0 cases (H.3): the shielding conditions from the h list PLUS
        # "active conductors in the same cable", but EXCLUDING the no-LPS
        # condition (D-006 — that condition belongs to the h = 0 list only).
        q_zero_reasons: list[str] = []
        if inp.zone_mesh_width_m is not None and inp.zone_mesh_width_m <= _H_ZERO_MESH_LIMIT_M:
            q_zero_reasons.append(
                f"shielded structure/zone with mesh width {inp.zone_mesh_width_m:g} m "
                f"<= {_H_ZERO_MESH_LIMIT_M:g} m"
            )
        if inp.circuit_shielded_bonded_both_ends:
            q_zero_reasons.append(
                "circuit shielded / in a closed metallic duct bonded at both ends"
            )
        if inp.fibre_without_metal:
            q_zero_reasons.append("optical fibre cable without metallic elements")
        if inp.live_and_pe_twisted:
            q_zero_reasons.append("live and PE conductors twisted")
        if inp.active_conductors_same_cable:
            q_zero_reasons.append("active conductors in the same cable")

        h_zeroed = len(h_zero_reasons) > 0
        q_zeroed = len(q_zero_reasons) > 0
        if h_zeroed:
            notes.append("Annex H: h taken as 0 because " + "; ".join(h_zero_reasons) + ".")
        if q_zeroed:
            notes.append("Annex H: q taken as 0 because " + "; ".join(q_zero_reasons) + ".")

        # ---- coefficients ---------------------------------------------------------
        # D-007: k_s1 (grid-like shield on the structure, H.2/H.3 eqs) and k_s2
        # (screening of shields internal to the structure) are distinct roles.
        # The legacy single ``shield_type`` input serves both roles only when
        # the caller does not declare them separately; that fallback is disclosed.
        structure_shield_type = inp.structure_shield_type or inp.shield_type
        structure_mesh = (
            inp.structure_shield_mesh_width_m
            if inp.structure_shield_type is not None
            else inp.shield_mesh_width_m
        )
        circuit_shield_type = inp.circuit_shield_type or inp.shield_type
        circuit_mesh = (
            inp.circuit_shield_mesh_width_m
            if inp.circuit_shield_type is not None
            else inp.shield_mesh_width_m
        )
        if inp.structure_shield_type is None and inp.circuit_shield_type is None:
            notes.append(
                "D-007: no separate structure/circuit shield declared; the single "
                "shield_type input is used for BOTH k_s1 and k_s2 roles."
            )
        # D-024: the Table H.3 NOTE defines the multi-shield product for k_S2 only,
        # so n_shields must not attenuate k_S1 (the single grid-like shield on the
        # structure).
        ks1 = ks_coefficient(structure_shield_type, structure_mesh, 1)
        ks2 = ks_coefficient(circuit_shield_type, circuit_mesh, inp.n_shields)
        if inp.n_shields > 1:
            notes.append(
                f"Table H.3 NOTE: n_shields = {inp.n_shields} applied to k_s2 only; "
                "k_s1 is the single structure shield."
            )

        # D-023: Table H.2 selects k_c from whether the STRUCTURE is shielded, so it
        # must follow the resolved structure-shield role, not the legacy shield_type.
        if structure_shield_type == "none":
            kc = kc_from_down_conductors(inp.n_down_conductors)
        else:
            # Table H.2: for a shieldED structure k_c = K_S1/2 (D-005: the
            # pre-fix build omitted the /2, doubling k_c and thus U_i1).
            kc = ks1 / 2.0
            notes.append(
                f"Annex H Table H.2: shielded structure -> k_c = K_S1/2 = {kc:.6g} "
                "(Table H.3 K_S1 value halved)."
            )

        d = float(inp.distance_to_down_conductor_m)
        w = float(inp.mesh_width_m)
        l_p = float(inp.circuit_vertical_length_m)
        l_o = float(inp.circuit_horizontal_length_m)

        # ---- Eq. (H.1) geometry ---------------------------------------------------
        # h = 0,8 * ln[(d + w)/d] * I     [kV/m] for I in kA
        h_kv_per_m = (
            0.0 if h_zeroed else 0.8 * math.log((d + w) / d) * float(inp.inducing_current_ka)
        )

        # l' = l_o * w * ln[(d + l_o)/d] / [l_o * ln[(d + w)/d]]
        #    = w * ln[(d + l_o)/d] / ln[(d + w)/d]     (the l_o cancels)
        denom = math.log((d + w) / d)
        l_prime = 0.0
        if denom > 0.0 and l_o > 0.0:
            l_prime = w * math.log((d + l_o) / d) / denom
        l_eq = l_p + l_prime

        # ---- H.2: direct flashes to the structure, Eq. (H.1) ----------------------
        u_i1 = 0.7 * h_kv_per_m * kc * ks2 * l_eq

        # ---- H.3: flashes near the structure, Eq. (H.2) ---------------------------
        loop_area = (l_p + l_o) * w
        if q_zeroed:
            u_i2 = 0.0
        else:
            q = TABLE_H1_Q_KV_PER_M2[inp.lps_class]
            u_i2 = ks1 * ks2 * loop_area * q * float(inp.environment_factor_ce)
        if inp.environment_factor_ce != 1.0:
            notes.append(
                f"H.3: environment factor C_e = {inp.environment_factor_ce:g} applied "
                "(Annex H NOTE permits U_i2 to be multiplied by C_e)."
            )

        # ---- H.4: flashes to the service, Eq. (H.3) -------------------------------
        # F-09: H.4 prints l_eq = l_p + l_o (its symbol list still defines l_o').
        # Apply H.4's own printed equation; do not reuse H.2's l_p + l'.
        l_eq_s3 = l_p + l_o
        u_i3 = 0.7 * ks1 * ks2 * h_kv_per_m * l_eq_s3
        if abs(l_eq_s3 - l_eq) > 1e-12:
            notes.append(
                "Annex H printed inconsistency (F-09): H.2 defines l_eq = l_p + l' "
                f"({l_eq:.6g} m here) while H.4 prints l_eq = l_p + l_o "
                f"({l_eq_s3:.6g} m here) yet still defines l_o' in its symbol list. "
                "U_i1 uses the H.2 length and U_i3 the H.4 length, each as printed; "
                "both lengths are reported (l_eq_m, l_eq_s3_m)."
            )

        notes.append(
            "Annex H is INFORMATIVE. Clause C.2.3.5 also permits evaluation by Clause A.5 "
            "or disregarding U_i where spatial/line shielding is provided."
        )

        return InducedVoltageResult(
            u_i1_kv=float(u_i1),
            u_i2_kv=float(u_i2),
            u_i3_kv=float(u_i3),
            h_kv_per_m=float(h_kv_per_m),
            l_eq_m=float(l_eq),
            l_eq_s3_m=float(l_eq_s3),
            l_prime_m=float(l_prime),
            loop_area_m2=float(loop_area),
            kc=float(kc),
            ks1=float(ks1),
            ks2=float(ks2),
            h_zeroed=h_zeroed,
            q_zeroed=q_zeroed,
            notes=notes,
        )
