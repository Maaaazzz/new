from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.security import get_current_user, hash_password, require_roles
from app.database import get_db
from app.models.entities import (
    Company,
    Department,
    Industry,
    IoTDevice,
    QualityScore,
    ReworkRequest,
    Role,
    User,
    WorkCategory,
    WorkOrder,
)
from app.schemas.all_schemas import (
    CompanyOut,
    CompanyUpdateRequest,
    DepartmentCreate,
    DepartmentOut,
    IndustryCreate,
    IndustryOut,
    UserCreateRequest,
    UserOut,
    UserUpdateRequest,
)
from app.services.audit_service import log_audit
from app.services.industry_service import ensure_default_industries

router = APIRouter(prefix="/admin", tags=["Admin & Company Management"])


def _user_out(u: User) -> UserOut:
    return UserOut(
        id=u.id,
        company_id=u.company_id,
        department_id=u.department_id,
        role=u.role.name if u.role else "technician",
        full_name=u.full_name,
        email=u.email,
        phone=u.phone,
        is_active=u.is_active,
        created_at=u.created_at,
    )


@router.get("/company", response_model=CompanyOut)
def get_company(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    company = db.query(Company).filter(Company.id == current_user.company_id).first()
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    return company


@router.put("/company", response_model=CompanyOut)
def update_company(
    payload: CompanyUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    company = db.query(Company).filter(Company.id == current_user.company_id).first()
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(company, field, value)
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="company_updated",
        entity_type="company",
        entity_id=company.id,
    )
    db.commit()
    db.refresh(company)
    return company


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Department)
        .filter(Department.company_id == current_user.company_id, Department.name == payload.name.strip())
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Department already exists")
    dept = Department(
        company_id=current_user.company_id,
        name=payload.name.strip(),
        description=payload.description,
    )
    db.add(dept)
    db.flush()
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="department_created",
        entity_type="department",
        entity_id=dept.id,
        details={"name": dept.name},
    )
    db.commit()
    db.refresh(dept)
    return dept


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(Department)
        .filter(Department.company_id == current_user.company_id)
        .order_by(Department.name.asc())
        .all()
    )


@router.post("/industries", response_model=IndustryOut, status_code=status.HTTP_201_CREATED)
def create_industry(
    payload: IndustryCreate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Industry)
        .filter(Industry.company_id == current_user.company_id, func.lower(Industry.name) == payload.name.strip().lower())
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Industry already exists for this company")
    ind = Industry(
        company_id=current_user.company_id,
        name=payload.name.strip(),
        description=payload.description,
        is_default=False,
    )
    db.add(ind)
    db.flush()
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="industry_created",
        entity_type="industry",
        entity_id=ind.id,
        details={"name": ind.name},
    )
    db.commit()
    db.refresh(ind)
    return ind


@router.get("/industries", response_model=list[IndustryOut])
def list_industries(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Industry)
        .filter(Industry.company_id == current_user.company_id)
        .order_by(Industry.name.asc())
        .all()
    )
    if not rows:
        ensure_default_industries(db, current_user.company_id)
        db.commit()
        rows = (
            db.query(Industry)
            .filter(Industry.company_id == current_user.company_id)
            .order_by(Industry.name.asc())
            .all()
        )
    return rows


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    role = db.query(Role).filter(Role.name == payload.role).first()
    if not role:
        raise HTTPException(status_code=400, detail="Invalid role")

    if payload.department_id:
        dept = (
            db.query(Department)
            .filter(Department.id == payload.department_id, Department.company_id == current_user.company_id)
            .first()
        )
        if not dept:
            raise HTTPException(status_code=404, detail="Department not found in your company")

    new_user = User(
        company_id=current_user.company_id,
        department_id=payload.department_id,
        role_id=role.id,
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        phone=payload.phone,
        password_hash=hash_password(payload.password),
    )
    db.add(new_user)
    db.flush()
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="user_created",
        entity_type="user",
        entity_id=new_user.id,
        details={"email": new_user.email, "role": payload.role},
    )
    db.commit()
    db.refresh(new_user)
    return _user_out(new_user)


@router.get("/users", response_model=list[UserOut])
def list_users(
    role: str | None = None,
    current_user: User = Depends(require_roles("admin", "supervisor")),
    db: Session = Depends(get_db),
):
    q = db.query(User).filter(User.company_id == current_user.company_id)
    if role:
        q = q.join(Role).filter(Role.name == role)
    return [_user_out(u) for u in q.order_by(User.created_at.desc()).all()]


@router.put("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id, User.company_id == current_user.company_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    data = payload.model_dump(exclude_unset=True)
    role_val = data.pop("role", None)
    if role_val:
        role = db.query(Role).filter(Role.name == role_val).first()
        if not role:
            raise HTTPException(status_code=400, detail="Invalid role")
        user.role_id = role.id
    if "department_id" in data and data["department_id"] is not None:
        dept = (
            db.query(Department)
            .filter(Department.id == data["department_id"], Department.company_id == current_user.company_id)
            .first()
        )
        if not dept:
            raise HTTPException(status_code=404, detail="Department not found in your company")
    for k, v in data.items():
        setattr(user, k, v)
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="user_updated",
        entity_type="user",
        entity_id=user.id,
    )
    db.commit()
    db.refresh(user)
    return _user_out(user)


@router.get("/dashboard")
def get_admin_dashboard(
    current_user: User = Depends(require_roles("admin", "supervisor")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cid = current_user.company_id
    wos = db.query(WorkOrder).filter(WorkOrder.company_id == cid).all()

    status_counts: dict[str, int] = {}
    for wo in wos:
        status_counts[wo.status] = status_counts.get(wo.status, 0) + 1

    devices = db.query(IoTDevice).filter(IoTDevice.company_id == cid).all()
    active_iot = sum(1 for d in devices if d.connection_status == "online")
    offline_iot = sum(1 for d in devices if d.connection_status != "online")

    # Latest quality score per work order
    latest_scores_map: dict[int, float] = {}
    all_scores = (
        db.query(QualityScore)
        .filter(QualityScore.company_id == cid, QualityScore.overall_score.isnot(None))
        .order_by(QualityScore.calculated_at.asc())
        .all()
    )
    for qs in all_scores:
        if qs.overall_score is not None:
            latest_scores_map[qs.work_order_id] = qs.overall_score

    avg_score = round(sum(latest_scores_map.values()) / len(latest_scores_map), 2) if latest_scores_map else None

    # Quality Score Distribution buckets
    dist = {"90_100": 0, "75_89": 0, "50_74": 0, "below_50": 0}
    for s in latest_scores_map.values():
        if s >= 90:
            dist["90_100"] += 1
        elif s >= 75:
            dist["75_89"] += 1
        elif s >= 50:
            dist["50_74"] += 1
        else:
            dist["below_50"] += 1

    # Department performance
    depts = {d.id: d.name for d in db.query(Department).filter(Department.company_id == cid).all()}
    dept_stats: dict[str, dict[str, Any]] = {}
    for wo in wos:
        dname = depts.get(wo.department_id, "Unassigned")
        entry = dept_stats.setdefault(dname, {"department": dname, "total": 0, "completed": 0, "scores": []})
        entry["total"] += 1
        if wo.status in ("approved", "completed"):
            entry["completed"] += 1
        if wo.id in latest_scores_map:
            entry["scores"].append(latest_scores_map[wo.id])
    dept_performance = [
        {
            "department": v["department"],
            "total_work_orders": v["total"],
            "completed_work_orders": v["completed"],
            "avg_quality_score": round(sum(v["scores"]) / len(v["scores"]), 2) if v["scores"] else None,
        }
        for v in dept_stats.values()
    ]

    # Work Category performance
    cats = {c.id: c.name for c in db.query(WorkCategory).filter(WorkCategory.company_id == cid).all()}
    cat_stats: dict[str, dict[str, Any]] = {}
    for wo in wos:
        cname = cats.get(wo.work_category_id, "Other")
        entry = cat_stats.setdefault(cname, {"category": cname, "total": 0, "approved": 0, "scores": []})
        entry["total"] += 1
        if wo.status in ("approved", "completed"):
            entry["approved"] += 1
        if wo.id in latest_scores_map:
            entry["scores"].append(latest_scores_map[wo.id])
    category_performance = [
        {
            "category": v["category"],
            "total_work_orders": v["total"],
            "approved_or_completed": v["approved"],
            "avg_quality_score": round(sum(v["scores"]) / len(v["scores"]), 2) if v["scores"] else None,
        }
        for v in cat_stats.values()
    ]

    # Monthly verification & rework trends (grouped by YYYY-MM)
    monthly_verifications: dict[str, int] = {}
    for wo in wos:
        key = wo.created_at.strftime("%Y-%m")
        monthly_verifications[key] = monthly_verifications.get(key, 0) + 1

    reworks = db.query(ReworkRequest).filter(ReworkRequest.company_id == cid).all()
    rework_trends_map: dict[str, int] = {}
    for rw in reworks:
        key = rw.requested_at.strftime("%Y-%m")
        rework_trends_map[key] = rework_trends_map.get(key, 0) + 1

    return {
        "kpis": {
            "total_work_orders": len(wos),
            "assigned_work": status_counts.get("assigned", 0),
            "in_progress": status_counts.get("in_progress", 0),
            "pending_ai_verification": status_counts.get("evidence_submitted", 0)
            + status_counts.get("ai_verification_processing", 0),
            "pending_supervisor_review": status_counts.get("quality_review_required", 0),
            "approved_work": status_counts.get("approved", 0) + status_counts.get("completed", 0),
            "rejected_work": status_counts.get("rejected", 0),
            "rework_required": status_counts.get("rework_required", 0),
            "active_iot_devices": active_iot,
            "offline_iot_devices": offline_iot,
            "average_quality_score": avg_score,
        },
        "charts": {
            "work_completion": status_counts,
            "quality_score_distribution": dist,
            "department_performance": dept_performance,
            "work_category_performance": category_performance,
            "monthly_verification_trends": [
                {"month": m, "count": c} for m, c in sorted(monthly_verifications.items())
            ],
            "rework_trends": [
                {"month": m, "count": c} for m, c in sorted(rework_trends_map.items())
            ],
        },
    }
