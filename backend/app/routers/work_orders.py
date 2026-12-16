import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.security import ensure_work_order_access, get_current_user, require_roles
from app.database import get_db
from app.models.entities import (
    AIVerificationResult,
    Asset,
    AuditLog,
    Department,
    EvidenceFile,
    IoTReading,
    QualityScore,
    ReworkRequest,
    SupervisorReview,
    User,
    WorkAssignment,
    WorkCategory,
    WorkOrder,
    WorkOrderMeasurement,
)
from app.schemas.all_schemas import (
    WorkOrderAssignRequest,
    WorkOrderCreate,
    WorkOrderMeasurementsSubmitRequest,
    WorkOrderStatusUpdate,
)
from app.services.ai_verification import verify_work_order_evidence
from app.services.audit_service import log_audit
from app.services.checklist_engine import evaluate_checklist_for_work_order
from app.services.notification_service import notify_user
from app.services.quality_scoring import calculate_quality_score

router = APIRouter(prefix="/work-orders", tags=["Work Orders"])


def _wo_summary(wo: WorkOrder) -> dict[str, Any]:
    return {
        "id": wo.id,
        "work_order_code": wo.work_order_code,
        "company_id": wo.company_id,
        "department_id": wo.department_id,
        "department_name": wo.department.name if wo.department else None,
        "work_category_id": wo.work_category_id,
        "work_category_name": wo.work_category.name if wo.work_category else None,
        "industry": wo.work_category.industry if wo.work_category else None,
        "asset_id": wo.asset_id,
        "asset_code": wo.asset.asset_code if wo.asset else None,
        "asset_name": wo.asset.name if wo.asset else None,
        "title": wo.title,
        "description": wo.description,
        "priority": wo.priority,
        "status": wo.status,
        "work_instructions": wo.work_instructions,
        "required_evidence": wo.required_evidence_json or [],
        "measurement_requirements": wo.measurement_requirements_json or [],
        "acceptance_criteria": wo.acceptance_criteria_json or {},
        "start_date": wo.start_date,
        "due_date": wo.due_date,
        "assigned_technician_id": wo.assigned_technician_id,
        "assigned_technician_name": wo.technician.full_name if wo.technician else None,
        "assigned_supervisor_id": wo.assigned_supervisor_id,
        "assigned_supervisor_name": wo.supervisor.full_name if wo.supervisor else None,
        "supervisor_approval_required": wo.work_category.supervisor_approval_required if wo.work_category else True,
        "current_round": wo.current_round,
        "created_at": wo.created_at,
        "updated_at": wo.updated_at,
        "completed_at": wo.completed_at,
    }


def _check_wo_access(wo: WorkOrder | None, user: User) -> WorkOrder:
    return ensure_work_order_access(wo, user)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_work_order(
    payload: WorkOrderCreate,
    current_user: User = Depends(require_roles("admin", "supervisor")),
    db: Session = Depends(get_db),
):
    cat = (
        db.query(WorkCategory)
        .filter(WorkCategory.id == payload.work_category_id, WorkCategory.company_id == current_user.company_id)
        .first()
    )
    if not cat:
        raise HTTPException(status_code=404, detail="Work category not found in your company")

    if payload.department_id:
        dept = (
            db.query(Department)
            .filter(Department.id == payload.department_id, Department.company_id == current_user.company_id)
            .first()
        )
        if not dept:
            raise HTTPException(status_code=404, detail="Department not found")

    if payload.asset_id:
        asset = (
            db.query(Asset)
            .filter(Asset.id == payload.asset_id, Asset.company_id == current_user.company_id)
            .first()
        )
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")

    tech = None
    if payload.assigned_technician_id:
        tech = (
            db.query(User)
            .filter(User.id == payload.assigned_technician_id, User.company_id == current_user.company_id)
            .first()
        )
        if not tech or tech.role.name != "technician":
            raise HTTPException(status_code=400, detail="Invalid technician assignment")

    sup = None
    if payload.assigned_supervisor_id:
        sup = (
            db.query(User)
            .filter(User.id == payload.assigned_supervisor_id, User.company_id == current_user.company_id)
            .first()
        )
        if not sup or sup.role.name not in ("supervisor", "admin"):
            raise HTTPException(status_code=400, detail="Invalid supervisor assignment")

    wo_code = f"WO-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    initial_status = "assigned" if tech else "created"

    wo = WorkOrder(
        work_order_code=wo_code,
        company_id=current_user.company_id,
        department_id=payload.department_id or cat.department_id,
        work_category_id=cat.id,
        asset_id=payload.asset_id,
        title=payload.title.strip(),
        description=payload.description,
        priority=payload.priority,
        status=initial_status,
        work_instructions=payload.work_instructions or cat.work_instructions,
        required_evidence_json=(
            payload.required_evidence if payload.required_evidence is not None else cat.required_photos_json
        ),
        measurement_requirements_json=(
            payload.measurement_requirements
            if payload.measurement_requirements is not None
            else cat.required_measurements_json
        ),
        acceptance_criteria_json=(
            payload.acceptance_criteria if payload.acceptance_criteria is not None else cat.acceptance_criteria_json
        ),
        start_date=payload.start_date,
        due_date=payload.due_date,
        created_by=current_user.id,
        assigned_technician_id=tech.id if tech else None,
        assigned_supervisor_id=sup.id if sup else None,
    )
    db.add(wo)
    db.flush()

    if tech or sup:
        db.add(
            WorkAssignment(
                work_order_id=wo.id,
                technician_id=tech.id if tech else None,
                supervisor_id=sup.id if sup else None,
                assigned_by=current_user.id,
            )
        )
    if tech:
        notify_user(
            db,
            company_id=current_user.company_id,
            user_id=tech.id,
            work_order_id=wo.id,
            title=f"New Work Assigned: {wo.work_order_code}",
            message=f"You have been assigned '{wo.title}' ({cat.name}).",
            notification_type="assignment",
        )

    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="work_order_created",
        entity_type="work_order",
        entity_id=wo.id,
        details={"work_order_code": wo.work_order_code, "status": wo.status},
    )
    db.commit()
    db.refresh(wo)
    return _wo_summary(wo)


@router.get("")
def list_work_orders(
    status_filter: str | None = None,
    priority: str | None = None,
    work_category_id: int | None = None,
    search: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(WorkOrder).filter(WorkOrder.company_id == current_user.company_id)
    role_name = current_user.role.name if current_user.role else ""
    if role_name == "technician":
        q = q.filter(WorkOrder.assigned_technician_id == current_user.id)
    elif role_name == "supervisor":
        q = q.filter(
            (WorkOrder.assigned_supervisor_id == current_user.id) | (WorkOrder.assigned_supervisor_id.is_(None))
        )

    if status_filter:
        q = q.filter(WorkOrder.status == status_filter)
    if priority:
        q = q.filter(WorkOrder.priority == priority)
    if work_category_id:
        q = q.filter(WorkOrder.work_category_id == work_category_id)

    rows = [_wo_summary(w) for w in q.order_by(WorkOrder.created_at.desc()).all()]
    if search and search.strip():
        needle = search.strip().lower()
        rows = [
            w for w in rows
            if needle in (w.get("work_order_code") or "").lower()
            or needle in (w.get("title") or "").lower()
            or needle in (w.get("work_category_name") or "").lower()
            or needle in (w.get("industry") or "").lower()
            or needle in (w.get("assigned_technician_name") or "").lower()
            or needle in (w.get("asset_code") or "").lower()
        ]
    return rows


@router.get("/{work_order_id}")
def get_work_order_details(
    work_order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    _check_wo_access(wo, current_user)

    evidence = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.work_order_id == wo.id)
        .order_by(EvidenceFile.created_at.desc())
        .all()
    )
    ai_results = db.query(AIVerificationResult).filter(AIVerificationResult.work_order_id == wo.id).all()
    chk_eval = evaluate_checklist_for_work_order(db, wo)
    iot_readings = (
        db.query(IoTReading)
        .filter(IoTReading.work_order_id == wo.id)
        .order_by(IoTReading.recorded_at.desc())
        .limit(30)
        .all()
    )
    latest_score = (
        db.query(QualityScore)
        .filter(QualityScore.work_order_id == wo.id)
        .order_by(QualityScore.calculated_at.desc())
        .first()
    )
    reviews = (
        db.query(SupervisorReview)
        .filter(SupervisorReview.work_order_id == wo.id)
        .order_by(SupervisorReview.reviewed_at.desc())
        .all()
    )
    reworks = (
        db.query(ReworkRequest)
        .filter(ReworkRequest.work_order_id == wo.id)
        .order_by(ReworkRequest.requested_at.desc())
        .all()
    )
    measurements = (
        db.query(WorkOrderMeasurement)
        .filter(WorkOrderMeasurement.work_order_id == wo.id)
        .order_by(WorkOrderMeasurement.submission_round.desc(), WorkOrderMeasurement.recorded_at.desc())
        .all()
    )
    audit_logs = (
        db.query(AuditLog)
        .filter(AuditLog.work_order_id == wo.id)
        .order_by(AuditLog.created_at.desc())
        .limit(30)
        .all()
    )

    data = _wo_summary(wo)
    data["evidence_files"] = [
        {
            "id": ef.id,
            "evidence_type": ef.evidence_type,
            "file_name": ef.file_name,
            "mime_type": ef.mime_type,
            "file_size_bytes": ef.file_size_bytes,
            "caption": ef.caption,
            "submission_round": ef.submission_round,
            "is_archived": ef.is_archived,
            "created_at": ef.created_at,
            "download_url": f"/api/v1/evidence/files/{ef.id}",
        }
        for ef in evidence
    ]
    data["ai_verification_results"] = [
        {
            "id": r.id,
            "evidence_file_id": r.evidence_file_id,
            "verification_status": r.verification_status,
            "analysis_mode": r.analysis_mode,
            "is_simulated_vision": r.is_simulated_vision,
            "clarity_score": r.clarity_score,
            "blur_metric": r.blur_metric,
            "brightness_metric": r.brightness_metric,
            "is_duplicate": r.is_duplicate,
            "duplicate_of_file_id": r.duplicate_of_file_id,
            "is_relevant": r.is_relevant,
            "relevance_score": r.relevance_score,
            "visual_observations": r.visual_observations_json or [],
            "potential_defects": r.potential_defects_json or [],
            "missing_evidence": r.missing_evidence_json or [],
            "before_after_diff_score": r.before_after_diff_score,
            "confidence": r.confidence,
            "verification_reasons": r.verification_reasons_json or [],
            "recommended_action": r.recommended_action,
            "created_at": r.created_at,
        }
        for r in ai_results
    ]
    data["checklist_evaluation"] = chk_eval
    data["iot_readings"] = [
        {
            "id": rd.id,
            "device_id": rd.device_id,
            "sensor_key": rd.sensor_key,
            "sensor_value": rd.sensor_value,
            "unit": rd.unit,
            "is_out_of_range": rd.is_out_of_range,
            "alert_message": rd.alert_message,
            "is_simulated": rd.is_simulated,
            "recorded_at": rd.recorded_at,
        }
        for rd in iot_readings
    ]
    data["latest_quality_score"] = (
        {
            "id": latest_score.id,
            "overall_score": latest_score.overall_score,
            "status_label": latest_score.status_label,
            "image_evidence_score": latest_score.image_evidence_score,
            "checklist_score": latest_score.checklist_score,
            "visual_quality_score": latest_score.visual_quality_score,
            "measurement_compliance_score": latest_score.measurement_compliance_score,
            "instruction_compliance_score": latest_score.instruction_compliance_score,
            "evidence_completeness_score": latest_score.evidence_completeness_score,
            "failed_criteria": latest_score.failed_criteria_json or [],
            "missing_evidence": latest_score.missing_evidence_json or [],
            "ai_findings": latest_score.ai_findings_json or [],
            "measurement_findings": latest_score.measurement_findings_json or [],
            "mandatory_override_triggered": latest_score.mandatory_override_triggered,
            "override_reason": latest_score.override_reason,
            "final_reason": latest_score.final_reason,
            "calculated_at": latest_score.calculated_at,
        }
        if latest_score
        else None
    )
    data["supervisor_reviews"] = [
        {
            "id": rev.id,
            "decision": rev.decision,
            "comments": rev.comments,
            "rejection_reason": rev.rejection_reason,
            "rework_instructions": rev.rework_instructions,
            "quality_score_snapshot": rev.quality_score_snapshot,
            "reviewed_at": rev.reviewed_at,
        }
        for rev in reviews
    ]
    data["rework_requests"] = [
        {
            "id": rw.id,
            "required_corrections": rw.required_corrections,
            "status": rw.status,
            "round_number": rw.round_number,
            "requested_at": rw.requested_at,
            "resubmitted_at": rw.resubmitted_at,
        }
        for rw in reworks
    ]
    data["measurements"] = [
        {
            "id": m.id,
            "measurement_key": m.measurement_key,
            "label": m.label,
            "measured_value": m.measured_value,
            "unit": m.unit,
            "min_acceptable": m.min_acceptable,
            "max_acceptable": m.max_acceptable,
            "is_within_range": m.is_within_range,
            "notes": m.notes,
            "submission_round": m.submission_round,
            "recorded_at": m.recorded_at,
        }
        for m in measurements
    ]
    data["audit_logs"] = [
        {
            "id": al.id,
            "action": al.action,
            "entity_type": al.entity_type,
            "details": al.details_json or {},
            "created_at": al.created_at,
        }
        for al in audit_logs
    ]
    return data


@router.post("/{work_order_id}/assign")
def assign_work_order(
    work_order_id: int,
    payload: WorkOrderAssignRequest,
    current_user: User = Depends(require_roles("admin", "supervisor")),
    db: Session = Depends(get_db),
):
    wo = (
        db.query(WorkOrder)
        .filter(WorkOrder.id == work_order_id, WorkOrder.company_id == current_user.company_id)
        .first()
    )
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    if payload.technician_id:
        tech = (
            db.query(User)
            .filter(User.id == payload.technician_id, User.company_id == current_user.company_id)
            .first()
        )
        if not tech or tech.role.name != "technician":
            raise HTTPException(status_code=400, detail="Invalid technician")
        wo.assigned_technician_id = tech.id
        if wo.status == "created":
            wo.status = "assigned"
        notify_user(
            db,
            company_id=current_user.company_id,
            user_id=tech.id,
            work_order_id=wo.id,
            title=f"Work Order Assigned: {wo.work_order_code}",
            message=f"Please review instructions and begin '{wo.title}'.",
            notification_type="assignment",
        )

    if payload.supervisor_id:
        sup = (
            db.query(User)
            .filter(User.id == payload.supervisor_id, User.company_id == current_user.company_id)
            .first()
        )
        if not sup or sup.role.name not in ("supervisor", "admin"):
            raise HTTPException(status_code=400, detail="Invalid supervisor")
        wo.assigned_supervisor_id = sup.id

    db.query(WorkAssignment).filter(WorkAssignment.work_order_id == wo.id).update({"is_active": False})
    db.add(
        WorkAssignment(
            work_order_id=wo.id,
            technician_id=wo.assigned_technician_id,
            supervisor_id=wo.assigned_supervisor_id,
            assigned_by=current_user.id,
            notes=payload.notes,
            is_active=True,
        )
    )
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="work_order_assigned",
        entity_type="work_order",
        entity_id=wo.id,
        details={
            "technician_id": wo.assigned_technician_id,
            "supervisor_id": wo.assigned_supervisor_id,
        },
    )
    db.commit()
    db.refresh(wo)
    return _wo_summary(wo)


@router.post("/{work_order_id}/status")
def update_work_order_status(
    work_order_id: int,
    payload: WorkOrderStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    _check_wo_access(wo, current_user)

    role_name = current_user.role.name if current_user.role else ""
    if payload.status in ("approved", "rejected", "rework_required", "completed") and role_name == "technician":
        raise HTTPException(status_code=403, detail="Technicians cannot approve, reject, or finalize work orders")

    prev = wo.status
    wo.status = payload.status
    if payload.status == "in_progress" and not wo.start_date:
        wo.start_date = datetime.now(timezone.utc).replace(tzinfo=None)
    if payload.status == "completed":
        wo.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)

    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="work_order_status_changed",
        entity_type="work_order",
        entity_id=wo.id,
        details={"from": prev, "to": wo.status, "notes": payload.notes},
    )
    db.commit()
    db.refresh(wo)
    return _wo_summary(wo)


@router.post("/{work_order_id}/submit-for-verification")
def submit_work_order_for_verification(
    work_order_id: int,
    current_user: User = Depends(require_roles("technician", "admin")),
    db: Session = Depends(get_db),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")
    _check_wo_access(wo, current_user)

    # Mark open rework requests as resubmitted
    open_reworks = (
        db.query(ReworkRequest)
        .filter(ReworkRequest.work_order_id == wo.id, ReworkRequest.status.in_(["open", "in_progress"]))
        .all()
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for rw in open_reworks:
        rw.status = "resubmitted"
        rw.resubmitted_at = now

    wo.status = "evidence_submitted"
    log_audit(
        db,
        company_id=wo.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="work_order_evidence_submitted",
        entity_type="work_order",
        entity_id=wo.id,
        details={"round": wo.current_round},
    )
    wo.status = "ai_verification_processing"
    db.flush()

    evidence_files = db.query(EvidenceFile).filter(EvidenceFile.work_order_id == wo.id).all()
    ai_results = verify_work_order_evidence(db, wo, evidence_files)
    qs = calculate_quality_score(db, wo)

    cat = wo.work_category
    auto_approve = (
        cat is not None
        and cat.supervisor_approval_required is False
        and not qs.mandatory_override_triggered
        and not (qs.failed_criteria_json or [])
        and not (qs.missing_evidence_json or [])
        and (qs.overall_score is None or qs.overall_score >= cat.min_acceptable_score)
    )

    if auto_approve:
        wo.status = "approved"
        notify_user(
            db,
            company_id=wo.company_id,
            user_id=wo.assigned_technician_id,
            work_order_id=wo.id,
            title=f"Work Auto-Approved: {wo.work_order_code}",
            message=f"All category criteria passed (Score: {qs.overall_score or 'N/A'}/100) without mandatory supervisor review.",
            notification_type="approval",
        )
    else:
        wo.status = "quality_review_required"
        notify_user(
            db,
            company_id=wo.company_id,
            user_id=wo.assigned_supervisor_id,
            work_order_id=wo.id,
            title=f"Quality Review Ready: {wo.work_order_code}",
            message=f"Evidence submitted & verified (Score: {qs.overall_score or 'N/A'}/100 - {qs.status_label}).",
            notification_type="review_required",
        )

    log_audit(
        db,
        company_id=wo.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="work_order_submitted_for_verification",
        entity_type="work_order",
        entity_id=wo.id,
        details={"ai_results_count": len(ai_results), "quality_score": qs.overall_score, "status": wo.status},
    )
    db.commit()
    return {
        "work_order_id": wo.id,
        "status": wo.status,
        "quality_score": qs.overall_score,
        "status_label": qs.status_label,
        "ai_verification_count": len(ai_results),
    }


@router.get("/{work_order_id}/measurements")
def list_work_order_measurements(
    work_order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = ensure_work_order_access(db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(), current_user)
    rows = (
        db.query(WorkOrderMeasurement)
        .filter(WorkOrderMeasurement.work_order_id == wo.id)
        .order_by(WorkOrderMeasurement.submission_round.desc(), WorkOrderMeasurement.recorded_at.desc())
        .all()
    )
    return [
        {
            "id": m.id,
            "measurement_key": m.measurement_key,
            "label": m.label,
            "measured_value": m.measured_value,
            "unit": m.unit,
            "min_acceptable": m.min_acceptable,
            "max_acceptable": m.max_acceptable,
            "is_within_range": m.is_within_range,
            "notes": m.notes,
            "submission_round": m.submission_round,
            "recorded_at": m.recorded_at,
        }
        for m in rows
    ]


@router.post("/{work_order_id}/measurements", status_code=status.HTTP_201_CREATED)
def submit_work_order_measurements(
    work_order_id: int,
    payload: WorkOrderMeasurementsSubmitRequest,
    current_user: User = Depends(require_roles("technician", "admin", "supervisor")),
    db: Session = Depends(get_db),
):
    wo = ensure_work_order_access(db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(), current_user)
    req_list = (
        wo.measurement_requirements_json
        if wo.measurement_requirements_json is not None
        else (wo.work_category.required_measurements_json if wo.work_category else [])
    ) or []
    req_map = {r.get("key"): r for r in req_list if r.get("key")}

    saved = []
    for entry in payload.measurements:
        cfg = req_map.get(entry.measurement_key, {})
        min_v = cfg.get("min_value")
        max_v = cfg.get("max_value")
        in_range = True
        if min_v is not None and entry.measured_value < float(min_v):
            in_range = False
        if max_v is not None and entry.measured_value > float(max_v):
            in_range = False

        existing = (
            db.query(WorkOrderMeasurement)
            .filter(
                WorkOrderMeasurement.work_order_id == wo.id,
                WorkOrderMeasurement.measurement_key == entry.measurement_key,
                WorkOrderMeasurement.submission_round == wo.current_round,
            )
            .first()
        )
        label = entry.label or cfg.get("label") or entry.measurement_key
        unit = entry.unit or cfg.get("unit") or ""

        if existing:
            existing.label = label
            existing.measured_value = entry.measured_value
            existing.unit = unit
            existing.min_acceptable = float(min_v) if min_v is not None else None
            existing.max_acceptable = float(max_v) if max_v is not None else None
            existing.is_within_range = in_range
            existing.notes = entry.notes
            existing.submitted_by = current_user.id
            row = existing
        else:
            row = WorkOrderMeasurement(
                work_order_id=wo.id,
                company_id=wo.company_id,
                submitted_by=current_user.id,
                measurement_key=entry.measurement_key,
                label=label,
                measured_value=entry.measured_value,
                unit=unit,
                min_acceptable=float(min_v) if min_v is not None else None,
                max_acceptable=float(max_v) if max_v is not None else None,
                is_within_range=in_range,
                notes=entry.notes,
                submission_round=wo.current_round,
            )
            db.add(row)
        saved.append(row)

    if wo.status in ("created", "assigned", "rework_required"):
        wo.status = "in_progress"

    db.flush()
    log_audit(
        db,
        company_id=wo.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="measurements_submitted",
        entity_type="work_order",
        entity_id=wo.id,
        details={"count": len(saved), "round": wo.current_round},
    )
    db.commit()
    return [
        {
            "id": m.id,
            "measurement_key": m.measurement_key,
            "label": m.label,
            "measured_value": m.measured_value,
            "unit": m.unit,
            "min_acceptable": m.min_acceptable,
            "max_acceptable": m.max_acceptable,
            "is_within_range": m.is_within_range,
            "notes": m.notes,
            "submission_round": m.submission_round,
            "recorded_at": m.recorded_at,
        }
        for m in saved
    ]
