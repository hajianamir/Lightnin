import hashlib
import io
import json

from aegislps_domain.models import (
    CalculationStatus,
    Project,
    SeparationCalculationResult,
)
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _input_fingerprint(project: Project) -> str:
    """SHA-256 over the canonical JSON of the project payload (D-015:
    lets any third party re-hash the same input and reproduce this report)."""
    payload = json.dumps(project.model_dump(), sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ReportRenderer:
    @staticmethod
    def render_pdf_report(
        project: Project,
        results: list[SeparationCalculationResult],
        zoned_risk_result: dict | None = None,
        provenance: dict[str, str] | None = None,
    ) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36
        )
        styles = getSampleStyleSheet()

        story = []

        # Title Block
        title_style = ParagraphStyle(
            "TitleStyle",
            parent=styles["Heading1"],
            fontSize=18,
            leading=22,
            textColor=colors.HexColor("#1E3A8A"),
        )
        story.append(Paragraph("AegisLPS - Separation Distance Calculation Report", title_style))
        story.append(
            Paragraph(
                "<b>Report type:</b> calculation trace report produced by the "
                "verified AegisLPS calculation core (software verification scope "
                "only — see NUMERICAL_VERIFICATION_REPORT; not a certification "
                "or approval of any installation).",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 12))

        # Project Info
        info_data = [
            ["Project Name:", project.name, "LPS Class:", f"Class {project.lps_class}"],
            [
                "Building Size:",
                f"{project.building.length_m}m x {project.building.width_m}m x {project.building.height_m}m",
                "Standard Baseline:",
                "IEC 62305-3:2024",
            ],
        ]
        t_info = Table(info_data, colWidths=[100, 180, 100, 150])
        t_info.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F3F4F6")),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#111827")),
                    ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(t_info)
        story.append(Spacer(1, 16))

        # Warning
        warning_style = ParagraphStyle(
            "WarnStyle", parent=styles["Normal"], textColor=colors.HexColor("#B91C1C"), fontSize=9
        )
        story.append(
            Paragraph(
                "<b>SCOPE NOTICE:</b> Every parameter used by this report is traced "
                "to a clause/table anchor recorded in docs/vv/CALCULATION_REGISTER.md "
                "and verified against the bundled clause texts. This software "
                "verification does NOT replace checking the licensed standards "
                "editions before engineering use, and no compliance certificate "
                "is implied.",
                warning_style,
            )
        )
        story.append(Spacer(1, 12))

        # ---------------------------------------------------------------
        # Zoned risk appendix (IEC 62305-2:2024), when supplied.
        # ---------------------------------------------------------------
        if zoned_risk_result is not None:
            import html as _html

            def _esc(value: object) -> str:
                return _html.escape(str(value))

            def _fmt_bool(value: object) -> str:
                if value is True:
                    return "YES"
                if value is False:
                    return "NO"
                return "NOT DETERMINED"

            story.append(
                Paragraph(
                    "<b>Appendix: Zoned Risk Assessment (IEC 62305-2:2024):</b>",
                    styles["Heading2"],
                )
            )
            protection_required = zoned_risk_result.get("protection_required")
            story.append(
                Paragraph(
                    f"Assessment status: {_esc(zoned_risk_result.get('status', 'NOT SUPPLIED'))} | "
                    f"Protection required: {_fmt_bool(protection_required)} | "
                    f"Tolerable risk R_T = {_esc(zoned_risk_result.get('tolerable_risk_rt', 'n/a'))} per year",
                    styles["Normal"],
                )
            )
            zone_table_data = [
                ["Zone", "R (L1) /yr", "R (L2) /yr", "R total /yr", "Within R_T", "F total /yr"]
            ]
            for zone in zoned_risk_result.get("zones") or []:
                zone_table_data.append(
                    [
                        _esc(zone.get("zone_id", "")),
                        f"{float(zone.get('risk_l1') or 0.0):.3e}",
                        f"{float(zone.get('risk_l2') or 0.0):.3e}",
                        f"{float(zone.get('risk_total') or 0.0):.3e}",
                        _fmt_bool(zone.get("risk_within_tolerable")),
                        f"{float(zone.get('frequency_total') or 0.0):.3e}",
                    ]
                )
            t_zones = Table(zone_table_data, colWidths=[110, 80, 80, 90, 80, 90])
            t_zones.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E0F2FE")),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                        ("FONTSIZE", (0, 0), (-1, -1), 9),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ]
                )
            )
            story.append(t_zones)
            surroundings = zoned_risk_result.get("surroundings")
            if surroundings is not None:
                story.append(
                    Paragraph(
                        f"Annex E surroundings risk (Table E.1): "
                        f"R_1E = {float(surroundings.get('risk_l1e') or 0.0):.3e} /yr "
                        f"(within R_T: {_fmt_bool(surroundings.get('within_tolerable_l1'))}); "
                        f"R_2E = {float(surroundings.get('risk_l2e') or 0.0):.3e} /yr "
                        f"(within R_T: {_fmt_bool(surroundings.get('within_tolerable_l2'))}).",
                        styles["Normal"],
                    )
                )
            story.append(Spacer(1, 12))

        # ---------------------------------------------------------------
        # Provenance block (D-015): input fingerprint + caller-supplied
        # provenance (source revision, standards editions, reproduction).
        # ---------------------------------------------------------------
        story.append(Paragraph("<b>Provenance &amp; Reproduction:</b>", styles["Heading2"]))
        prov_rows = [
            ["Input fingerprint (SHA-256 of canonical project JSON):", _input_fingerprint(project)],
        ]
        if provenance:
            for key in sorted(provenance):
                prov_rows.append([f"{key}:", str(provenance[key])])
        else:
            prov_rows.append(
                [
                    "Caller provenance:",
                    "not supplied by caller (source revision / standards editions omitted)",
                ]
            )
        prov_rows.append(
            [
                "Reproduction:",
                "POST the identical project payload to /api/v1/reports/pdf; "
                "the input fingerprint above must match, and each trace line "
                "re-derives from the cited clause anchor.",
            ]
        )
        t_prov = Table(prov_rows, colWidths=[210, 320])
        t_prov.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F9FAFB")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(t_prov)
        story.append(Spacer(1, 12))

        # Results Table
        story.append(
            Paragraph("<b>Separation Distance Assessment Results:</b>", styles["Heading2"])
        )

        table_data = [
            ["Point ID", "Medium", "Req. Distance (s)", "Actual Dist.", "Margin", "Status"]
        ]
        for r in results:
            # D-015 status vocabulary: every state maps explicitly; a missing
            # evaluation is never rendered as FAIL, and PASS only follows an
            # actual pass_compliance=True.
            status_str = {
                CalculationStatus.NOT_CALCULATED: "NOT EVALUATED",
                CalculationStatus.FAILED: "FAILED",
                CalculationStatus.UNVERIFIED: "UNVERIFIED",
                CalculationStatus.WARNING: "WARNING",
            }.get(r.status) or ("PASS" if r.pass_compliance else "FAIL")
            table_data.append(
                [
                    r.separation_point_id[:8],
                    (
                        f"Medium ({r.km_used})"
                        if r.km_used is not None
                        else "N/A (bonding-network exemption)"
                    ),
                    f"{r.required_distance_s_m:.3f} m",
                    f"{r.actual_distance_m:.3f} m",
                    f"{r.safety_margin_m:+.3f} m",
                    status_str,
                ]
            )

        t_results = Table(table_data, colWidths=[80, 80, 110, 90, 90, 80])
        t_results.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
                    ("ALIGN", (2, 1), (-1, -1), "CENTER"),
                ]
            )
        )
        story.append(t_results)
        story.append(Spacer(1, 16))

        # Step Trace
        story.append(Paragraph("<b>Calculation Trace Details:</b>", styles["Heading3"]))
        for r in results:
            story.append(
                Paragraph(
                    f"• <b>{r.separation_point_id[:8]}:</b> {r.formula_trace}", styles["Normal"]
                )
            )

        doc.build(story)
        buffer.seek(0)
        return buffer.getvalue()
