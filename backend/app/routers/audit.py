from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.security import ensure_work_order_access, get_current_user
from app.database import get_db
from app.models.entities import AuditLog, User, WorkOrder

router = APIRouter(prefix="/audit", tags=["Audit Logs"])


@router.get("")
def list_audit_logs(
    work_order_id: int | None = None,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if work_order_id is not None:
        wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
        ensure_work_order_access(wo, current_user)

    q = db.query(AuditLog).filter(AuditLog.company_id == current_user.company_id)
    role_name = current_user.role.name if current_user.role else ""
    if work_order_id is not None:
        q = q.filter(AuditLog.work_order_id == work_order_id)
    elif role_name == "technician":
        assigned_wo_ids = [
            row[0]
            for row in db.query(WorkOrder.id)
            .filter(
                WorkOrder.company_id == current_user.company_id,
                WorkOrder.assigned_technician_id == current_user.id,
            )
            .all()
        ]
        if assigned_wo_ids:
            q = q.filter((AuditLog.user_id == current_user.id) | (AuditLog.work_order_id.in_(assigned_wo_ids)))
        else:
            q = q.filter(AuditLog.user_id == current_user.id)
    elif role_name == "supervisor":
        sup_wo_ids = [
            row[0]
            for row in db.query(WorkOrder.id)
            .filter(
                WorkOrder.company_id == current_user.company_id,
                (WorkOrder.assigned_supervisor_id == current_user.id) | (WorkOrder.assigned_supervisor_id.is_(None)),
            )
            .all()
        ]
        if sup_wo_ids:
            q = q.filter((AuditLog.work_order_id.is_(None)) | (AuditLog.work_order_id.in_(sup_wo_ids)))
        else:
            q = q.filter(AuditLog.work_order_id.is_(None))

    rows = q.order_by(AuditLog.created_at.desc()).limit(min(limit, 500)).all()
    return [
        {
            "id": a.id,
            "user_id": a.user_id,
            "work_order_id": a.work_order_id,
            "action": a.action,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "details": a.details_json or {},
            "created_at": a.created_at,
        }
        for a in rows
    ]
