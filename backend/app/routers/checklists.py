from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.security import ensure_work_order_access, get_current_user, require_roles
from app.database import get_db
from app.models.entities import (
    Checklist,
    ChecklistItem,
    ChecklistResponse,
    User,
    WorkCategory,
    WorkOrder,
)
from app.schemas.all_schemas import ChecklistCreate, ChecklistSubmitRequest, ChecklistUpdate
from app.services.audit_service import log_audit
from app.services.checklist_engine import evaluate_checklist_for_work_order

router = APIRouter(prefix="/checklists", tags=["Dynamic Checklists"])


def _checklist_to_dict(chk: Checklist) -> dict:
    return {
        "id": chk.id,
        "company_id": chk.company_id,
        "work_category_id": chk.work_category_id,
        "title": chk.title,
        "description": chk.description,
        "version": chk.version,
        "is_active": chk.is_active,
        "created_at": chk.created_at,
        "items": [
            {
                "id": it.id,
                "item_order": it.item_order,
                "item_name": it.item_name,
                "description": it.description,
                "item_type": it.item_type,
                "is_required": it.is_required,
                "options": it.options_json or [],
                "expected_result": it.expected_result,
                "min_value": it.min_value,
                "max_value": it.max_value,
                "unit": it.unit,
                "acceptance_criteria": it.acceptance_criteria,
            }
            for it in chk.items
        ],
    }


def _add_checklist_items(db: Session, checklist_id: int, items: list) -> None:
    for idx, item in enumerate(items, start=1):
        db.add(
            ChecklistItem(
                checklist_id=checklist_id,
                item_order=item.item_order or idx,
                item_name=item.item_name.strip(),
                description=item.description,
                item_type=item.item_type,
                is_required=item.is_required,
                options_json=item.options,
                expected_result=item.expected_result,
                min_value=item.min_value,
                max_value=item.max_value,
                unit=item.unit,
                acceptance_criteria=item.acceptance_criteria,
            )
        )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_checklist(
    payload: ChecklistCreate,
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

    chk = Checklist(
        company_id=current_user.company_id,
        work_category_id=cat.id,
        title=payload.title.strip(),
        description=payload.description,
        created_by=current_user.id,
    )
    db.add(chk)
    db.flush()

    _add_checklist_items(db, chk.id, payload.items)

    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="checklist_created",
        entity_type="checklist",
        entity_id=chk.id,
        details={"title": chk.title, "item_count": len(payload.items)},
    )
    db.commit()
    db.refresh(chk)
    return _checklist_to_dict(chk)


@router.get("")
def list_checklists(
    work_category_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Checklist).filter(Checklist.company_id == current_user.company_id, Checklist.is_active == True)  # noqa: E712
    if work_category_id:
        q = q.filter(Checklist.work_category_id == work_category_id)
    return [_checklist_to_dict(c) for c in q.order_by(Checklist.created_at.desc()).all()]


@router.put("/{checklist_id}")
def update_checklist(
    checklist_id: int,
    payload: ChecklistUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    chk = (
        db.query(Checklist)
        .filter(Checklist.id == checklist_id, Checklist.company_id == current_user.company_id, Checklist.is_active == True)  # noqa: E712
        .first()
    )
    if not chk:
        raise HTTPException(status_code=404, detail="Checklist not found")

    target_cat_id = payload.work_category_id or chk.work_category_id
    if payload.work_category_id:
        cat = (
            db.query(WorkCategory)
            .filter(WorkCategory.id == target_cat_id, WorkCategory.company_id == current_user.company_id)
            .first()
        )
        if not cat:
            raise HTTPException(status_code=404, detail="Work category not found")

    item_ids = [it.id for it in chk.items]
    has_responses = (
        bool(item_ids)
        and db.query(ChecklistResponse).filter(ChecklistResponse.checklist_item_id.in_(item_ids)).first() is not None
    )

    if payload.items is not None and has_responses:
        # Preserve prior responses by creating a new active version of this checklist
        chk.is_active = False
        new_chk = Checklist(
            company_id=current_user.company_id,
            work_category_id=target_cat_id,
            title=(payload.title or chk.title).strip(),
            description=payload.description if payload.description is not None else chk.description,
            version=(chk.version or 1) + 1,
            is_active=True,
            created_by=current_user.id,
        )
        db.add(new_chk)
        db.flush()
        _add_checklist_items(db, new_chk.id, payload.items)
        target_chk = new_chk
    else:
        chk.work_category_id = target_cat_id
        if payload.title is not None:
            chk.title = payload.title.strip()
        if payload.description is not None:
            chk.description = payload.description
        if payload.items is not None:
            db.query(ChecklistItem).filter(ChecklistItem.checklist_id == chk.id).delete()
            _add_checklist_items(db, chk.id, payload.items)
        target_chk = chk

    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="checklist_updated",
        entity_type="checklist",
        entity_id=target_chk.id,
        details={"title": target_chk.title, "version": target_chk.version},
    )
    db.commit()
    db.refresh(target_chk)
    return _checklist_to_dict(target_chk)


@router.delete("/{checklist_id}")
def delete_checklist(
    checklist_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    chk = (
        db.query(Checklist)
        .filter(Checklist.id == checklist_id, Checklist.company_id == current_user.company_id, Checklist.is_active == True)  # noqa: E712
        .first()
    )
    if not chk:
        raise HTTPException(status_code=404, detail="Checklist not found")
    chk.is_active = False
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="checklist_deactivated",
        entity_type="checklist",
        entity_id=chk.id,
        details={"title": chk.title},
    )
    db.commit()
    return {"deleted": True, "id": checklist_id}


@router.get("/work-orders/{work_order_id}")
def get_work_order_checklist(
    work_order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wo = ensure_work_order_access(
        db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(),
        current_user,
    )

    checklists = (
        db.query(Checklist)
        .filter(
            Checklist.company_id == current_user.company_id,
            Checklist.work_category_id == wo.work_category_id,
            Checklist.is_active == True,  # noqa: E712
        )
        .all()
    )
    evaluation = evaluate_checklist_for_work_order(db, wo)

    previous_responses: dict[int, dict] = {}
    if wo.current_round > 1:
        prev_rows = (
            db.query(ChecklistResponse)
            .filter(
                ChecklistResponse.work_order_id == wo.id,
                ChecklistResponse.submission_round == wo.current_round - 1,
            )
            .all()
        )
        for pr in prev_rows:
            previous_responses[pr.checklist_item_id] = {
                "response_value": pr.response_value,
                "numeric_value": pr.numeric_value,
                "notes": pr.notes,
            }

    return {
        "work_order_id": wo.id,
        "current_round": wo.current_round,
        "checklists": [_checklist_to_dict(c) for c in checklists],
        "evaluation": evaluation,
        "previous_responses": previous_responses,
    }


@router.post("/work-orders/{work_order_id}/submit")
def submit_checklist_responses(
    work_order_id: int,
    payload: ChecklistSubmitRequest,
    current_user: User = Depends(require_roles("technician", "admin")),
    db: Session = Depends(get_db),
):
    wo = ensure_work_order_access(
        db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first(),
        current_user,
    )

    valid_items = {
        item.id: item
        for chk in db.query(Checklist)
        .filter(Checklist.company_id == current_user.company_id, Checklist.work_category_id == wo.work_category_id)
        .all()
        for item in chk.items
    }

    for resp_in in payload.responses:
        if resp_in.checklist_item_id not in valid_items:
            raise HTTPException(status_code=400, detail=f"Checklist item #{resp_in.checklist_item_id} does not belong to this work order category")

        existing = (
            db.query(ChecklistResponse)
            .filter(
                ChecklistResponse.work_order_id == wo.id,
                ChecklistResponse.checklist_item_id == resp_in.checklist_item_id,
                ChecklistResponse.submission_round == wo.current_round,
            )
            .first()
        )
        if existing:
            existing.response_value = resp_in.response_value
            existing.numeric_value = resp_in.numeric_value
            existing.notes = resp_in.notes
            existing.submitted_by = current_user.id
        else:
            db.add(
                ChecklistResponse(
                    work_order_id=wo.id,
                    checklist_item_id=resp_in.checklist_item_id,
                    submitted_by=current_user.id,
                    response_value=resp_in.response_value,
                    numeric_value=resp_in.numeric_value,
                    notes=resp_in.notes,
                    submission_round=wo.current_round,
                )
            )

    db.flush()
    evaluation = evaluate_checklist_for_work_order(db, wo)

    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        work_order_id=wo.id,
        action="checklist_submitted",
        entity_type="work_order",
        entity_id=wo.id,
        details={"round": wo.current_round, "checklist_score": evaluation["checklist_score"]},
    )
    db.commit()
    return evaluation
