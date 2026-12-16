from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import (
    Checklist,
    ChecklistItem,
    ChecklistResponse,
    EvidenceFile,
    WorkOrder,
)


def evaluate_checklist_for_work_order(db: Session, work_order: WorkOrder) -> dict[str, Any]:
    checklists = (
        db.query(Checklist)
        .filter(
            Checklist.company_id == work_order.company_id,
            Checklist.work_category_id == work_order.work_category_id,
            Checklist.is_active == True,  # noqa: E712
        )
        .all()
    )

    all_items: list[ChecklistItem] = []
    for chk in checklists:
        all_items.extend(chk.items)

    if not all_items:
        return {
            "total_items": 0,
            "required_items": 0,
            "completed_items": 0,
            "passed_items": 0,
            "failed_items": [],
            "missing_items": [],
            "out_of_range_items": [],
            "is_complete": True,
            "checklist_score": None,
            "items_detail": [],
        }

    responses = (
        db.query(ChecklistResponse)
        .filter(
            ChecklistResponse.work_order_id == work_order.id,
            ChecklistResponse.submission_round == work_order.current_round,
        )
        .all()
    )
    resp_by_item = {r.checklist_item_id: r for r in responses}

    evidence_by_item = {
        ef.checklist_item_id
        for ef in db.query(EvidenceFile)
        .filter(
            EvidenceFile.work_order_id == work_order.id,
            EvidenceFile.is_archived == False,  # noqa: E712
            EvidenceFile.checklist_item_id.isnot(None),
        )
        .all()
    }

    missing_items: list[str] = []
    failed_items: list[str] = []
    out_of_range_items: list[str] = []
    items_detail: list[dict[str, Any]] = []

    required_count = 0
    completed_count = 0
    passed_count = 0

    for item in all_items:
        if item.is_required:
            required_count += 1
        resp = resp_by_item.get(item.id)
        has_image = item.id in evidence_by_item

        item_passed: bool | None = None
        msg = "Not submitted"

        if item.item_type == "image":
            if has_image or (resp and resp.response_value):
                completed_count += 1
                item_passed = True
                passed_count += 1
                msg = "Image evidence attached"
            elif item.is_required:
                missing_items.append(f"{item.item_name} (required image missing)")
                item_passed = False
                msg = "Required image evidence missing"
        elif resp is None or (resp.response_value is None and resp.numeric_value is None):
            if item.is_required:
                missing_items.append(f"{item.item_name} (required response missing)")
                item_passed = False
                msg = "Required item unanswered"
        else:
            completed_count += 1
            val_str = (resp.response_value or "").strip()

            if item.item_type in ("yes_no", "pass_fail"):
                expected = (item.expected_result or ("yes" if item.item_type == "yes_no" else "pass")).strip().lower()
                actual = val_str.lower()
                if actual == expected:
                    item_passed = True
                    passed_count += 1
                    msg = f"Matched expected '{expected}'"
                else:
                    item_passed = False
                    failed_items.append(f"{item.item_name}: got '{val_str}', expected '{expected}'")
                    msg = f"Failed: got '{val_str}', expected '{expected}'"

            elif item.item_type == "numeric":
                num_val = resp.numeric_value
                if num_val is None:
                    try:
                        num_val = float(val_str)
                    except ValueError:
                        num_val = None
                if num_val is None:
                    item_passed = False
                    failed_items.append(f"{item.item_name}: invalid numeric value '{val_str}'")
                    msg = "Invalid numeric entry"
                else:
                    in_range = True
                    if item.min_value is not None and num_val < item.min_value:
                        in_range = False
                    if item.max_value is not None and num_val > item.max_value:
                        in_range = False
                    if in_range:
                        item_passed = True
                        passed_count += 1
                        msg = f"Value {num_val} {item.unit or ''} within acceptable range"
                    else:
                        item_passed = False
                        range_str = f"[{item.min_value if item.min_value is not None else '-inf'}, {item.max_value if item.max_value is not None else '+inf'}]"
                        out_of_range_items.append(f"{item.item_name}: {num_val} {item.unit or ''} outside {range_str}")
                        failed_items.append(f"{item.item_name}: out of range ({num_val} {item.unit or ''})")
                        msg = f"Out of acceptable range {range_str}"

            elif item.item_type == "dropdown":
                options = [str(o).strip().lower() for o in (item.options_json or [])]
                if options and val_str.lower() not in options:
                    item_passed = False
                    failed_items.append(f"{item.item_name}: invalid option '{val_str}'")
                    msg = "Selection not in configured options"
                elif item.expected_result and val_str.lower() != item.expected_result.strip().lower():
                    item_passed = False
                    failed_items.append(f"{item.item_name}: got '{val_str}', expected '{item.expected_result}'")
                    msg = f"Did not match expected '{item.expected_result}'"
                else:
                    item_passed = True
                    passed_count += 1
                    msg = "Valid selection"

            else:  # text, datetime, notes
                if item.is_required and not val_str:
                    item_passed = False
                    missing_items.append(f"{item.item_name} (empty response)")
                    msg = "Empty required field"
                else:
                    item_passed = True
                    passed_count += 1
                    msg = "Recorded"

            if resp is not None:
                resp.is_passed = item_passed
                resp.validation_message = msg

        items_detail.append(
            {
                "checklist_item_id": item.id,
                "item_name": item.item_name,
                "item_type": item.item_type,
                "is_required": item.is_required,
                "response_value": resp.response_value if resp else None,
                "numeric_value": resp.numeric_value if resp else None,
                "unit": item.unit,
                "is_passed": item_passed,
                "validation_message": msg,
            }
        )

    db.flush()
    score = round((passed_count / len(all_items)) * 100.0, 2) if all_items else None
    return {
        "total_items": len(all_items),
        "required_items": required_count,
        "completed_items": completed_count,
        "passed_items": passed_count,
        "failed_items": failed_items,
        "missing_items": missing_items,
        "out_of_range_items": out_of_range_items,
        "is_complete": len(missing_items) == 0,
        "checklist_score": score,
        "items_detail": items_detail,
    }
