"""IEC 62305-4:2024 Clause C.2.6 multi-service SPD/topology assessment.

Clause C.2.6 contains two distinct engineering checks:

1. When SPDs are required on power services, protect every other metallic service
   connected to the same equipment unless the service originates inside the structure
   or enters through an isolation interface (in those cases an additional SPD may not
   be required).
2. Services on different ports of one equipment item must not terminate on different
   earthing-system points unless one of the listed equipotential/shielding/bonding/
   multiservice-SPD provisions is in place.

The standard describes physical installation facts, not geometry that this engine can
infer. Inputs therefore use explicit, validated attestations. The result identifies
which stated exception supports the topology and never represents an attestation as an
independent inspection or transient-impedance measurement.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_STRESS_SOURCES = ("S1", "S3")


class ServicePortInput(BaseModel):
    """A metallic or non-metallic service terminating at one equipment port."""

    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    port_id: str
    service_type: Literal["power", "telecommunication", "signal", "other"]
    metallic: bool
    earthing_point_id: str | None = None
    originates_inside_structure: bool = False
    enters_via_isolation_interface: bool = False
    spd_installed: bool = False
    shield_or_duct_bonded_between_bonding_bar_and_equipment_earth: bool = False

    @field_validator("port_id", mode="before")
    @classmethod
    def _validate_port_id(cls, value: object) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("port_id must be a non-empty string.")
        return value

    @field_validator("earthing_point_id", mode="before")
    @classmethod
    def _validate_earthing_point_id(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError("earthing_point_id must be a non-empty string or None.")
        return value

    @field_validator(
        "metallic",
        "originates_inside_structure",
        "enters_via_isolation_interface",
        "spd_installed",
        "shield_or_duct_bonded_between_bonding_bar_and_equipment_earth",
        mode="before",
    )
    @classmethod
    def _require_boolean_attestation(cls, value: object) -> bool:
        if not isinstance(value, bool):
            raise ValueError("service topology attestation fields must be booleans.")
        return value

    @model_validator(mode="after")
    def _validate_earthing_point(self) -> ServicePortInput:
        if self.metallic and self.earthing_point_id is None:
            raise ValueError(
                "earthing_point_id is required for a metallic service port; use an explicit "
                "identifier for the actual bonding/earthing point."
            )
        if not self.metallic and self.earthing_point_id is not None:
            raise ValueError(
                "earthing_point_id must be None for a non-metallic service port."
            )
        if (
            self.shield_or_duct_bonded_between_bonding_bar_and_equipment_earth
            and not self.metallic
        ):
            raise ValueError(
                "shield/duct bonding evidence cannot be asserted for a non-metallic service."
            )
        return self


class MultiServiceSPDInput(BaseModel):
    """Validated topology and evidence inputs for IEC 62305-4 Clause C.2.6."""

    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    equipment_id: str
    ports: list[ServicePortInput] = Field(min_length=2)
    earthing_points_equipotentially_bonded: bool = False
    single_conductor_bonding_between_points_provided: bool = False
    single_conductor_bonding_inadequate_for_transient_equalization: bool = False
    ring_electrode_connected_to_structure_reinforcement: bool = False
    multiservice_spd_installed_between_ports: bool = False
    multiservice_spd_withstands_sources: list[Literal["S1", "S3"]] = Field(
        default_factory=list
    )
    required_multiservice_spd_stress_sources: list[Literal["S1", "S3"]] = Field(
        default_factory=lambda: ["S1", "S3"], min_length=1
    )

    @field_validator("equipment_id", mode="before")
    @classmethod
    def _validate_equipment_id(cls, value: object) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("equipment_id must be a non-empty string.")
        return value

    @field_validator(
        "earthing_points_equipotentially_bonded",
        "single_conductor_bonding_between_points_provided",
        "single_conductor_bonding_inadequate_for_transient_equalization",
        "ring_electrode_connected_to_structure_reinforcement",
        "multiservice_spd_installed_between_ports",
        mode="before",
    )
    @classmethod
    def _require_boolean_attestation(cls, value: object) -> bool:
        if not isinstance(value, bool):
            raise ValueError("C.2.6 evidence fields must be boolean attestations.")
        return value

    @field_validator(
        "multiservice_spd_withstands_sources",
        "required_multiservice_spd_stress_sources",
    )
    @classmethod
    def _validate_stress_source_list(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("stress-source lists must not contain duplicates.")
        if any(source not in _STRESS_SOURCES for source in value):
            raise ValueError(f"stress sources must be selected from {_STRESS_SOURCES}.")
        return value

    @model_validator(mode="after")
    def _validate_topology(self) -> MultiServiceSPDInput:
        port_ids = [port.port_id for port in self.ports]
        if len(port_ids) != len(set(port_ids)):
            raise ValueError("port_id values must be unique for one equipment item.")
        if self.single_conductor_bonding_inadequate_for_transient_equalization and not (
            self.single_conductor_bonding_between_points_provided
        ):
            raise ValueError(
                "single-conductor bonding cannot be declared inadequate unless that "
                "bonding connection is declared provided."
            )
        if self.multiservice_spd_withstands_sources and not (
            self.multiservice_spd_installed_between_ports
        ):
            raise ValueError(
                "multiservice_spd_withstands_sources requires a multiservice SPD to be declared installed."
            )
        if self.multiservice_spd_installed_between_ports and not (
            self.multiservice_spd_withstands_sources
        ):
            raise ValueError(
                "the installed multiservice SPD must have its S1/S3 withstand capability explicitly stated."
            )
        return self


class MultiServiceSPDResult(BaseModel):
    """Clause C.2.6 findings; ``status`` is a screening result, not certification."""

    equipment_id: str
    status: Literal["PASS", "WARNING", "NON_COMPLIANT"]
    power_service_spd_present: bool
    additional_spd_required_on_ports: list[str] = Field(default_factory=list)
    missing_additional_spd_ports: list[str] = Field(default_factory=list)
    distinct_earthing_points: list[str] = Field(default_factory=list)
    different_points_exception_applied: str | None = None
    findings: list[str] = Field(default_factory=list)
    disclosure: str


class MultiServiceSPDEngine:
    """Assess the testable topology provisions in IEC 62305-4:2024 Clause C.2.6."""

    @staticmethod
    def _all_internal_metallic_services_shielded(
        ports: Iterable[ServicePortInput],
    ) -> bool:
        internal_services = [
            port for port in ports if port.metallic and port.originates_inside_structure
        ]
        return bool(internal_services) and all(
            port.shield_or_duct_bonded_between_bonding_bar_and_equipment_earth
            for port in internal_services
        )

    @classmethod
    def evaluate(cls, inputs: MultiServiceSPDInput) -> MultiServiceSPDResult:
        if not isinstance(inputs, MultiServiceSPDInput):
            raise ValueError("inputs must be a validated MultiServiceSPDInput.")

        ports = inputs.ports
        power_spd_present = any(
            port.metallic and port.service_type == "power" and port.spd_installed
            for port in ports
        )
        required_additional: list[str] = []
        missing_additional: list[str] = []
        findings: list[str] = []

        if power_spd_present:
            for port in ports:
                if not port.metallic or port.service_type == "power":
                    continue
                if (
                    port.originates_inside_structure
                    or port.enters_via_isolation_interface
                ):
                    if not port.spd_installed:
                        findings.append(
                            f"Port {port.port_id}: Clause C.2.6 permits that an additional SPD "
                            "may not be required for an internally originating service or an "
                            "external service entering through an isolation interface; confirm "
                            "the actual interface and risk assessment."
                        )
                    continue
                required_additional.append(port.port_id)
                if not port.spd_installed:
                    missing_additional.append(port.port_id)
                    findings.append(
                        f"Port {port.port_id}: metallic {port.service_type} service lacks an "
                        "additional SPD although a power-line SPD is installed (Clause C.2.6)."
                    )

        metallic_ports = [port for port in ports if port.metallic]
        earthing_points = sorted(
            {
                port.earthing_point_id
                for port in metallic_ports
                if port.earthing_point_id is not None
            }
        )
        applied_exception: str | None = None
        if len(earthing_points) > 1:
            exceptions: list[str] = []
            if inputs.earthing_points_equipotentially_bonded:
                exceptions.append(
                    "different earthing points are explicitly attested as equipotentially bonded"
                )
            if cls._all_internal_metallic_services_shielded(ports):
                exceptions.append(
                    "all internal metallic services are shielded/ducted with bonding-bar-to-equipment-earth continuity attested"
                )
            if (
                inputs.single_conductor_bonding_between_points_provided
                and inputs.single_conductor_bonding_inadequate_for_transient_equalization
                and inputs.ring_electrode_connected_to_structure_reinforcement
            ):
                exceptions.append(
                    "single-conductor bonding plus ring-electrode connection to reinforcement is attested"
                )
            if inputs.multiservice_spd_installed_between_ports:
                required = set(inputs.required_multiservice_spd_stress_sources)
                withstand = set(inputs.multiservice_spd_withstands_sources)
                if required <= withstand:
                    exceptions.append(
                        "multiservice SPD between ports is attested to withstand required "
                        + " and ".join(sorted(required))
                        + " event stress"
                    )
                else:
                    findings.append(
                        "Multiservice SPD exception is not established: declared withstand "
                        f"sources {sorted(withstand)} do not cover required sources {sorted(required)}."
                    )
            if exceptions:
                applied_exception = "; ".join(exceptions)
            else:
                findings.append(
                    "Services on different equipment ports terminate at different earthing "
                    "points without a stated Clause C.2.6 exception."
                )

        if missing_additional or (
            len(earthing_points) > 1 and applied_exception is None
        ):
            status: Literal["PASS", "WARNING", "NON_COMPLIANT"] = "NON_COMPLIANT"
        elif findings:
            status = "WARNING"
        else:
            status = "PASS"

        if not power_spd_present:
            findings.append(
                "No SPD on a metallic power service was identified; the additional-SPD rule "
                "for other metallic services is not triggered by this input."
            )

        return MultiServiceSPDResult(
            equipment_id=inputs.equipment_id,
            status=status,
            power_service_spd_present=power_spd_present,
            additional_spd_required_on_ports=required_additional,
            missing_additional_spd_ports=missing_additional,
            distinct_earthing_points=earthing_points,
            different_points_exception_applied=applied_exception,
            findings=findings,
            disclosure=(
                "Clause C.2.6 topology screening uses user-provided installation attestations. "
                "It does not inspect bonding continuity, measure transient impedance, verify "
                "SPD coordination, and does not certify compliance. An electrical protection engineer "
                "must verify the installed topology and the applicability of each exception."
            ),
        )
