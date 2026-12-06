"""H7 regression tests: roof-coverage disclosure must reach generated reports.

IEC/engineering basis: the design optimiser evaluates GROUND-REFERENCED (z = 0)
rolling-sphere coverage only. Its coverage percentage is therefore NOT a verified
roof-coverage compliance figure. H7 required that this limitation be surfaced to the
reader wherever optimiser output is used. These tests lock that behaviour in so a
future refactor cannot silently drop the disclosure from a generated report.
"""

from __future__ import annotations

import io
import zipfile

import pytest
from aegislps_domain.models import Building, ConductorNode, Project, SeparationPoint
from aegislps_engine.optimization import ROOF_COVERAGE_VERIFICATION_NOTE
from aegislps_reporting.docx_renderer import DOCXReportRenderer


def _docx_xml(payload: bytes) -> str:
    """Return the raw word/document.xml text of a generated .docx."""
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        return archive.read("word/document.xml").decode("utf-8")


def _project() -> Project:
    return Project(
        project_id="h7-regression",
        name="H7 Regression Project",
        lps_class="I",
        building=Building(length_m=20.0, width_m=10.0, height_m=10.0, roof_type="flat"),
        nodes=[
            ConductorNode(id="n1", x=0.0, y=0.0, z=10.0, node_type="air_termination"),
            ConductorNode(id="n2", x=5.0, y=5.0, z=10.0, node_type="air_termination"),
        ],
        separation_points=[
            SeparationPoint(
                id="sp1",
                name="P1",
                x=0.0,
                y=0.0,
                z=10.0,
                associated_node_id="n1",
                insulation_medium="air",
                physical_distance_m=1.5,
            )
        ],
    )


def _optimization_payload() -> dict:
    return {
        "roof_coverage_verification_note": ROOF_COVERAGE_VERIFICATION_NOTE,
        "coverage_percentage": 80.0,
        "search_method": "simulated_annealing_heuristic",
        "objective_definition": "covered targets minus rod-count penalty; not a Pareto optimum",
        "coverage_basis": "finite_user_supplied_target_coordinates",
        "target_coverage_certified": False,
        "optimality_certified": False,
        "limitations": [
            "Global optimality is not certified.",
            "Continuous roof coverage is not verified.",
        ],
        "selected_rods": [
            {"id": "n1", "x": 0.0, "y": 0.0, "z": 10.0},
            {"id": "n2", "x": 5.0, "y": 5.0, "z": 10.0},
        ],
        "diagnostics": [
            "2 air-termination node(s) taken from the project model.",
            ROOF_COVERAGE_VERIFICATION_NOTE,
        ],
    }


def test_h7_docx_report_discloses_roof_coverage_limitation() -> None:
    """The generated report MUST print the roof-coverage limitation when optimiser data is supplied."""
    payload = DOCXReportRenderer.render_docx_report(
        _project(), [], optimization_result=_optimization_payload()
    )
    xml = _docx_xml(payload)

    assert "6. Air-Termination Design Optimisation" in xml
    # The disclosure wording itself, not just a heading.
    assert "Roof coverage not verified" in xml
    assert "LIMITATION" in xml
    # A reader must be told the result is not a verified compliance figure.
    assert "NOT a roof-coverage" in xml or "independently verified" in xml
    assert "simulated_annealing_heuristic" in xml
    assert "global optimality" in xml.lower()
    assert "finite_user_supplied_target_coordinates" in xml


def test_h7_docx_report_omits_section_without_optimizer_data() -> None:
    """Backward compatibility: with no optimiser data the report has no Section 6 and still builds."""
    payload = DOCXReportRenderer.render_docx_report(_project(), [])
    xml = _docx_xml(payload)

    assert "6. Air-Termination Design Optimisation" not in xml
    # The report is still a valid, non-empty document.
    assert len(payload) > 5000


def test_h7_note_text_matches_engine_constant() -> None:
    """The disclosure text used by the report must be the engine's own constant (single source of truth)."""
    assert "Roof coverage not verified" in ROOF_COVERAGE_VERIFICATION_NOTE
    assert "ground-referenced" in ROOF_COVERAGE_VERIFICATION_NOTE

    payload = DOCXReportRenderer.render_docx_report(
        _project(), [], optimization_result=_optimization_payload()
    )
    assert ROOF_COVERAGE_VERIFICATION_NOTE in _docx_xml(payload)


def test_h7_docx_endpoint_returns_report_with_disclosure() -> None:
    """End-to-end: POST /api/v1/reports/docx must return 200 and a report carrying the disclosure."""
    pytest.importorskip("fastapi")
    from aegislps_api.main import app
    from fastapi.testclient import TestClient

    client = TestClient(app)
    response = client.post(
        "/api/v1/reports/docx",
        json={
            "project_id": "h7-api",
            "name": "H7 API",
            "lps_class": "I",
            "building": {
                "length_m": 20.0,
                "width_m": 10.0,
                "height_m": 10.0,
                "roof_type": "flat",
            },
            "nodes": [
                {
                    "id": "n1",
                    "x": 0.0,
                    "y": 0.0,
                    "z": 10.0,
                    "node_type": "air_termination",
                }
            ],
            "separation_points": [
                {
                    "id": "sp1",
                    "name": "P1",
                    "x": 0.0,
                    "y": 0.0,
                    "z": 10.0,
                    "associated_node_id": "n1",
                    "insulation_medium": "air",
                    "physical_distance_m": 1.5,
                }
            ],
        },
    )

    assert response.status_code == 200
    xml = _docx_xml(response.content)
    assert "6. Air-Termination Design Optimisation" in xml
    assert "Roof coverage not verified" in xml
