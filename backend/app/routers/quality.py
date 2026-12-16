from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.security import ensure_work_order_access, get_current_user, require_roles
from app.database import get_db
from app.models.entities import (
    EvidenceFile,
    QualityScore,
    ReworkRequest,
    Role,
    SupervisorReview,
    User,
    WorkOrder,
)
from app.schemas.all_schemas import SupervisorReviewRequest
from app.services.audit_service import log_audit
from app.services.notification_service import notify_user
from app.services.quality_scoring import calculate_quality_score

router = APIRouter(prefix="/quality", tags=["Quality Scoring & Supervisor Review"])


def _score_to_dict(qs: QualityScore) -> dict[str, Any]:
    return {
        "id": qs.id,
        "work_order_id": qs.work_order_id,
        "overall_score": qs.overall_score,
        "status_label": qs.status_label,
        "image_evidence_score": qs.image_evidence_score,
        "checklist_score": qs.checklist_score,
        "visual_quality_score": qs.visual_quality_score,
        "measurement_compliance_score": qs.measurement_compliance_score,
        "instruction_compliance_score": qs.instruction_compliance_score,
        "evidence_completeness_score": qs.evidence_completeness_score,
        "component_scores": qs.component_scores_json or {},
        "failed_criteria": qs.failed_criteria_json or [],
        "missing_evidence": qs.missing_evidence_json or [],
        "ai_findings": qs.ai_findings_json or [],
        "measurement_findings": qs.measurement_findings_json or [],
        "mandatory_override_triggered": qs.mandatory_override_triggered,
        "override_reason": qs.override_reason,
        "final_reason": qs.final_reason,
        "calculated_at": qs.calculated_at,
    }


@router.post("/work-orders/{work_order_id}/calculate")
def compute_work_order_quality_score(
    work_order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = ensure_work_order_access(
        db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(),
        current_user,
    )

    qs = calculate_quality_score(db, wo)
    log_audit(
        db,
        company_id=wo.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="quality_score_calculated",
        entity_type="quality_score",
        entity_id=qs.id,
        details={"overall_score": qs.overall_score, "status_label": qs.status_label},
    )
    db.commit()
    db.refresh(qs)
    return _score_to_dict(qs)


@router.get("/work-orders/{work_order_id}/assessment")
def get_quality_assessment(
    work_order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = ensure_work_order_access(
        db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(),
        current_user,
    )

    qs = (
        db.query(QualityScore)
        .filter(QualityScore.work_order_id == wo.id)
        .order_by(QualityScore.calculated_at.desc())
        .first()
    )
    if not qs:
        qs = calculate_quality_score(db, wo)
        db.commit()
        db.refresh(qs)
    return _score_to_dict(qs)


@router.post("/work-orders/{work_order_id}/review")
def submit_supervisor_review(
    work_order_id: int,
    payload: SupervisorReviewRequest,
    current_user: User = Depends(require_roles("supervisor", "admin")),
    db: Session = Depends(get_db),
):
    wo = ensure_work_order_access(
        db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(),
        current_user,
    )

    if payload.decision == "rejected" and not (payload.rejection_reason or "").strip():
        raise HTTPException(status_code=400, detail="A rejection_reason is required when rejecting work")
    if payload.decision == "rework_required" and not (payload.rework_instructions or payload.comments or "").strip():
        raise HTTPException(status_code=400, detail="Rework instructions are required when requesting rework")

    latest_score = (
        db.query(QualityScore)
        .filter(QualityScore.work_order_id == wo.id)
        .order_by(QualityScore.calculated_at.desc())
        .first()
    )
    if not latest_score:
        latest_score = calculate_quality_score(db, wo)

    review = SupervisorReview(
        work_order_id=wo.id,
        company_id=wo.company_id,
        supervisor_id=current_user.id,
        decision=payload.decision,
        comments=payload.comments,
        rejection_reason=payload.rejection_reason,
        rework_instructions=payload.rework_instructions,
        quality_score_snapshot=latest_score.overall_score,
    )
    db.add(review)
    db.flush()

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if payload.decision == "approved":
        wo.status = "completed" if payload.mark_completed else "approved"
        if wo.status == "completed":
            wo.completed_at = now
        # Close any prior rework requests
        db.query(ReworkRequest).filter(ReworkRequest.work_order_id == wo.id).update(
            {"status": "closed", "closed_at": now}
        )
        notify_user(
            db,
            company_id=wo.company_id,
            user_id=wo.assigned_technician_id,
            work_order_id=wo.id,
            title=f"Work Approved: {wo.work_order_code}",
            message=f"Supervisor {current_user.full_name} approved '{wo.title}'.",
            notification_type="approval",
        )
    elif payload.decision == "rejected":
        wo.status = "rejected"
        notify_user(
            db,
            company_id=wo.company_id,
            user_id=wo.assigned_technician_id,
            work_order_id=wo.id,
            title=f"Work Rejected: {wo.work_order_code}",
            message=f"Reason: {payload.rejection_reason}",
            notification_type="rejection",
        )
    else:  # rework_required
        wo.status = "rework_required"
        # Preserve previous evidence (do not delete) and increment round for resubmission
        wo.current_round += 1
        corrections = payload.rework_instructions or payload.comments or "Please correct flagged issues."
        db.add(
            ReworkRequest(
                work_order_id=wo.id,
                company_id=wo.company_id,
                requested_by=current_user.id,
                assigned_to=wo.assigned_technician_id,
                review_id=review.id,
                required_corrections=corrections,
                status="open",
                round_number=wo.current_round,
            )
        )
        notify_user(
            db,
            company_id=wo.company_id,
            user_id=wo.assigned_technician_id,
            work_order_id=wo.id,
            title=f"Rework Requested: {wo.work_order_code}",
            message=f"Required corrections: {corrections}",
            notification_type="rework",
        )

    log_audit(
        db,
        company_id=wo.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action=f"supervisor_review_{payload.decision}",
        entity_type="supervisor_review",
        entity_id=review.id,
        details={
            "decision": payload.decision,
            "new_status": wo.status,
            "quality_score": latest_score.overall_score,
        },
    )
    db.commit()
    return {
        "review_id": review.id,
        "work_order_id": wo.id,
        "decision": review.decision,
        "work_order_status": wo.status,
        "current_round": wo.current_round,
        "reviewed_at": review.reviewed_at,
    }


@router.get("/reworks")
def list_rework_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ReworkRequest).filter(ReworkRequest.company_id == current_user.company_id)
    role_name = current_user.role.name if current_user.role else ""
    if role_name == "technician":
        q = q.filter(ReworkRequest.assigned_to == current_user.id)
    elif role_name == "supervisor":
        q = q.join(WorkOrder, ReworkRequest.work_order_id == WorkOrder.id).filter(
            (WorkOrder.assigned_supervisor_id == current_user.id) | (WorkOrder.assigned_supervisor_id.is_(None))
        )
    rows = q.order_by(ReworkRequest.requested_at.desc()).all()
    return [
        {
            "id": r.id,
            "work_order_id": r.work_order_id,
            "required_corrections": r.required_corrections,
            "status": r.status,
            "round_number": r.round_number,
            "requested_at": r.requested_at,
            "resubmitted_at": r.resubmitted_at,
        }
        for r in rows
    ]


@router.get("/technician-performance")
def get_technician_performance(
    current_user: User = Depends(require_roles("supervisor", "admin")),
    db: Session = Depends(get_db),
):
    tech_role = db.query(Role).filter(Role.name == "technician").first()
    if not tech_role:
        return []
    techs = (
        db.query(User)
        .filter(User.company_id == current_user.company_id, User.role_id == tech_role.id)
        .all()
    )

    result = []
    for t in techs:
        wos = db.query(WorkOrder).filter(WorkOrder.assigned_technician_id == t.id).all()
        wo_ids = [w.id for w in wos]
        scores = []
        if wo_ids:
            latest_map = {}
            for qs in (
                db.query(QualityScore)
                .filter(QualityScore.work_order_id.in_(wo_ids), QualityScore.overall_score.isnot(None))
                .order_by(QualityScore.calculated_at.asc())
                .all()
            ):
                if qs.overall_score is not None:
                    latest_map[qs.work_order_id] = qs.overall_score
            scores = list(latest_map.values())

        result.append(
            {
                "technician_id": t.id,
                "full_name": t.full_name,
                "email": t.email,
                "total_assigned": len(wos),
                "completed_or_approved": sum(1 for w in wos if w.status in ("approved", "completed")),
                "rework_count": sum(1 for w in wos if w.status == "rework_required"),
                "avg_quality_score": round(sum(scores) / len(scores), 2) if scores else None,
            }
        )
    return result
