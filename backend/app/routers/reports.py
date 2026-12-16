from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth.security import ensure_work_order_access, get_current_user
from app.database import get_db
from app.models.entities import Report, User, WorkOrder
from app.services.audit_service import log_audit
from app.services.pdf_report import generate_work_order_pdf_report

router = APIRouter(prefix="/reports", tags=["PDF Quality Reports"])


@router.post("/work-orders/{work_order_id}/generate", status_code=status.HTTP_201_CREATED)
def generate_pdf_report(
    work_order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = ensure_work_order_access(
        db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(),
        current_user,
    )

    report = generate_work_order_pdf_report(db, wo, current_user)
    log_audit(
        db,
        company_id=wo.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="pdf_report_generated",
        entity_type="report",
        entity_id=report.id,
        details={"report_code": report.report_code},
    )
    db.commit()
    db.refresh(report)
    return {
        "id": report.id,
        "work_order_id": report.work_order_id,
        "report_code": report.report_code,
        "file_size_bytes": report.file_size_bytes,
        "quality_score": report.quality_score,
        "final_decision": report.final_decision,
        "generated_at": report.generated_at,
        "download_url": f"/api/v1/reports/{report.id}/download",
    }


@router.get("")
def list_reports(
    work_order_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Report).join(WorkOrder, Report.work_order_id == WorkOrder.id).filter(
        Report.company_id == current_user.company_id
    )
    role_name = current_user.role.name if current_user.role else ""
    if role_name == "technician":
        q = q.filter(WorkOrder.assigned_technician_id == current_user.id)
    elif role_name == "supervisor":
        q = q.filter(
            (WorkOrder.assigned_supervisor_id == current_user.id) | (WorkOrder.assigned_supervisor_id.is_(None))
        )
    if work_order_id:
        q = q.filter(Report.work_order_id == work_order_id)
    rows = q.order_by(Report.generated_at.desc()).all()
    return [
        {
            "id": r.id,
            "work_order_id": r.work_order_id,
            "report_code": r.report_code,
            "file_size_bytes": r.file_size_bytes,
            "quality_score": r.quality_score,
            "final_decision": r.final_decision,
            "generated_at": r.generated_at,
            "download_url": f"/api/v1/reports/{r.id}/download",
        }
        for r in rows
    ]


@router.get("/{report_id}/download")
def download_pdf_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    wo = db.query(WorkOrder).filter(WorkOrder.id == report.work_order_id).first()
    ensure_work_order_access(wo, current_user)
    p = Path(report.file_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Report PDF file missing on disk")
    return FileResponse(path=str(p), media_type="application/pdf", filename=f"{report.report_code}.pdf")
