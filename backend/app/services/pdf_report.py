import uuid
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import (
    AIVerificationResult,
    AuditLog,
    ChecklistResponse,
    ChecklistItem,
    EvidenceFile,
    IoTReading,
    QualityScore,
    Report,
    ReworkRequest,
    SupervisorReview,
    User,
    WorkOrder,
    WorkOrderMeasurement,
)
from app.services.checklist_engine import evaluate_checklist_for_work_order


def _esc(val: object) -> str:
    return xml_escape("" if val is None else str(val))


NAVY = colors.HexColor("#0F2744")
TEAL = colors.HexColor("#0D9488")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER_GRAY = colors.HexColor("#CBD5E1")
RED_ALERT = colors.HexColor("#DC2626")
GREEN_OK = colors.HexColor("#16A34A")


def generate_work_order_pdf_report(
    db: Session,
    work_order: WorkOrder,
    generated_by_user: User,
) -> Report:
    settings = get_settings()
    report_code = f"RPT-{work_order.work_order_code}-{uuid.uuid4().hex[:6].upper()}"
    pdf_filename = f"{report_code}.pdf"
    pdf_path = settings.report_path / pdf_filename

    latest_score = (
        db.query(QualityScore)
        .filter(QualityScore.work_order_id == work_order.id)
        .order_by(QualityScore.calculated_at.desc())
        .first()
    )
    latest_review = (
        db.query(SupervisorReview)
        .filter(SupervisorReview.work_order_id == work_order.id)
        .order_by(SupervisorReview.reviewed_at.desc())
        .first()
    )
    rework_requests = (
        db.query(ReworkRequest)
        .filter(ReworkRequest.work_order_id == work_order.id)
        .order_by(ReworkRequest.requested_at.asc())
        .all()
    )
    evidence_files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.work_order_id == work_order.id)
        .order_by(EvidenceFile.created_at.asc())
        .all()
    )
    ai_results = (
        db.query(AIVerificationResult)
        .filter(AIVerificationResult.work_order_id == work_order.id)
        .all()
    )
    iot_readings = (
        db.query(IoTReading)
        .filter(IoTReading.work_order_id == work_order.id)
        .order_by(IoTReading.recorded_at.desc())
        .limit(40)
        .all()
    )
    wo_measurements = (
        db.query(WorkOrderMeasurement)
        .filter(WorkOrderMeasurement.work_order_id == work_order.id)
        .order_by(WorkOrderMeasurement.submission_round.desc(), WorkOrderMeasurement.recorded_at.desc())
        .all()
    )
    audit_logs = (
        db.query(AuditLog)
        .filter(AuditLog.work_order_id == work_order.id)
        .order_by(AuditLog.created_at.asc())
        .all()
    )
    chk_eval = evaluate_checklist_for_work_order(db, work_order)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("POTitle", parent=styles["Title"], textColor=colors.white, fontSize=18, leading=22)
    subtitle_style = ParagraphStyle("POSub", parent=styles["Normal"], textColor=colors.HexColor("#CCFBF1"), fontSize=9.5)
    h2_style = ParagraphStyle("POH2", parent=styles["Heading2"], textColor=NAVY, fontSize=12, spaceBefore=10, spaceAfter=4)
    normal_style = ParagraphStyle("PONormal", parent=styles["Normal"], fontSize=8.5, leading=11)
    small_style = ParagraphStyle("POSmall", parent=styles["Normal"], fontSize=7.5, leading=10, textColor=colors.HexColor("#334155"))

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )

    elements = []

    # Header Banner
    banner_table = Table(
        [
            [
                Paragraph("ProofOps AI", title_style),
                Paragraph(f"Report Code: {report_code}<br/>Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", subtitle_style),
            ],
            [
                Paragraph("Universal AI-Powered Work Quality Verification Report", subtitle_style),
                Paragraph(f"Status: {work_order.status.upper()}", subtitle_style),
            ],
        ],
        colWidths=[4.3 * inch, 2.8 * inch],
    )
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(banner_table)
    elements.append(Spacer(1, 10))

    # Work Order & Stakeholder Metadata
    elements.append(Paragraph("1. Work Order & Asset Details", h2_style))
    meta_rows = [
        ["Company", Paragraph(_esc(work_order.company.name if work_order.company else "N/A"), small_style), "Work Order ID", work_order.work_order_code],
        ["Industry", Paragraph(_esc(work_order.work_category.industry if work_order.work_category else "N/A"), small_style), "Department", Paragraph(_esc(work_order.department.name if work_order.department else "N/A"), small_style)],
        ["Work Category", Paragraph(_esc(work_order.work_category.name if work_order.work_category else "N/A"), small_style), "Asset ID", Paragraph(_esc(f"{work_order.asset.asset_code} ({work_order.asset.name})" if work_order.asset else "N/A"), small_style)],
        ["Technician", Paragraph(_esc(f"{work_order.technician.full_name} ({work_order.technician.email})" if work_order.technician else "Unassigned"), small_style), "Supervisor", Paragraph(_esc(f"{work_order.supervisor.full_name} ({work_order.supervisor.email})" if work_order.supervisor else "Unassigned"), small_style)],
        ["Work Date", work_order.created_at.strftime("%Y-%m-%d %H:%M"), "Priority", work_order.priority.upper()],
    ]
    meta_table = Table(meta_rows, colWidths=[1.15 * inch, 2.4 * inch, 1.15 * inch, 2.4 * inch])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(f"<b>Work Description:</b> {_esc(work_order.description or work_order.title)}", normal_style))
    elements.append(Spacer(1, 8))

    # 2. Quality Score Summary
    elements.append(Paragraph("2. Quality Assessment & Decision", h2_style))
    score_val = f"{latest_score.overall_score:.1f} / 100" if (latest_score and latest_score.overall_score is not None) else "N/A"
    decision_str = latest_review.decision.upper() if latest_review else "PENDING SUPERVISOR REVIEW"
    score_rows = [
        ["Overall Quality Score", score_val, "Assessment Label", Paragraph(_esc(latest_score.status_label if latest_score else "Not Calculated"), small_style)],
        ["Final Decision", decision_str, "Approval Timestamp", latest_review.reviewed_at.strftime("%Y-%m-%d %H:%M UTC") if latest_review else "Pending"],
        ["Supervisor Comments", Paragraph(_esc(latest_review.comments or latest_review.rejection_reason or "None" if latest_review else "Pending"), small_style), "Score Reason", Paragraph(_esc(latest_score.final_reason if latest_score else "N/A"), small_style)],
    ]
    score_table = Table(score_rows, colWidths=[1.35 * inch, 2.2 * inch, 1.35 * inch, 2.2 * inch])
    score_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(score_table)

    if latest_score and (latest_score.failed_criteria_json or latest_score.missing_evidence_json):
        elements.append(Spacer(1, 4))
        failed_txt = _esc("; ".join(latest_score.failed_criteria_json or []) or "None")
        miss_txt = _esc("; ".join(latest_score.missing_evidence_json or []) or "None")
        elements.append(Paragraph(f"<b>Failed Criteria:</b> {failed_txt}", small_style))
        elements.append(Paragraph(f"<b>Missing Evidence:</b> {miss_txt}", small_style))

    # 3. Before & After Evidence Images
    elements.append(Paragraph("3. Before & After Visual Evidence", h2_style))
    img_cells = []
    for ef in evidence_files:
        if ef.is_archived:
            continue
        p = Path(ef.file_path)
        if p.exists():
            try:
                rl_img = RLImage(str(p), width=2.1 * inch, height=1.55 * inch, kind="proportional")
                cap = Paragraph(f"<b>{_esc(ef.evidence_type.upper())}</b> (Round {ef.submission_round})<br/>{_esc(ef.caption or ef.file_name)}", small_style)
                img_cells.append([rl_img, cap])
            except Exception:
                pass
    if img_cells:
        # Arrange 2 per row
        photo_rows = []
        for i in range(0, len(img_cells), 2):
            row = [Table([[img_cells[i][0]], [img_cells[i][1]]], colWidths=[3.3 * inch])]
            if i + 1 < len(img_cells):
                row.append(Table([[img_cells[i + 1][0]], [img_cells[i + 1][1]]], colWidths=[3.3 * inch]))
            else:
                row.append("")
            photo_rows.append(row)
        photo_grid = Table(photo_rows, colWidths=[3.5 * inch, 3.5 * inch])
        photo_grid.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("PADDING", (0, 0), (-1, -1), 4)]))
        elements.append(photo_grid)
    else:
        elements.append(Paragraph("No image evidence files attached.", normal_style))

    # 4. AI Visual Observations
    elements.append(Paragraph("4. AI Visual Verification Observations (Assistive Only)", h2_style))
    if ai_results:
        ai_rows = [["Evidence ID", "Status", "Clarity", "Mode", "Observations & Action"]]
        for r in ai_results:
            mode_label = f"{r.analysis_mode}{' [SIMULATED VISION]' if r.is_simulated_vision else ''}"
            obs_text = "; ".join((r.visual_observations_json or [])[:3])
            if r.potential_defects_json:
                obs_text += " | Potential Issues: " + "; ".join(r.potential_defects_json)
            ai_rows.append([
                f"#{r.evidence_file_id or '-'}",
                r.verification_status.upper(),
                f"{r.clarity_score:.1f}",
                Paragraph(_esc(mode_label), small_style),
                Paragraph(f"{_esc(obs_text)}<br/><i>Action: {_esc(r.recommended_action)}</i>", small_style),
            ])
        ai_table = Table(ai_rows, colWidths=[0.7 * inch, 1.0 * inch, 0.55 * inch, 1.35 * inch, 3.5 * inch])
        ai_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), TEAL),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(ai_table)
    else:
        elements.append(Paragraph("AI verification has not been executed.", normal_style))

    # 5. Checklist Results
    elements.append(Paragraph("5. Dynamic Checklist Verification", h2_style))
    if chk_eval["items_detail"]:
        chk_rows = [["Item", "Type", "Response", "Result", "Validation"]]
        for item in chk_eval["items_detail"]:
            res_txt = "PASS" if item["is_passed"] else ("FAIL" if item["is_passed"] is False else "N/A")
            chk_rows.append([
                Paragraph(_esc(item["item_name"]), small_style),
                _esc(item["item_type"]),
                Paragraph(_esc(item["response_value"] if item["response_value"] is not None else item["numeric_value"] or "-"), small_style),
                res_txt,
                Paragraph(_esc(item["validation_message"]), small_style),
            ])
        chk_table = Table(chk_rows, colWidths=[2.0 * inch, 0.75 * inch, 1.15 * inch, 0.65 * inch, 2.55 * inch])
        chk_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(chk_table)
    else:
        elements.append(Paragraph("No checklist items configured for this category.", normal_style))

    # 6. IoT Sensor & Technical Measurement Readings
    elements.append(Paragraph("6. IoT Sensor Readings & Technical Measurements", h2_style))
    if wo_measurements:
        m_rows = [["Round", "Measurement", "Measured Value", "Allowed Range", "Status"]]
        for wm in wo_measurements[:20]:
            rng_txt = f"{wm.min_acceptable if wm.min_acceptable is not None else '-inf'} .. {wm.max_acceptable if wm.max_acceptable is not None else '+inf'} {wm.unit}"
            m_rows.append([
                str(wm.submission_round),
                Paragraph(_esc(wm.label), small_style),
                f"{wm.measured_value:.2f} {_esc(wm.unit)}",
                _esc(rng_txt),
                "IN RANGE" if wm.is_within_range else "OUT OF RANGE",
            ])
        m_table = Table(m_rows, colWidths=[0.6 * inch, 2.1 * inch, 1.4 * inch, 1.7 * inch, 1.3 * inch])
        m_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(m_table)
        elements.append(Spacer(1, 6))
    if iot_readings:
        iot_rows = [["Timestamp", "Sensor", "Value", "Range Status", "Source"]]
        for rd in iot_readings[:20]:
            iot_rows.append([
                rd.recorded_at.strftime("%Y-%m-%d %H:%M"),
                _esc(rd.sensor_key),
                f"{rd.sensor_value:.2f} {_esc(rd.unit)}",
                "OUT OF RANGE" if rd.is_out_of_range else "IN RANGE",
                "Simulated" if rd.is_simulated else "ESP32 Hardware",
            ])
        iot_table = Table(iot_rows, colWidths=[1.4 * inch, 1.5 * inch, 1.2 * inch, 1.4 * inch, 1.6 * inch])
        iot_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), TEAL),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(iot_table)
    elif not wo_measurements:
        elements.append(Paragraph("No IoT sensor readings or standalone measurements linked to this work order.", normal_style))

    # 7. Rework History
    if rework_requests:
        elements.append(Paragraph("7. Rework History", h2_style))
        for rw in rework_requests:
            elements.append(
                Paragraph(
                    f"Round {rw.round_number} [{_esc(rw.status.upper())}]: {_esc(rw.required_corrections)} "
                    f"(Requested: {rw.requested_at.strftime('%Y-%m-%d %H:%M')})",
                    small_style,
                )
            )

    # 8. Audit History
    elements.append(Paragraph("8. Audit Trail", h2_style))
    if audit_logs:
        aud_rows = [["Timestamp", "Action", "Entity", "Details"]]
        for al in audit_logs[-25:]:
            aud_rows.append([
                al.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                _esc(al.action),
                f"{_esc(al.entity_type)} #{al.entity_id or '-'}",
                Paragraph(_esc(str(al.details_json or {})), small_style),
            ])
        aud_table = Table(aud_rows, colWidths=[1.35 * inch, 1.65 * inch, 1.15 * inch, 2.95 * inch])
        aud_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("PADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        elements.append(aud_table)

    doc.build(elements)
    file_size = pdf_path.stat().st_size

    report = Report(
        work_order_id=work_order.id,
        company_id=work_order.company_id,
        report_code=report_code,
        generated_by=generated_by_user.id,
        file_path=str(pdf_path),
        file_size_bytes=file_size,
        quality_score=latest_score.overall_score if latest_score else None,
        final_decision=latest_review.decision if latest_review else work_order.status,
    )
    db.add(report)
    db.flush()
    return report
