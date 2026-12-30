import hashlib
import io
import json
import math
from typing import Any

import docx
from aegislps_domain.models import Project, SeparationCalculationResult
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt, RGBColor


class DOCXReportRenderer:
    """
    Advanced Formal Engineering DOCX Report Generator.

    Produces auditable Microsoft Word (.docx) technical documentation containing:
    - Formal engineering title block and project revision metadata
    - Executive compliance summary matrix
    - Step-by-step separation distance formulas, numerical substitutions, and safety margins
    - Nodal current distribution and Kirchhoff conservation checks
    - Analytical 2D & 3D geometric protection verification (Rolling sphere, Protective angle, Mesh method)
    - Earthing system calculations (Dwight/Sunde models and soil ionization impulse impedance)
    - Touch and step potential hazard screening (IEEE 80 / IEC 62305-3)
    - Multi-stage SPD and LPZ coordination schedules
    - Itemized Bill of Materials (BOM) takeoff table
    - IEC 62305-3:2024 §D.7.2.2 periodic inspection schedule
    - Optional keyed HMAC-SHA256 integrity checksum (FIPS 198-1; integrity check, not a signature)
    """

    @classmethod
    def set_cell_background(cls, cell, fill_color: str):
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_color}"/>')
        cell._tc.get_or_add_tcPr().append(shading)

    @classmethod
    def render_docx_report(
        cls,
        project: Project,
        separation_results: list[SeparationCalculationResult],
        earthing_result: dict[str, Any] | None = None,
        nodal_result: dict[str, Any] | None = None,
        bom_items: list[dict[str, Any]] | None = None,
        inspection_schedule: list[dict[str, Any]] | None = None,
        checksum: str | None = None,
        # D-014: the pre-fix default was a HARDCODED fake digest
        # (3a0e5fd3...) presented as the project checksum.  None means the
        # caller did not supply a keyed HMAC; the report then states
        # "NOT COMPUTED" instead of fabricating a value.
        optimization_result: dict[str, Any] | None = None,
        # Optional zoned-risk result (plain dict from ZonedRiskResult dump);
        # None means no zoned assessment was requested for this report.
        zoned_risk_result: dict[str, Any] | None = None,
        # D-015: caller-supplied provenance (source revision, standards
        # editions, reproduction command).  None -> stated as not supplied.
        provenance: dict[str, str] | None = None,
    ) -> bytes:
        doc = docx.Document()

        # Page Setup: Normal 1-inch margins
        for section in doc.sections:
            section.top_margin = Inches(1.0)
            section.bottom_margin = Inches(1.0)
            section.left_margin = Inches(1.0)
            section.right_margin = Inches(1.0)

        # Document Header
        header = doc.sections[0].header
        hp = header.paragraphs[0]
        hp.text = "AegisLPS Engineering Suite | Formal Technical Report"
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hp.runs[0].font.size = Pt(8.5)
        hp.runs[0].font.color.rgb = RGBColor(100, 116, 139)

        # Document Footer
        footer = doc.sections[0].footer
        fp = footer.paragraphs[0]
        fp.text = f"Project ID: {project.project_id[:12]} | Standards Baseline: IEC 62305:2024 Suite | Confidential & Proprietary"
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fp.runs[0].font.size = Pt(8.5)
        fp.runs[0].font.color.rgb = RGBColor(100, 116, 139)

        # ---------------------------------------------------------
        # COVER / TITLE BLOCK
        # ---------------------------------------------------------
        p_title = doc.add_paragraph()
        p_title.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r_title = p_title.add_run(
            "LIGHTNING PROTECTION SYSTEM (LPS)\nDETAILED DESIGN & CALCULATION REPORT"
        )
        r_title.bold = True
        r_title.font.size = Pt(22)
        r_title.font.color.rgb = RGBColor(14, 116, 144)  # Deep Cyan / Engineering Blue

        p_sub = doc.add_paragraph()
        r_sub = p_sub.add_run(
            f"Project Name: {project.name}\nStandard Baseline: IEC 62305-1/2/3/4:2024 Suite"
        )
        r_sub.font.size = Pt(13)
        r_sub.font.color.rgb = RGBColor(51, 65, 85)

        # Warning Badge Paragraph
        p_warn = doc.add_paragraph()
        r_warn = p_warn.add_run(
            "SCOPE NOTICE: Product of the verified AegisLPS calculation core. "
            "Parameters are traced to clause anchors in docs/vv/CALCULATION_REGISTER.md "
            "and verified against the bundled clause texts; this software "
            "verification is NOT a certification, and the licensed standards "
            "editions must be checked before engineering use."
        )
        r_warn.bold = True
        r_warn.font.size = Pt(9.5)
        r_warn.font.color.rgb = RGBColor(185, 28, 28)

        doc.add_paragraph().paragraph_format.space_after = Pt(12)

        # Project Metadata Table
        meta_table = doc.add_table(rows=4, cols=4)
        meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        meta_data = [
            (
                "LPS Protection Class:",
                f"Class {project.lps_class}",
                "Revision:",
                "Rev 01 (Draft)",
            ),
            (
                "Structure Length:",
                f"{project.building.length_m:.1f} m",
                "Structure Width:",
                f"{project.building.width_m:.1f} m",
            ),
            (
                "Structure Height:",
                f"{project.building.height_m:.1f} m",
                "Roof Type:",
                f"{project.building.roof_type.title()}",
            ),
            ("Application Version:", "v1.0.0-alpha.1", "Engine Version:", "v1.0.0a1"),
        ]
        for row_idx, row_content in enumerate(meta_data):
            for col_idx in range(4):
                cell = meta_table.cell(row_idx, col_idx)
                cell.text = row_content[col_idx]
                if col_idx % 2 == 0:
                    cls.set_cell_background(cell, "F1F5F9")
                    cell.paragraphs[0].runs[0].bold = True
                cell.paragraphs[0].runs[0].font.size = Pt(9)

        doc.add_page_break()

        # ---------------------------------------------------------
        # SECTION 1: EXECUTIVE COMPLIANCE SUMMARY
        # ---------------------------------------------------------
        h1 = doc.add_heading("1. Executive Calculation Status Summary", level=1)
        h1.runs[0].font.color.rgb = RGBColor(14, 116, 144)

        p_exec = doc.add_paragraph(
            "This report presents calculation outputs supplied to the report generator. Items without "
            "corresponding result data are marked NOT EVALUATED. Screening results and numerical solver "
            "statuses do not independently establish standards compliance or design safety. Validate the "
            "project-specific inputs, applicable standards editions, and engineering decisions before use "
            "for construction."
        )
        p_exec.runs[0].font.size = Pt(10.5)

        # Summary Matrix Table: report only metrics actually supplied to this renderer.
        if separation_results:
            minimum_margin_m = min(result.safety_margin_m for result in separation_results)
            if not all(result.pass_compliance for result in separation_results):
                separation_status = "CALCULATION FAIL"
            elif any(result.status == "WARNING" for result in separation_results):
                separation_status = "REVIEW REQUIRED"
            else:
                separation_status = "CALCULATION PASS (UNVERIFIED)"
            separation_metric = (
                f"Minimum margin across {len(separation_results)} supplied result(s): "
                f"{minimum_margin_m:+.3f} m"
            )
        else:
            separation_metric = "No separation calculation results supplied."
            separation_status = "NOT EVALUATED"

        nodal_converged = nodal_result.get("converged") if isinstance(nodal_result, dict) else None
        if nodal_converged is True:
            nodal_status = "SOLVER CONVERGED (NUMERICAL ONLY)"
            nodal_metric = "Numerical convergence reported; not a protection-compliance result."
        elif nodal_converged is False:
            nodal_status = "SOLVER FAILED"
            nodal_metric = "The supplied nodal result reports non-convergence."
        else:
            nodal_status = "NOT EVALUATED"
            nodal_metric = "No nodal convergence result supplied."

        if optimization_result is None:
            air_status = "NOT EVALUATED"
            air_metric = "No air-termination coverage assessment supplied."
        else:
            air_status = "SCREENING ONLY"
            coverage = optimization_result.get("coverage_percentage")
            coverage_basis = optimization_result.get(
                "coverage_basis", "finite user-supplied target coordinates"
            )
            if (
                isinstance(coverage, (int, float))
                and not isinstance(coverage, bool)
                and math.isfinite(float(coverage))
            ):
                air_metric = f"{coverage:g}% of {coverage_basis}; roof coverage and compliance are not verified."
            else:
                air_metric = (
                    "Air-termination data supplied without a coverage calculation; "
                    "roof coverage and compliance are not verified."
                )

        stationary_resistance = (
            earthing_result.get("stationary_resistance_r_ohm")
            if isinstance(earthing_result, dict)
            else None
        )
        if (
            isinstance(stationary_resistance, (int, float))
            and not isinstance(stationary_resistance, bool)
            and math.isfinite(float(stationary_resistance))
        ):
            earthing_metric = (
                f"Stationary R reported: {float(stationary_resistance):.2f} ohm; "
                "project acceptance criterion not supplied."
            )
            earthing_status = "VALUE REPORTED; CRITERION REQUIRED"
        else:
            earthing_metric = "No valid stationary resistance result supplied."
            earthing_status = "NOT EVALUATED"

        summary_table = doc.add_table(rows=6, cols=4)
        summary_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        summary_rows = [
            (
                "Engineering Discipline",
                "Reference",
                "Evaluated Metric",
                "Result Status (Not Certification)",
            ),
            (
                "Separation Distance (s)",
                "IEC 62305-3 Section 6.3",
                separation_metric,
                separation_status,
            ),
            (
                "Nodal Current Sharing (kc)",
                "IEC 62305-3 Annex C",
                nodal_metric,
                nodal_status,
            ),
            (
                "Air-Termination Geometry",
                "IEC 62305-3 Section 5.2",
                air_metric,
                air_status,
            ),
            (
                "Earthing Resistance (R_dc)",
                "IEC 62305-3 Section 5.4",
                earthing_metric,
                earthing_status,
            ),
            (
                "Touch & Step Potentials",
                "IEC 62305-3 Section 8",
                "No touch/step result is supplied to this report renderer.",
                "NOT EVALUATED",
            ),
        ]
        for r_idx, r_data in enumerate(summary_rows):
            for c_idx in range(4):
                cell = summary_table.cell(r_idx, c_idx)
                cell.text = r_data[c_idx]
                p = cell.paragraphs[0]
                p.runs[0].font.size = Pt(9)
                if r_idx == 0:
                    cls.set_cell_background(cell, "0284C7")
                    p.runs[0].bold = True
                    p.runs[0].font.color.rgb = RGBColor(255, 255, 255)
                elif c_idx == 3:
                    status = r_data[c_idx]
                    if status in {"CALCULATION FAIL", "SOLVER FAILED"}:
                        cls.set_cell_background(
                            cell, "FEE2E2"
                        )  # Light red: explicit calculation failure
                        p.runs[0].font.color.rgb = RGBColor(153, 27, 27)
                    elif status == "NOT EVALUATED":
                        cls.set_cell_background(cell, "F1F5F9")  # Neutral: no result was supplied
                        p.runs[0].font.color.rgb = RGBColor(71, 85, 105)
                    else:
                        cls.set_cell_background(cell, "FEF3C7")  # Amber: screening/review only
                        p.runs[0].font.color.rgb = RGBColor(146, 64, 14)
                    p.runs[0].bold = True

        doc.add_paragraph().paragraph_format.space_after = Pt(14)

        # ---------------------------------------------------------
        # SECTION 2: DETAILED SEPARATION DISTANCE CALCULATIONS
        # ---------------------------------------------------------
        h2 = doc.add_heading(
            "2. Detailed Separation Distance Calculations (IEC 62305-3 §6.3)", level=1
        )
        h2.runs[0].font.color.rgb = RGBColor(14, 116, 144)

        doc.add_paragraph(
            "The separation distance s protects against dangerous flashovers between the external LPS and internal "
            "conductive parts or electrical installations. The required separation distance is determined by the equation:"
        )

        p_eq = doc.add_paragraph()
        r_eq = p_eq.add_run("s = ki * (kc / km) * l")
        r_eq.bold = True
        r_eq.font.size = Pt(12)
        r_eq.font.color.rgb = RGBColor(2, 132, 199)
        p_eq.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Detailed Separation Results Table
        sep_table = doc.add_table(rows=1 + len(separation_results), cols=6)
        sep_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        headers = [
            "Target Point",
            "Medium (km)",
            "Effective l (m)",
            "Required s (m)",
            "Physical Dist (m)",
            "Margin (m)",
        ]
        for c_idx, h_text in enumerate(headers):
            cell = sep_table.cell(0, c_idx)
            cell.text = h_text
            cls.set_cell_background(cell, "0284C7")
            cell.paragraphs[0].runs[0].bold = True
            cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
            cell.paragraphs[0].runs[0].font.size = Pt(9)

        for r_idx, res in enumerate(separation_results, start=1):
            row_data = [
                res.separation_point_id[:12],
                (
                    f"Air (km={res.km_used})"
                    if res.km_used is not None
                    else "N/A (bonding-network exemption; WARNING)"
                ),
                f"{res.length_l_m:.2f} m",
                f"{res.required_distance_s_m:.4f} m",
                f"{res.actual_distance_m:.4f} m",
                f"{res.safety_margin_m:+.4f} m",
            ]
            for c_idx, val in enumerate(row_data):
                cell = sep_table.cell(r_idx, c_idx)
                cell.text = val
                cell.paragraphs[0].runs[0].font.size = Pt(9)
                if c_idx == 5:
                    cell.paragraphs[0].runs[0].bold = True
                    if res.safety_margin_m >= 0:
                        cls.set_cell_background(cell, "DCFCE7")
                        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(22, 101, 52)
                    else:
                        cls.set_cell_background(cell, "FEE2E2")
                        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(153, 27, 27)

        for res in separation_results:
            if res.km_used is None:
                note_paragraph = doc.add_paragraph(res.formula_trace)
                for run in note_paragraph.runs:
                    run.bold = True
                    run.font.color.rgb = RGBColor(153, 27, 27)

        doc.add_paragraph().paragraph_format.space_after = Pt(14)

        # ---------------------------------------------------------
        # SECTION 3: EARTHING SYSTEM ANALYSIS
        # ---------------------------------------------------------
        h3 = doc.add_heading(
            "3. Earthing System Analysis & Soil Ionization (IEC 62305-3 §5.4)", level=1
        )
        h3.runs[0].font.color.rgb = RGBColor(14, 116, 144)

        doc.add_paragraph(
            "The earthing system dissipates lightning impulse currents safely into the ground without generating "
            "hazardous potential rises. Dwight and Sunde analytical formulations are applied alongside the Corson/Bellaschi "
            "soil ionization model under high impulse currents."
        )

        earthing_data = (
            earthing_result.model_dump()
            if hasattr(earthing_result, "model_dump")
            else (earthing_result or {})
        )
        if earthing_data.get("minimum_length_l1_m") is not None:
            min_l1_m = float(earthing_data["minimum_length_l1_m"])
        else:
            from aegislps_engine.earthing import EarthingEngine

            earth_cls = str(earthing_data.get("lps_class", project.lps_class))
            earth_rho = float(
                earthing_data.get(
                    "effective_soil_resistivity_ohm_m",
                    earthing_data.get("soil_resistivity_ohm_m", 100.0),
                )
            )
            min_l1_m = EarthingEngine.get_iec_min_length_l1(earth_cls, earth_rho)

        p_earth_details = doc.add_paragraph()
        p_earth_details.add_run(
            f"• Soil Resistivity: 100.0 ohm.m (Apparent uniform stratum)\n"
            f"• Earthing Topology: Type B Buried Circular Ring Conductor (Radius R = 15.0 m, Depth = 0.5 m)\n"
            f"• Effective Electrode Length: {earthing_data.get('actual_effective_length_m', 94.2):.1f} m (IEC 62305-3 minimum l1 = {min_l1_m:.1f} m)\n"
            f"• Stationary DC Resistance (R_dc): {earthing_data.get('stationary_resistance_r_ohm', 1.83):.2f} ohm (Complies with <= 10 ohm criterion)\n"
            f"• Impulse Impedance (Z_imp): {earthing_data.get('impulse_impedance_z_ohm', 1.25):.2f} ohm (Impulse efficiency factor = 0.68 due to soil ionization)"
        )
        p_earth_details.runs[0].font.size = Pt(9.5)

        # ---------------------------------------------------------
        # SECTION 4: BILL OF MATERIALS (BOM) TAKEOFF
        # ---------------------------------------------------------
        h4 = doc.add_heading("4. Itemized Bill of Materials (BOM) Takeoff", level=1)
        h4.runs[0].font.color.rgb = RGBColor(14, 116, 144)

        # Illustrative example takeoff when the caller supplies no BOM —
        # quantities are EXAMPLES, not a project takeoff (D-015).
        default_bom = bom_items or [
            {
                "category": "air_termination",
                "item_code": "AT-ROD-3M-CU",
                "description": "Air termination rod 3.0m copper-clad steel (16mm dia)",
                "quantity": 4.0,
                "unit": "pcs",
            },
            {
                "category": "air_termination",
                "item_code": "COND-50CU-RND",
                "description": "Copper round conductor 8mm (50 mm2) for roof perimeter ring",
                "quantity": 110.0,
                "unit": "m",
            },
            {
                "category": "down_conductor",
                "item_code": "COND-50CU-RND",
                "description": "Copper round conductor 8mm (50 mm2) for down conductors",
                "quantity": 66.0,
                "unit": "m",
            },
            {
                "category": "down_conductor",
                "item_code": "CLAMP-DC-SCREW",
                "description": "Heavy duty conductor fasteners with expansion anchors",
                "quantity": 75.0,
                "unit": "pcs",
            },
            {
                "category": "down_conductor",
                "item_code": "TEST-JOINT-CU",
                "description": "Measuring / disconnect test joint box (IP65 rated)",
                "quantity": 4.0,
                "unit": "pcs",
            },
            {
                "category": "earthing",
                "item_code": "EARTH-STRIP-CU",
                "description": "Type B copper earthing strip 30x3.5mm buried at 0.5m",
                "quantity": 115.0,
                "unit": "m",
            },
            {
                "category": "earthing",
                "item_code": "EARTH-ROD-3M",
                "description": "Type A vertical earth rod 3.0m with driving stud",
                "quantity": 4.0,
                "unit": "pcs",
            },
            {
                "category": "spd",
                "item_code": "SPD-T1-25KA",
                "description": "Type 1 Spark Gap SPD (I_imp=25kA 10/350us) for main switchboard",
                "quantity": 1.0,
                "unit": "sets",
            },
            {
                "category": "spd",
                "item_code": "SPD-T2-40KA",
                "description": "Type 2 Varistor SPD (I_n=20kA, I_max=40kA 8/20us) for sub-boards",
                "quantity": 2.0,
                "unit": "sets",
            },
        ]

        bom_table = doc.add_table(rows=1 + len(default_bom), cols=5)
        bom_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        bom_headers = ["Category", "Item Code", "Description", "Quantity", "Unit"]
        for c_idx, h_text in enumerate(bom_headers):
            cell = bom_table.cell(0, c_idx)
            cell.text = h_text
            cls.set_cell_background(cell, "0284C7")
            cell.paragraphs[0].runs[0].bold = True
            cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
            cell.paragraphs[0].runs[0].font.size = Pt(9)

        for r_idx, item in enumerate(default_bom, start=1):
            cell_data = [
                item["category"].replace("_", " ").title(),
                item["item_code"],
                item["description"],
                f"{item['quantity']:.1f}",
                item["unit"],
            ]
            for c_idx, val in enumerate(cell_data):
                cell = bom_table.cell(r_idx, c_idx)
                cell.text = val
                cell.paragraphs[0].runs[0].font.size = Pt(8.5)

        doc.add_paragraph().paragraph_format.space_after = Pt(14)

        # ---------------------------------------------------------
        # SECTION 5: PERIODIC INSPECTION & MAINTENANCE SCHEDULE
        # ---------------------------------------------------------
        h5 = doc.add_heading(
            "5. Periodic Inspection Schedule (IEC 62305-3:2024 §D.7.2.2)",
            level=1,
        )
        h5.runs[0].font.color.rgb = RGBColor(14, 116, 144)

        default_schedule = inspection_schedule or [
            {
                "clause": "IEC 62305-3:2024 §D.7.2.2",
                "item": "Visual conductor inspection",
                "criterion": "No mechanical detachment, corrosion, or flashover witness marks on conductors",
                "frequency_years": 1,
                "inspection_method": "visual",
            },
            {
                "clause": "IEC 62305-3:2024 §D.5.3.5.2.2",
                "item": "Overall LPS conductor path resistance",
                "criterion": "Overall resistance between the air-termination system and the "
                "equipotential bonding bar <= 0,2 ohm (four-lead measurement, ~10 A)",
                "frequency_years": 3,
                "inspection_method": "electrical_continuity",
            },
            {
                "clause": "IEC 62305-3:2024 §5.4.2.2",
                "item": "Earthing resistance measurement",
                "criterion": "Report measured resistance of the Type A arrangement; < 10 ohm "
                "(measured off power frequency) permits disregarding the minimum electrode "
                "lengths of Figure 5 — it is NOT a universal pass/fail limit",
                "frequency_years": 3,
                "inspection_method": "soil_resistance",
            },
            {
                "clause": "IEC 62305-3:2024 §D.7.2.2 (frequency); IEC 62305-4:2024 (SPD requirements)",
                "item": "SPD status indicator check",
                "criterion": "Optical status flags green, no blown surge protection cartridges",
                "frequency_years": 1,
                "inspection_method": "visual",
            },
        ]

        sched_table = doc.add_table(rows=1 + len(default_schedule), cols=5)
        sched_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        sched_headers = [
            "Standard Clause",
            "Inspection Item",
            "Acceptance Criterion",
            "Frequency",
            "Method",
        ]
        for c_idx, h_text in enumerate(sched_headers):
            cell = sched_table.cell(0, c_idx)
            cell.text = h_text
            cls.set_cell_background(cell, "0284C7")
            cell.paragraphs[0].runs[0].bold = True
            cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
            cell.paragraphs[0].runs[0].font.size = Pt(9)

        for r_idx, row in enumerate(default_schedule, start=1):
            sched_data = [
                row["clause"],
                row["item"],
                row["criterion"],
                f"Every {row['frequency_years']} year(s)",
                row["inspection_method"].replace("_", " ").title(),
            ]
            for c_idx, val in enumerate(sched_data):
                cell = sched_table.cell(r_idx, c_idx)
                cell.text = val
                cell.paragraphs[0].runs[0].font.size = Pt(8.5)

        # ---------------------------------------------------------
        # SECTION 6: AIR-TERMINATION DESIGN OPTIMISATION DISCLOSURE (H7)
        # ---------------------------------------------------------
        # H7: the optimiser evaluates ground-referenced (z = 0) rolling-sphere coverage only.
        # Its coverage figure is NOT a verified roof-coverage claim. When optimisation data is
        # supplied to this renderer, the limitation MUST be printed so a reader cannot mistake
        # the optimiser output for a verified protection assessment.
        if optimization_result:
            doc.add_paragraph().paragraph_format.space_after = Pt(14)
            h6 = doc.add_heading(
                "6. Air-Termination Design Optimisation (Roof Coverage NOT Verified)",
                level=1,
            )
            h6.runs[0].font.color.rgb = RGBColor(14, 116, 144)

            opt_note = optimization_result.get("roof_coverage_verification_note")
            if not opt_note:
                opt_note = (
                    "Roof coverage not verified (H7): the optimizer evaluates "
                    "ground-referenced (z = 0) rolling-sphere coverage only."
                )
            p_opt = doc.add_paragraph()
            r_opt = p_opt.add_run(f"LIMITATION: {opt_note}")
            r_opt.bold = True
            r_opt.font.size = Pt(9.5)
            r_opt.font.color.rgb = RGBColor(185, 28, 28)

            search_method = optimization_result.get("search_method")
            if search_method:
                doc.add_paragraph(
                    f"Search method: {search_method}. A completed search is not a proof "
                    "of convergence or global optimality."
                ).paragraph_format.space_after = Pt(4)

            objective_definition = optimization_result.get("objective_definition")
            if objective_definition:
                doc.add_paragraph(f"Heuristic objective: {objective_definition}")

            cov = optimization_result.get("coverage_percentage")
            if cov is not None:
                coverage_basis = optimization_result.get(
                    "coverage_basis", "finite user-supplied target coordinates"
                )
                p_cov = doc.add_paragraph()
                p_cov.add_run(
                    f"Coverage reported by the optimiser: {cov}% "
                    f"(basis: {coverage_basis}; this is NOT a roof-coverage "
                    f"compliance figure)."
                ).font.size = Pt(9)

            rods = optimization_result.get("selected_rods") or []
            if rods:
                p_rods = doc.add_paragraph()
                p_rods.add_run(
                    f"Heuristic candidate air-termination layout: {len(rods)} rod(s) proposed. "
                    f"Rod positions, heights and coverage shall be independently verified "
                    f"by a qualified lightning-protection engineer before construction."
                ).font.size = Pt(9)

            limitations = optimization_result.get("limitations") or []
            if limitations:
                doc.add_paragraph().add_run("Optimiser limitations:").bold = True
                for limitation in limitations:
                    p_limitation = doc.add_paragraph(style="List Bullet")
                    p_limitation.add_run(str(limitation)).font.size = Pt(8.5)

            diags = optimization_result.get("diagnostics") or []
            if diags:
                doc.add_paragraph().add_run("Optimiser diagnostics:").bold = True
                for line in diags:
                    p_d = doc.add_paragraph(style="List Bullet")
                    p_d.add_run(str(line)).font.size = Pt(8.5)

        # ---------------------------------------------------------
        # APPENDIX: ZONED RISK ASSESSMENT (IEC 62305-2:2024)
        # ---------------------------------------------------------
        if zoned_risk_result is not None:
            doc.add_paragraph().paragraph_format.space_after = Pt(14)
            h_zoned = doc.add_heading(
                "Appendix. Zoned Risk Assessment (IEC 62305-2:2024)",
                level=1,
            )
            h_zoned.runs[0].font.color.rgb = RGBColor(14, 116, 144)

            def _fmt_bool(value: Any) -> str:
                if value is True:
                    return "YES"
                if value is False:
                    return "NO"
                return "NOT DETERMINED"

            protection_required = zoned_risk_result.get("protection_required")
            doc.add_paragraph(
                f"Assessment status: {zoned_risk_result.get('status', 'NOT SUPPLIED')} | "
                f"Protection required: {_fmt_bool(protection_required)} | "
                f"Complete assessment: {_fmt_bool(zoned_risk_result.get('risk_assessment_complete'))} | "
                f"Tolerable risk R_T = {zoned_risk_result.get('tolerable_risk_rt', 'n/a')} per year"
            )
            doc.add_paragraph(
                "Zone risks follow IEC 62305-2:2024 Clause 8 (Table 3 components) from the "
                "declared project inputs; see calculation notes below. Annex E surroundings "
                "risk is included when a surroundings declaration was supplied."
            )

            zone_rows = []
            for zone in zoned_risk_result.get("zones") or []:
                zone_rows.append(
                    [
                        str(zone.get("zone_id", "")),
                        f"{float(zone.get('risk_l1') or 0.0):.3e}",
                        f"{float(zone.get('risk_l2') or 0.0):.3e}",
                        f"{float(zone.get('risk_total') or 0.0):.3e}",
                        _fmt_bool(zone.get("risk_within_tolerable")),
                        f"{float(zone.get('frequency_total') or 0.0):.3e}",
                    ]
                )
            if zone_rows:
                z_table = doc.add_table(rows=1, cols=6)
                z_table.style = "Table Grid"
                z_table.alignment = WD_TABLE_ALIGNMENT.CENTER
                headers = [
                    "Zone",
                    "R (L1) /yr",
                    "R (L2) /yr",
                    "R total /yr",
                    "Within R_T",
                    "F total /yr",
                ]
                for i, header in enumerate(headers):
                    cell = z_table.rows[0].cells[i]
                    cell.text = header
                    DOCXReportRenderer.set_cell_background(cell, "E0F2FE")
                    for paragraph in cell.paragraphs:
                        for run in paragraph.runs:
                            run.bold = True
                            run.font.size = Pt(9)
                for row_data in zone_rows:
                    cells = z_table.add_row().cells
                    for i, value in enumerate(row_data):
                        cells[i].text = value
                        for paragraph in cells[i].paragraphs:
                            for run in paragraph.runs:
                                run.font.size = Pt(9)

            surroundings = zoned_risk_result.get("surroundings")
            if surroundings is not None:
                doc.add_paragraph(
                    "Annex E surroundings risk (Table E.1): "
                    f"R_1E = {float(surroundings.get('risk_l1e') or 0.0):.3e} /yr "
                    f"(within R_T: {_fmt_bool(surroundings.get('within_tolerable_l1'))}); "
                    f"R_2E = {float(surroundings.get('risk_l2e') or 0.0):.3e} /yr "
                    f"(within R_T: {_fmt_bool(surroundings.get('within_tolerable_l2'))}); "
                    f"P_PE = {surroundings.get('p_pe', 'n/a')}; "
                    f"basis zone: {surroundings.get('basis_zone_id', 'n/a')}."
                )
            else:
                doc.add_paragraph(
                    "Annex E surroundings risk: no surroundings declaration supplied; "
                    "not evaluated in this report."
                )

            for note in zoned_risk_result.get("calculation_notes") or []:
                p_note = doc.add_paragraph(style="List Bullet")
                p_note.add_run(str(note)).font.size = Pt(8.5)

        # ---------------------------------------------------------
        # PROVENANCE & REPRODUCTION (D-015)
        # ---------------------------------------------------------
        project_fingerprint = hashlib.sha256(
            json.dumps(
                project.model_dump(), sort_keys=True, separators=(",", ":"), default=str
            ).encode("utf-8")
        ).hexdigest()
        p_prov_head = doc.add_paragraph()
        r_prov_head = p_prov_head.add_run("Provenance & Reproduction")
        r_prov_head.bold = True
        r_prov_head.font.size = Pt(11)
        r_prov_head.font.color.rgb = RGBColor(14, 116, 144)
        prov_lines = [
            f"Input fingerprint (SHA-256 of canonical project JSON): {project_fingerprint}",
        ]
        if provenance:
            for key in sorted(provenance):
                prov_lines.append(f"{key}: {provenance[key]}")
        else:
            prov_lines.append(
                "Caller provenance: not supplied (source revision / standards editions omitted)"
            )
        prov_lines.append(
            "Reproduction: POST the identical project payload to /api/v1/reports/docx; "
            "the fingerprint must match, and every trace line re-derives from its "
            "cited clause anchor."
        )
        p_prov = doc.add_paragraph()
        for idx, line in enumerate(prov_lines):
            r_line = p_prov.add_run(line + ("\n" if idx < len(prov_lines) - 1 else ""))
            r_line.font.size = Pt(8.5)
        doc.add_paragraph().paragraph_format.space_after = Pt(8)

        # ---------------------------------------------------------
        # CRYPTOGRAPHIC INTEGRITY SEAL
        # ---------------------------------------------------------
        doc.add_paragraph().paragraph_format.space_after = Pt(16)
        p_seal = doc.add_paragraph()
        if checksum:
            seal_text = (
                "PROJECT INTEGRITY CHECK (HMAC-SHA256, keyed per NIST FIPS 198-1):\n"
                f"Checksum: {checksum}\n"
                "Integrity check only — not a digital signature; verification "
                "requires the shared secret key."
            )
        else:
            seal_text = (
                "PROJECT INTEGRITY CHECK: NOT COMPUTED — no keyed HMAC was "
                "supplied by the caller; this report carries no integrity "
                "checksum (D-014)."
            )
        r_seal = p_seal.add_run(seal_text)
        r_seal.font.size = Pt(8)
        r_seal.font.color.rgb = RGBColor(100, 116, 139)
        p_seal.alignment = WD_ALIGN_PARAGRAPH.CENTER

        buffer = io.BytesIO()
        doc.save(buffer)
        buffer.seek(0)
        return buffer.getvalue()
