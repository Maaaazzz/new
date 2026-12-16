from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.security import get_current_user, require_roles
from app.database import get_db
from app.models.entities import Department, InspectionStandard, User, WorkCategory
from app.schemas.all_schemas import (
    InspectionStandardCreate,
    WorkCategoryCreate,
    WorkCategoryUpdate,
)
from app.services.audit_service import log_audit

router = APIRouter(prefix="/categories", tags=["Universal Work Categories & Standards"])


def _cat_to_dict(c: WorkCategory) -> dict[str, Any]:
    return {
        "id": c.id,
        "company_id": c.company_id,
        "department_id": c.department_id,
        "name": c.name,
        "industry": c.industry,
        "work_type": c.work_type,
        "description": c.description,
        "default_asset_name": c.default_asset_name,
        "default_asset_code_prefix": c.default_asset_code_prefix,
        "work_instructions": c.work_instructions,
        "required_photos": c.required_photos_json or [],
        "required_measurements": c.required_measurements_json or [],
        "applicable_standards": c.applicable_standards_json or [],
        "expected_results": c.expected_results,
        "acceptable_ranges": c.acceptable_ranges_json or {},
        "required_sensors": c.required_sensors_json or [],
        "scoring_weights": c.scoring_weights_json or {},
        "acceptance_criteria": c.acceptance_criteria_json or {},
        "min_acceptable_score": c.min_acceptable_score,
        "supervisor_approval_required": c.supervisor_approval_required,
        "is_active": c.is_active,
        "created_at": c.created_at,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_work_category(
    payload: WorkCategoryCreate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if payload.department_id:
        dept = (
            db.query(Department)
            .filter(Department.id == payload.department_id, Department.company_id == current_user.company_id)
            .first()
        )
        if not dept:
            raise HTTPException(status_code=404, detail="Department not found in your company")

    weights_dict = payload.scoring_weights.model_dump() if payload.scoring_weights else None
    if weights_dict:
        total = sum(float(v) for v in weights_dict.values())
        if abs(total - 100.0) > 0.01:
            raise HTTPException(status_code=400, detail=f"Scoring weights must sum to 100 (got {total})")

    cat = WorkCategory(
        company_id=current_user.company_id,
        department_id=payload.department_id,
        name=payload.name.strip(),
        industry=payload.industry.strip(),
        work_type=payload.work_type.strip(),
        description=payload.description,
        default_asset_name=payload.default_asset_name,
        default_asset_code_prefix=payload.default_asset_code_prefix,
        work_instructions=payload.work_instructions,
        required_photos_json=[p.model_dump() for p in payload.required_photos],
        required_measurements_json=[m.model_dump() for m in payload.required_measurements],
        applicable_standards_json=payload.applicable_standards,
        expected_results=payload.expected_results,
        acceptable_ranges_json=payload.acceptable_ranges,
        required_sensors_json=[s.model_dump() for s in payload.required_sensors],
        scoring_weights_json=weights_dict,
        acceptance_criteria_json=payload.acceptance_criteria,
        min_acceptable_score=payload.min_acceptable_score,
        supervisor_approval_required=payload.supervisor_approval_required,
        created_by=current_user.id,
    )
    db.add(cat)
    db.flush()
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="work_category_created",
        entity_type="work_category",
        entity_id=cat.id,
        details={"name": cat.name, "industry": cat.industry},
    )
    db.commit()
    db.refresh(cat)
    return _cat_to_dict(cat)


@router.get("")
def list_work_categories(
    industry: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(WorkCategory).filter(WorkCategory.company_id == current_user.company_id)
    if industry:
        q = q.filter(WorkCategory.industry == industry)
    return [_cat_to_dict(c) for c in q.order_by(WorkCategory.created_at.desc()).all()]


@router.get("/{category_id}")
def get_work_category(
    category_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cat = (
        db.query(WorkCategory)
        .filter(WorkCategory.id == category_id, WorkCategory.company_id == current_user.company_id)
        .first()
    )
    if not cat:
        raise HTTPException(status_code=404, detail="Work category not found")
    return _cat_to_dict(cat)


@router.put("/{category_id}")
def update_work_category(
    category_id: int,
    payload: WorkCategoryUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    cat = (
        db.query(WorkCategory)
        .filter(WorkCategory.id == category_id, WorkCategory.company_id == current_user.company_id)
        .first()
    )
    if not cat:
        raise HTTPException(status_code=404, detail="Work category not found")

    data = payload.model_dump(exclude_unset=True)
    if "scoring_weights" in data and data["scoring_weights"] is not None:
        total = sum(float(v) for v in data["scoring_weights"].values())
        if abs(total - 100.0) > 0.01:
            raise HTTPException(status_code=400, detail=f"Scoring weights must sum to 100 (got {total})")
        cat.scoring_weights_json = data.pop("scoring_weights")
    if "required_photos" in data:
        cat.required_photos_json = data.pop("required_photos")
    if "required_measurements" in data:
        cat.required_measurements_json = data.pop("required_measurements")
    if "applicable_standards" in data:
        cat.applicable_standards_json = data.pop("applicable_standards")
    if "acceptable_ranges" in data:
        cat.acceptable_ranges_json = data.pop("acceptable_ranges")
    if "required_sensors" in data:
        cat.required_sensors_json = data.pop("required_sensors")
    if "acceptance_criteria" in data:
        cat.acceptance_criteria_json = data.pop("acceptance_criteria")

    for k, v in data.items():
        setattr(cat, k, v)

    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="work_category_updated",
        entity_type="work_category",
        entity_id=cat.id,
    )
    db.commit()
    db.refresh(cat)
    return _cat_to_dict(cat)


@router.post("/standards", status_code=status.HTTP_201_CREATED)
def create_inspection_standard(
    payload: InspectionStandardCreate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    cat = (
        db.query(WorkCategory)
        .filter(WorkCategory.id == payload.work_category_id, WorkCategory.company_id == current_user.company_id)
        .first()
    )
    if not cat:
        raise HTTPException(status_code=404, detail="Work category not found")
    std = InspectionStandard(
        company_id=current_user.company_id,
        work_category_id=cat.id,
        name=payload.name,
        standard_code=payload.standard_code,
        description=payload.description,
        acceptance_criteria_json=payload.acceptance_criteria,
        mandatory_pass_conditions_json=payload.mandatory_pass_conditions,
    )
    db.add(std)
    db.commit()
    db.refresh(std)
    return {
        "id": std.id,
        "work_category_id": std.work_category_id,
        "name": std.name,
        "standard_code": std.standard_code,
        "description": std.description,
        "acceptance_criteria": std.acceptance_criteria_json or {},
        "mandatory_pass_conditions": std.mandatory_pass_conditions_json or [],
    }


@router.get("/{category_id}/standards")
def list_category_standards(
    category_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stds = (
        db.query(InspectionStandard)
        .filter(
            InspectionStandard.company_id == current_user.company_id,
            InspectionStandard.work_category_id == category_id,
        )
        .all()
    )
    return [
        {
            "id": s.id,
            "work_category_id": s.work_category_id,
            "name": s.name,
            "standard_code": s.standard_code,
            "description": s.description,
            "acceptance_criteria": s.acceptance_criteria_json or {},
            "mandatory_pass_conditions": s.mandatory_pass_conditions_json or [],
        }
        for s in stds
    ]


@router.delete("/standards/{standard_id}")
def delete_inspection_standard(
    standard_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    std = (
        db.query(InspectionStandard)
        .filter(InspectionStandard.id == standard_id, InspectionStandard.company_id == current_user.company_id)
        .first()
    )
    if not std:
        raise HTTPException(status_code=404, detail="Inspection standard not found")
    db.delete(std)
    db.commit()
    return {"deleted": True, "id": standard_id}
