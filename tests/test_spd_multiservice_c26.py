"""Independent clause-level tests for IEC 62305-4:2024 Clause C.2.6.

Source text: ``docs/62305-4-2024.md`` Clause C.2.6. The standard's C.2.6 prose is
implemented as a topology/evidence screen, not as a voltage or impedance model. Every
exception condition below is an explicit installation attestation; the engine must not
infer bonding, shielding, isolation, or SPD withstand capability from port names.
"""

import pytest
from aegislps_engine.spd_multiservice import (
    MultiServiceSPDEngine,
    MultiServiceSPDInput,
    ServicePortInput,
)
from pydantic import ValidationError


def _port(
    port_id,
    kind,
    *,
    point="BB-A",
    metallic=True,
    inside=False,
    isolation=False,
    spd=False,
    shield_bonded=False,
):
    return {
        "port_id": port_id,
        "service_type": kind,
        "metallic": metallic,
        "earthing_point_id": point if metallic else None,
        "originates_inside_structure": inside,
        "enters_via_isolation_interface": isolation,
        "spd_installed": spd,
        "shield_or_duct_bonded_between_bonding_bar_and_equipment_earth": shield_bonded,
    }


def _input(ports, **kwargs):
    return MultiServiceSPDInput(equipment_id="equipment-1", ports=ports, **kwargs)


def _evaluate(inputs):
    return MultiServiceSPDEngine.evaluate(inputs)


def test_external_metallic_service_requires_its_own_spd_when_power_spd_is_present():
    result = _evaluate(
        _input(
            [
                _port("power", "power", spd=True),
                _port("ethernet", "telecommunication", point="BB-A"),
            ]
        )
    )
    assert result.status == "NON_COMPLIANT"
    assert result.power_service_spd_present is True
    assert result.additional_spd_required_on_ports == ["ethernet"]
    assert result.missing_additional_spd_ports == ["ethernet"]
    assert any("lacks an additional SPD" in item for item in result.findings)


def test_external_metallic_service_with_additional_spd_passes_same_point_case():
    result = _evaluate(
        _input(
            [
                _port("power", "power", spd=True),
                _port("telecom", "telecommunication", spd=True),
            ]
        )
    )
    assert result.status == "PASS"
    assert result.additional_spd_required_on_ports == ["telecom"]
    assert result.missing_additional_spd_ports == []


@pytest.mark.parametrize(
    "service",
    [
        _port("internal", "signal", inside=True),
        _port("isolated", "telecommunication", isolation=True),
    ],
)
def test_internal_or_isolated_service_may_omit_additional_spd_with_review_warning(
    service,
):
    result = _evaluate(_input([_port("power", "power", spd=True), service]))
    assert result.status == "WARNING"
    assert result.additional_spd_required_on_ports == []
    assert result.missing_additional_spd_ports == []
    assert any("may not be required" in item for item in result.findings)


def test_nonmetallic_fibre_port_needs_neither_ground_point_nor_spd():
    result = _evaluate(
        _input(
            [
                _port("power", "power", spd=True),
                _port("fibre", "telecommunication", metallic=False),
            ]
        )
    )
    assert result.status == "PASS"
    assert result.distinct_earthing_points == ["BB-A"]
    assert result.missing_additional_spd_ports == []


def test_additional_service_spd_rule_is_not_triggered_without_power_spd():
    result = _evaluate(
        _input(
            [
                _port("power", "power", spd=False),
                _port("telecom", "telecommunication", spd=False),
            ]
        )
    )
    assert result.power_service_spd_present is False
    assert result.status == "PASS"
    assert result.additional_spd_required_on_ports == []


def test_different_earthing_points_without_a_listed_exception_are_non_compliant():
    result = _evaluate(
        _input(
            [
                _port("power", "power", point="BB-A", spd=True),
                _port("telecom", "telecommunication", point="BB-B", spd=True),
            ]
        )
    )
    assert result.status == "NON_COMPLIANT"
    assert result.distinct_earthing_points == ["BB-A", "BB-B"]
    assert result.different_points_exception_applied is None
    assert any("different earthing points" in item for item in result.findings)


def test_explicit_equipotential_bonding_is_a_clause_c26_exception():
    result = _evaluate(
        _input(
            [
                _port("power", "power", point="BB-A", spd=True),
                _port("telecom", "telecommunication", point="BB-B", spd=True),
            ],
            earthing_points_equipotentially_bonded=True,
        )
    )
    assert result.status == "PASS"
    assert "equipotentially bonded" in result.different_points_exception_applied


def test_internal_shielded_service_is_an_exception_for_different_points():
    result = _evaluate(
        _input(
            [
                _port("power", "power", point="BB-A", spd=True),
                _port(
                    "internal-data",
                    "signal",
                    point="BB-B",
                    inside=True,
                    spd=True,
                    shield_bonded=True,
                ),
            ]
        )
    )
    assert result.status == "PASS"
    assert "shielded/ducted" in result.different_points_exception_applied


def test_unbonded_internal_shield_does_not_grant_the_exception():
    result = _evaluate(
        _input(
            [
                _port("power", "power", point="BB-A", spd=True),
                _port("internal-data", "signal", point="BB-B", inside=True, spd=True),
            ]
        )
    )
    assert result.status == "NON_COMPLIANT"
    assert result.different_points_exception_applied is None


def test_ring_reinforcement_exception_requires_the_inadequate_single_bonding_basis():
    ports = [
        _port("power", "power", point="BB-A", spd=True),
        _port("telecom", "telecommunication", point="BB-B", spd=True),
    ]
    applicable = _evaluate(
        _input(
            ports,
            single_conductor_bonding_between_points_provided=True,
            single_conductor_bonding_inadequate_for_transient_equalization=True,
            ring_electrode_connected_to_structure_reinforcement=True,
        )
    )
    assert applicable.status == "PASS"
    assert "ring-electrode connection" in applicable.different_points_exception_applied

    missing_basis = _evaluate(
        _input(
            ports,
            ring_electrode_connected_to_structure_reinforcement=True,
        )
    )
    assert missing_basis.status == "NON_COMPLIANT"


def test_multiservice_spd_exception_must_cover_the_required_s1_and_s3_stresses():
    ports = [
        _port("power", "power", point="BB-A", spd=True),
        _port("telecom", "telecommunication", point="BB-B", spd=True),
    ]
    sufficient = _evaluate(
        _input(
            ports,
            multiservice_spd_installed_between_ports=True,
            multiservice_spd_withstands_sources=["S1", "S3"],
        )
    )
    assert sufficient.status == "PASS"
    assert "S1 and S3" in sufficient.different_points_exception_applied

    insufficient = _evaluate(
        _input(
            ports,
            multiservice_spd_installed_between_ports=True,
            multiservice_spd_withstands_sources=["S1"],
        )
    )
    assert insufficient.status == "NON_COMPLIANT"
    assert insufficient.different_points_exception_applied is None
    assert any(
        "do not cover required sources" in item for item in insufficient.findings
    )


def test_explicitly_required_s1_only_multiservice_spd_can_use_s1_rated_device():
    result = _evaluate(
        _input(
            [
                _port("power", "power", point="BB-A", spd=True),
                _port("telecom", "telecommunication", point="BB-B", spd=True),
            ],
            multiservice_spd_installed_between_ports=True,
            multiservice_spd_withstands_sources=["S1"],
            required_multiservice_spd_stress_sources=["S1"],
        )
    )
    assert result.status == "PASS"
    assert "S1 event stress" in result.different_points_exception_applied


def test_result_always_discloses_user_attestation_scope():
    result = _evaluate(
        _input([_port("power", "power", spd=True), _port("signal", "signal", spd=True)])
    )
    assert "does not inspect bonding continuity" in result.disclosure
    assert "does not certify compliance" in result.disclosure


@pytest.mark.parametrize("bad", [0, 1, "yes", None])
def test_topology_flags_reject_non_boolean_values(bad):
    with pytest.raises(ValidationError):
        ServicePortInput(
            port_id="power",
            service_type="power",
            metallic=bad,
            earthing_point_id="BB-A",
        )


def test_metallic_port_requires_earthing_point_and_nonmetallic_port_rejects_one():
    with pytest.raises(ValidationError, match="earthing_point_id is required"):
        ServicePortInput(port_id="power", service_type="power", metallic=True)
    with pytest.raises(ValidationError, match="must be None for a non-metallic"):
        ServicePortInput(
            port_id="fibre",
            service_type="telecommunication",
            metallic=False,
            earthing_point_id="BB-A",
        )


def test_invalid_bonding_and_multiservice_spd_evidence_is_rejected():
    ports = [_port("p1", "power"), _port("p2", "signal")]
    with pytest.raises(ValidationError, match="cannot be declared inadequate"):
        _input(
            ports, single_conductor_bonding_inadequate_for_transient_equalization=True
        )
    with pytest.raises(
        ValidationError, match="must have its S1/S3 withstand capability"
    ):
        _input(ports, multiservice_spd_installed_between_ports=True)
    with pytest.raises(ValidationError, match="requires a multiservice SPD"):
        _input(ports, multiservice_spd_withstands_sources=["S1"])


def test_multiservice_spd_required_source_list_cannot_be_empty():
    with pytest.raises(ValidationError):
        _input(
            [_port("p1", "power"), _port("p2", "signal")],
            required_multiservice_spd_stress_sources=[],
        )


def test_duplicate_port_ids_are_rejected():
    with pytest.raises(ValidationError, match="port_id values must be unique"):
        _input([_port("same", "power"), _port("same", "signal")])
