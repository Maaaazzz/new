import uuid
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth.security import ensure_work_order_access, get_current_user, require_roles
from app.config import get_settings
from app.database import get_db
from app.models.entities import AIVerificationResult, EvidenceFile, User, WorkOrder
from app.services.ai_verification import compute_dhash, compute_sha256, verify_work_order_evidence
from app.services.audit_service import log_audit

router = APIRouter(prefix="/evidence", tags=["Evidence & AI Verification"])

ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}


def _check_wo_company(wo: Optional[WorkOrder], user: User) -> WorkOrder:
    return ensure_work_order_access(wo, user)


@router.post("/work-orders/{work_order_id}/upload", status_code=status.HTTP_201_CREATED)
async def upload_evidence_image(
    work_order_id: int,
    evidence_type: str = Form(...),
    caption: Optional[str] = Form(None),
    checklist_item_id: Optional[int] = Form(None),
    location_lat: Optional[float] = Form(None),
    location_lng: Optional[float] = Form(None),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("technician", "admin", "supervisor")),
    db: Session = Depends(get_db),
):
    if evidence_type not in ("before", "after", "during", "checklist_item", "iot_snapshot"):
        raise HTTPException(status_code=400, detail="Invalid evidence_type")

    wo = _check_wo_company(db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(), current_user)

    content_type = (file.content_type or "image/jpeg").lower()
    if content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported image MIME type: {content_type}")

    settings = get_settings()
    raw_bytes = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(raw_bytes) == 0 or len(raw_bytes) > max_bytes:
        raise HTTPException(status_code=400, detail="File is empty or exceeds max upload size")

    ext = Path(file.filename or "image.jpg").suffix.lower() or ".jpg"
    if ext not in (".jpg", ".jpeg", ".png", ".webp"):
        ext = ".jpg"

    wo_dir = settings.upload_path / f"company_{wo.company_id}" / f"wo_{wo.id}"
    wo_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{evidence_type}_r{wo.current_round}_{uuid.uuid4().hex[:10]}{ext}"
    stored_path = wo_dir / stored_name
    stored_path.write_bytes(raw_bytes)

    sha256_val = compute_sha256(raw_bytes)
    dhash_val = None
    try:
        arr = np.frombuffer(raw_bytes, dtype=np.uint8)
        decoded = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if decoded is not None:
            dhash_val = compute_dhash(decoded)
    except Exception:
        dhash_val = None

    ef = EvidenceFile(
        work_order_id=wo.id,
        company_id=wo.company_id,
        uploaded_by=current_user.id,
        evidence_type=evidence_type,
        checklist_item_id=checklist_item_id,
        file_name=file.filename or stored_name,
        file_path=str(stored_path),
        mime_type=content_type,
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha256_val,
        perceptual_hash=dhash_val,
        caption=caption,
        location_lat=location_lat,
        location_lng=location_lng,
        submission_round=wo.current_round,
    )
    db.add(ef)

    if wo.status in ("created", "assigned", "rework_required"):
        wo.status = "in_progress"

    db.flush()
    log_audit(
        db,
        company_id=wo.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="evidence_uploaded",
        entity_type="evidence_file",
        entity_id=ef.id,
        details={"evidence_type": evidence_type, "file_name": ef.file_name, "round": wo.current_round},
    )
    db.commit()
    db.refresh(ef)

    return {
        "id": ef.id,
        "work_order_id": ef.work_order_id,
        "evidence_type": ef.evidence_type,
        "file_name": ef.file_name,
        "file_size_bytes": ef.file_size_bytes,
        "sha256_hash": ef.sha256_hash,
        "submission_round": ef.submission_round,
        "download_url": f"/api/v1/evidence/files/{ef.id}",
        "created_at": ef.created_at,
    }


@router.get("/work-orders/{work_order_id}")
def list_work_order_evidence(
    work_order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = _check_wo_company(db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(), current_user)
    files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.work_order_id == wo.id)
        .order_by(EvidenceFile.created_at.desc())
        .all()
    )
    return [
        {
            "id": ef.id,
            "work_order_id": ef.work_order_id,
            "evidence_type": ef.evidence_type,
            "checklist_item_id": ef.checklist_item_id,
            "file_name": ef.file_name,
            "mime_type": ef.mime_type,
            "file_size_bytes": ef.file_size_bytes,
            "caption": ef.caption,
            "submission_round": ef.submission_round,
            "is_archived": ef.is_archived,
            "download_url": f"/api/v1/evidence/files/{ef.id}",
            "created_at": ef.created_at,
        }
        for ef in files
    ]


@router.get("/files/{file_id}")
def download_evidence_file(
    file_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ef = db.query(EvidenceFile).filter(EvidenceFile.id == file_id).first()
    if not ef:
        raise HTTPException(status_code=404, detail="Evidence file not found")
    wo = db.query(WorkOrder).filter(WorkOrder.id == ef.work_order_id).first()
    ensure_work_order_access(wo, current_user)
    p = Path(ef.file_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Stored image file missing on disk")
    return FileResponse(path=str(p), media_type=ef.mime_type, filename=ef.file_name)


@router.post("/work-orders/{work_order_id}/verify")
def run_ai_verification(
    work_order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = _check_wo_company(db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(), current_user)
    files = db.query(EvidenceFile).filter(EvidenceFile.work_order_id == wo.id).all()
    results = verify_work_order_evidence(db, wo, files)

    log_audit(
        db,
        company_id=wo.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="ai_verification_executed",
        entity_type="work_order",
        entity_id=wo.id,
        details={"result_count": len(results)},
    )
    db.commit()
    return [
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
        for r in results
    ]


@router.get("/work-orders/{work_order_id}/ai-results")
def get_ai_verification_results(
    work_order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = _check_wo_company(db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(), current_user)
    results = db.query(AIVerificationResult).filter(AIVerificationResult.work_order_id == wo.id).all()
    return [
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
        for r in results
    ]
