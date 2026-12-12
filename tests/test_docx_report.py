import io

import docx
from aegislps_domain.models import Building, Project, SeparationCalculationResult
from aegislps_reporting.docx_renderer import DOCXReportRenderer


def test_generate_formal_docx_report():
    project = Project(
        name="Nuclear Facility Lightning Protection",
        lps_class="I",
        building=Building(length_m=50, width_m=30, height_m=20, roof_type="flat"),
    )
    results = [
        SeparationCalculationResult(
            separation_point_id="sp-1",
            required_distance_s_m=0.850,
            actual_distance_m=1.200,
            pass_compliance=True,
            safety_margin_m=0.350,
            lps_class="I",
            ki_used=0.08,
            kc_used=0.5,
            km_used=1.0,
            length_l_m=20.0,
            formula_trace="s = 0.08 * (0.5 / 1.0) * 20.0 = 0.800m",
        )
    ]
    earthing_info = {
        "actual_effective_length_m": 120.0,
        "stationary_resistance_r_ohm": 1.45,
        "impulse_impedance_z_ohm": 0.98,
    }

    docx_bytes = DOCXReportRenderer.render_docx_report(
        project=project, separation_results=results, earthing_result=earthing_info
    )

    assert isinstance(docx_bytes, bytes)
    assert len(docx_bytes) > 5000

    # Parse generated docx with python-docx
    doc = docx.Document(io.BytesIO(docx_bytes))
    [p.text for p in doc.paragraphs if p.text]
    full_text = " ".join([p.text for p in doc.paragraphs])

    assert "LIGHTNING PROTECTION SYSTEM (LPS)" in full_text
    assert "Nuclear Facility Lightning Protection" in full_text
    assert (
        len(doc.tables) >= 4
    )  # Meta table, Summary table, Separation table, BOM table, Schedule table


def test_docx_report_discloses_bonding_network_exemption_without_fake_coefficients():
    project = Project(
        name="Bonding Network Exemption Report",
        lps_class="I",
        building=Building(length_m=20, width_m=10, height_m=15, roof_type="flat"),
        bonding_network_iec_62305_4_5_3_installed=True,
    )
    result = SeparationCalculationResult(
        separation_point_id="sp-bonded",
        required_distance_s_m=0.0,
        actual_distance_m=0.25,
        pass_compliance=True,
        safety_margin_m=0.25,
        lps_class="I",
        ki_used=None,
        kc_used=None,
        km_used=None,
        length_l_m=0.0,
        formula_trace=(
            "Clause 6.3.1 bonding-network case applied: user attests the IEC 62305-4 "
            "Clause 5.3 network; installation conformity is not independently verified."
        ),
        status="WARNING",
    )
    data = DOCXReportRenderer.render_docx_report(
        project=project,
        separation_results=[result],
        earthing_result={
            "actual_effective_length_m": 0.0,
            "stationary_resistance_r_ohm": 0.0,
            "impulse_impedance_z_ohm": 0.0,
        },
    )
    doc = docx.Document(io.BytesIO(data))
    table_text = " ".join(
        cell.text for table in doc.tables for row in table.rows for cell in row.cells
    )
    paragraph_text = " ".join(paragraph.text for paragraph in doc.paragraphs)
    assert "N/A (bonding-network exemption; WARNING)" in table_text
    assert "not independently verified" in paragraph_text


def test_d014_d015_integrity_seal_and_provenance_block():
    """D-014: no fabricated checksum; D-015: provenance section + no stale
    prototype disclaimer."""
    project = Project(
        name="Provenance Check",
        lps_class="II",
        building=Building(length_m=30, width_m=20, height_m=15, roof_type="flat"),
    )
    results = [
        SeparationCalculationResult(
            separation_point_id="sp-1",
            required_distance_s_m=0.500,
            actual_distance_m=1.000,
            pass_compliance=True,
            safety_margin_m=0.500,
            lps_class="II",
            ki_used=0.06,
            kc_used=0.5,
            km_used=1.0,
            length_l_m=20.0,
            formula_trace="s = 0.06 * (0.5 / 1.0) * 20.0 = 0.600m",
        )
    ]

    # (a) No checksum supplied -> "NOT COMPUTED", never a fabricated digest.
    data_plain = DOCXReportRenderer.render_docx_report(project, results)
    text_plain = " ".join(p.text for p in docx.Document(io.BytesIO(data_plain)).paragraphs)
    assert "NOT COMPUTED" in text_plain
    assert "3a0e5fd34a07fd3d21fbce074f84f612060e7174" not in text_plain
    assert "Engineering Prototype" not in text_plain
    assert "SCOPE NOTICE" in text_plain

    # (b) Supplied checksum + provenance are rendered verbatim.
    data_prov = DOCXReportRenderer.render_docx_report(
        project,
        results,
        checksum="ab" * 32,
        provenance={"Source revision": "deadbeefcafe", "Standards": "IEC 62305-3:2024"},
    )
    text_prov = " ".join(p.text for p in docx.Document(io.BytesIO(data_prov)).paragraphs)
    assert "ab" * 32 in text_prov
    assert "deadbeefcafe" in text_prov
    assert "Input fingerprint" in text_prov
    assert "Provenance & Reproduction" in text_prov
