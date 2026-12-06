import io

import docx
from aegislps_domain.models import Building, Project, SeparationCalculationResult
from aegislps_reporting.docx_renderer import DOCXReportRenderer


def _project() -> Project:
    return Project(
        name="Result Status Disclosure",
        lps_class="I",
        building=Building(length_m=30, width_m=20, height_m=12, roof_type="flat"),
    )


def _separation_result(
    *, point_id: str, margin_m: float, passed: bool
) -> SeparationCalculationResult:
    return SeparationCalculationResult(
        separation_point_id=point_id,
        required_distance_s_m=max(0.0, 0.5 - margin_m),
        actual_distance_m=0.5,
        pass_compliance=passed,
        safety_margin_m=margin_m,
        lps_class="I",
        ki_used=0.08,
        kc_used=0.44,
        km_used=1.0,
        length_l_m=10.0,
        formula_trace="test calculation only",
    )


def _summary_rows(payload: bytes) -> dict[str, tuple[str, str]]:
    report = docx.Document(io.BytesIO(payload))
    summary = report.tables[1]
    return {row.cells[0].text: (row.cells[2].text, row.cells[3].text) for row in summary.rows[1:]}


def test_missing_report_inputs_are_not_presented_as_successful_engineering_checks():
    rows = _summary_rows(
        DOCXReportRenderer.render_docx_report(
            project=_project(),
            separation_results=[],
        )
    )

    assert rows["Separation Distance (s)"] == (
        "No separation calculation results supplied.",
        "NOT EVALUATED",
    )
    assert rows["Nodal Current Sharing (kc)"][1] == "NOT EVALUATED"
    assert rows["Air-Termination Geometry"][1] == "NOT EVALUATED"
    assert rows["Earthing Resistance (R_dc)"][1] == "NOT EVALUATED"
    assert rows["Touch & Step Potentials"][1] == "NOT EVALUATED"
    all_text = " ".join(text for pair in rows.values() for text in pair)
    assert "COMPLIANT" not in all_text
    assert "PROTECTED" not in all_text
    assert "CONTROLLED" not in all_text
    assert "1.80 ohm" not in all_text


def test_report_summary_uses_all_supplied_results_and_labels_screening_scope():
    rows = _summary_rows(
        DOCXReportRenderer.render_docx_report(
            project=_project(),
            separation_results=[
                _separation_result(point_id="pass", margin_m=0.35, passed=True),
                _separation_result(point_id="fail", margin_m=-0.10, passed=False),
            ],
            nodal_result={"converged": True},
            earthing_result={"stationary_resistance_r_ohm": 1.45},
            optimization_result={
                "coverage_percentage": 80.0,
                "coverage_basis": "finite user-supplied target coordinates",
            },
        )
    )

    separation_metric, separation_status = rows["Separation Distance (s)"]
    assert "across 2 supplied result(s)" in separation_metric
    assert "-0.100 m" in separation_metric
    assert separation_status == "CALCULATION FAIL"

    nodal_metric, nodal_status = rows["Nodal Current Sharing (kc)"]
    assert "not a protection-compliance result" in nodal_metric
    assert nodal_status == "SOLVER CONVERGED (NUMERICAL ONLY)"

    air_metric, air_status = rows["Air-Termination Geometry"]
    assert "80% of finite user-supplied target coordinates" in air_metric
    assert "roof coverage and compliance are not verified" in air_metric
    assert air_status == "SCREENING ONLY"

    earthing_metric, earthing_status = rows["Earthing Resistance (R_dc)"]
    assert "1.45 ohm" in earthing_metric
    assert "acceptance criterion not supplied" in earthing_metric
    assert earthing_status == "VALUE REPORTED; CRITERION REQUIRED"

    assert rows["Touch & Step Potentials"][1] == "NOT EVALUATED"
