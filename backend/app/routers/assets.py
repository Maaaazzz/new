from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.security import get_current_user, require_roles
from app.database import get_db
from app.models.entities import Asset, User
from app.schemas.all_schemas import AssetCreate
from app.services.audit_service import log_audit

router = APIRouter(prefix="/assets", tags=["Assets & Equipment"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    current_user: User = Depends(require_roles("admin", "supervisor")),
    db: Session = Depends(get_db),
):
    dup = (
        db.query(Asset)
        .filter(Asset.company_id == current_user.company_id, Asset.asset_code == payload.asset_code.strip())
        .first()
    )
    if dup:
        raise HTTPException(status_code=400, detail="Asset code already exists in your company")

    asset = Asset(
        company_id=current_user.company_id,
        department_id=payload.department_id,
        work_category_id=payload.work_category_id,
        asset_code=payload.asset_code.strip(),
        name=payload.name.strip(),
        manufacturer=payload.manufacturer,
        model_number=payload.model_number,
        location=payload.location,
        metadata_json=payload.metadata,
    )
    db.add(asset)
    db.flush()
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="asset_created",
        entity_type="asset",
        entity_id=asset.id,
        details={"asset_code": asset.asset_code, "name": asset.name},
    )
    db.commit()
    db.refresh(asset)
    return {
        "id": asset.id,
        "company_id": asset.company_id,
        "department_id": asset.department_id,
        "work_category_id": asset.work_category_id,
        "asset_code": asset.asset_code,
        "name": asset.name,
        "manufacturer": asset.manufacturer,
        "model_number": asset.model_number,
        "location": asset.location,
        "status": asset.status,
        "metadata": asset.metadata_json or {},
        "created_at": asset.created_at,
    }


@router.get("")
def list_assets(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assets = (
        db.query(Asset)
        .filter(Asset.company_id == current_user.company_id)
        .order_by(Asset.created_at.desc())
        .all()
    )
    return [
        {
            "id": a.id,
            "company_id": a.company_id,
            "department_id": a.department_id,
            "work_category_id": a.work_category_id,
            "asset_code": a.asset_code,
            "name": a.name,
            "manufacturer": a.manufacturer,
            "model_number": a.model_number,
            "location": a.location,
            "status": a.status,
            "metadata": a.metadata_json or {},
            "created_at": a.created_at,
        }
        for a in assets
    ]
