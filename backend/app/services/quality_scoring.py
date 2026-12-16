from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import (
    AIVerificationResult,
    EvidenceFile,
    InspectionStandard,
    IoTReading,
    IoTSensor,
    QualityScore,
    WorkOrder,
    WorkOrderMeasurement,
)
from app.services.checklist_engine import evaluate_checklist_for_work_order


DEFAULT_WEIGHTS = {
    "image_evidence_quality": 20.0,
    "checklist_completion": 20.0,
    "visual_quality_verification": 20.0,
    "measurement_compliance": 15.0,
    "work_instruction_compliance": 10.0,
    "evidence_completeness": 15.0,
}


def calculate_quality_score(db: Session, work_order: WorkOrder) -> QualityScore:
    category = work_order.work_category
    weights = dict(DEFAULT_WEIGHTS)
    if category and category.scoring_weights_json:
        for k, v in category.scoring_weights_json.items():
            if k in weights and v is not None:
                weights[k] = float(v)

    # 1. Checklist evaluation
    chk_eval = evaluate_checklist_for_work_order(db, work_order)

    # 2. Evidence & AI results
    active_files = (
        db.query(EvidenceFile)
        .filter(
            EvidenceFile.work_order_id == work_order.id,
            EvidenceFile.is_archived == False,  # noqa: E712
        )
        .all()
    )
    ai_results = (
        db.query(AIVerificationResult)
        .filter(AIVerificationResult.work_order_id == work_order.id)
        .all()
    )

    # 3. IoT Readings, Standalone Measurements & configured sensors
    iot_readings = (
        db.query(IoTReading)
        .filter(IoTReading.work_order_id == work_order.id)
        .order_by(IoTReading.recorded_at.desc())
        .all()
    )
    required_sensors = (category.required_sensors_json if category else []) or []

    wo_measurements = (
        db.query(WorkOrderMeasurement)
        .filter(WorkOrderMeasurement.work_order_id == work_order.id)
        .order_by(WorkOrderMeasurement.submission_round.desc(), WorkOrderMeasurement.recorded_at.desc())
        .all()
    )
    latest_meas_by_key: dict[str, WorkOrderMeasurement] = {}
    for wm in wo_measurements:
        if wm.measurement_key not in latest_meas_by_key:
            latest_meas_by_key[wm.measurement_key] = wm

    required_measurements = (
        work_order.measurement_requirements_json
        if work_order.measurement_requirements_json is not None
        else (category.required_measurements_json if category else [])
    ) or []

    # 4. Inspection standards & mandatory pass conditions
    standards = (
        db.query(InspectionStandard)
        .filter(
            InspectionStandard.company_id == work_order.company_id,
            InspectionStandard.work_category_id == work_order.work_category_id,
        )
        .all()
    )

    failed_criteria: list[str] = []
    missing_evidence: list[str] = []
    ai_findings: list[str] = []
    measurement_findings: list[str] = []
    mandatory_override = False
    override_reasons: list[str] = []

    # --- Component 1: Image Evidence Quality ---
    image_evidence_score: float | None = None
    if ai_results:
        clarities = [r.clarity_score for r in ai_results if r.evidence_file_id is not None]
        duplicates = [r for r in ai_results if r.is_duplicate]
        if clarities:
            avg_clarity = sum(clarities) / len(clarities)
            dup_penalty = 50.0 if duplicates else 0.0
            image_evidence_score = round(max(0.0, avg_clarity - dup_penalty), 2)
        else:
            image_evidence_score = 0.0

        for r in ai_results:
            if r.is_duplicate:
                failed_criteria.append(f"Duplicate image detected (evidence #{r.evidence_file_id}).")
                mandatory_override = True
                override_reasons.append("Duplicate evidence photo detected")
            for m in (r.missing_evidence_json or []):
                if m not in missing_evidence:
                    missing_evidence.append(m)
            for d in (r.potential_defects_json or []):
                ai_findings.append(d)
            for obs in (r.visual_observations_json or []):
                if len(ai_findings) < 10:
                    ai_findings.append(obs)
    elif active_files:
        image_evidence_score = 70.0  # Uploaded but AI not yet executed

    # --- Component 2: Checklist Score ---
    checklist_score = chk_eval["checklist_score"]
    failed_criteria.extend(chk_eval["failed_items"])
    missing_evidence.extend(chk_eval["missing_items"])

    # --- Component 3: Visual Quality Verification ---
    visual_quality_score: float | None = None
    if ai_results:
        status_scores = {
            "pass": 96.0,
            "needs_review": 74.0,
            "rework_recommended": 45.0,
            "evidence_missing": 35.0,
            "failed_verification": 20.0,
        }
        vals = [status_scores.get(r.verification_status, 65.0) for r in ai_results]
        visual_quality_score = round(sum(vals) / len(vals), 2)

    # --- Component 4: Measurement Compliance (Checklist numeric + IoT sensor readings) ---
    measurement_checks_total = 0
    measurement_checks_passed = 0

    for item in chk_eval["items_detail"]:
        if item["item_type"] == "numeric":
            measurement_checks_total += 1
            if item["is_passed"]:
                measurement_checks_passed += 1
                measurement_findings.append(
                    f"Checklist '{item['item_name']}': {item['numeric_value']} {item['unit'] or ''} (PASS)"
                )
            else:
                measurement_findings.append(
                    f"Checklist '{item['item_name']}': {item['validation_message']} (FAIL)"
                )

    latest_by_sensor: dict[str, IoTReading] = {}
    for rd in iot_readings:
        if rd.sensor_key not in latest_by_sensor:
            latest_by_sensor[rd.sensor_key] = rd

    for s_key, rd in latest_by_sensor.items():
        measurement_checks_total += 1
        sim_tag = " [SIMULATED]" if rd.is_simulated else ""
        if not rd.is_out_of_range:
            measurement_checks_passed += 1
            measurement_findings.append(f"IoT Sensor '{s_key}': {rd.sensor_value} {rd.unit}{sim_tag} (IN RANGE)")
        else:
            msg = f"IoT Sensor '{s_key}': {rd.sensor_value} {rd.unit}{sim_tag} OUT OF RANGE ({rd.alert_message or ''})"
            measurement_findings.append(msg)
            failed_criteria.append(msg)

    for req_s in required_sensors:
        s_key = req_s.get("sensor_key")
        if req_s.get("required", True) and s_key and s_key not in latest_by_sensor:
            missing_evidence.append(f"Missing required IoT reading for sensor '{req_s.get('sensor_name', s_key)}'")

    # Standalone Work Order Measurements validation
    seen_meas_keys: set[str] = set()
    any_meas_out_of_range = False
    for req_m in required_measurements:
        m_key = req_m.get("key") or req_m.get("measurement_key")
        if not m_key:
            continue
        seen_meas_keys.add(m_key)
        wm = latest_meas_by_key.get(m_key)
        m_label = req_m.get("label", m_key)
        m_unit = req_m.get("unit", "")
        if wm is None:
            if req_m.get("required", True):
                missing_evidence.append(f"Missing required measurement '{m_label}' ({m_unit})")
            continue
        measurement_checks_total += 1
        if wm.is_within_range:
            measurement_checks_passed += 1
            measurement_findings.append(f"Measurement '{m_label}': {wm.measured_value} {wm.unit} (IN RANGE)")
        else:
            any_meas_out_of_range = True
            msg = f"Measurement '{m_label}': {wm.measured_value} {wm.unit} OUT OF RANGE [{wm.min_acceptable}, {wm.max_acceptable}]"
            measurement_findings.append(msg)
            failed_criteria.append(msg)

    for m_key, wm in latest_meas_by_key.items():
        if m_key in seen_meas_keys:
            continue
        measurement_checks_total += 1
        if wm.is_within_range:
            measurement_checks_passed += 1
            measurement_findings.append(f"Measurement '{wm.label}': {wm.measured_value} {wm.unit} (IN RANGE)")
        else:
            any_meas_out_of_range = True
            msg = f"Measurement '{wm.label}': {wm.measured_value} {wm.unit} OUT OF RANGE [{wm.min_acceptable}, {wm.max_acceptable}]"
            measurement_findings.append(msg)
            failed_criteria.append(msg)

    measurement_compliance_score: float | None = None
    if measurement_checks_total > 0:
        measurement_compliance_score = round((measurement_checks_passed / measurement_checks_total) * 100.0, 2)

    # --- Component 5: Work Instruction Compliance ---
    has_started = work_order.status not in ("created", "assigned")
    has_evidence_or_checklist = bool(active_files) or chk_eval["completed_items"] > 0 or bool(latest_meas_by_key)
    if has_started and has_evidence_or_checklist:
        instruction_compliance_score = 100.0 if not failed_criteria else 78.0
    elif has_started:
        instruction_compliance_score = 50.0
    else:
        instruction_compliance_score = 0.0

    # --- Component 6: Evidence Completeness ---
    required_photos = (
        work_order.required_evidence_json
        if work_order.required_evidence_json is not None
        else (category.required_photos_json if category else [])
    ) or []

    total_req_items = (
        len([p for p in required_photos if p.get("required", True)])
        + chk_eval["required_items"]
        + len([s for s in required_sensors if s.get("required", True)])
        + len([m for m in required_measurements if m.get("required", True)])
    )
    if total_req_items > 0:
        missing_count = len(missing_evidence)
        satisfied = max(0, total_req_items - missing_count)
        evidence_completeness_score = round((satisfied / total_req_items) * 100.0, 2)
    else:
        evidence_completeness_score = 100.0 if (active_files or chk_eval["completed_items"] > 0 or latest_meas_by_key) else 0.0

    # Check mandatory pass conditions from category & inspection standards
    criteria_cfg = (category.acceptance_criteria_json if category else {}) or {}
    mandatory_conditions: list[str] = list(criteria_cfg.get("mandatory_pass_conditions", []))
    for std in standards:
        mandatory_conditions.extend(std.mandatory_pass_conditions_json or [])

    if criteria_cfg.get("require_all_checklist_pass") and chk_eval["failed_items"]:
        mandatory_override = True
        override_reasons.append("Mandatory pass condition failed: one or more checklist items failed.")
    if criteria_cfg.get("require_iot_in_range") and any(r.is_out_of_range for r in latest_by_sensor.values()):
        mandatory_override = True
        override_reasons.append("Mandatory pass condition failed: IoT sensor reading out of acceptable range.")
    if criteria_cfg.get("require_measurements_in_range") and any_meas_out_of_range:
        mandatory_override = True
        override_reasons.append("Mandatory pass condition failed: technical measurement reading out of range.")
    if criteria_cfg.get("require_zero_missing_evidence") and missing_evidence:
        mandatory_override = True
        override_reasons.append("Mandatory pass condition failed: required evidence is missing.")

    # Compute weighted overall score across available components
    component_map = {
        "image_evidence_quality": image_evidence_score,
        "checklist_completion": checklist_score,
        "visual_quality_verification": visual_quality_score,
        "measurement_compliance": measurement_compliance_score,
        "work_instruction_compliance": instruction_compliance_score,
        "evidence_completeness": evidence_completeness_score,
    }

    active_weight_sum = sum(weights[k] for k, val in component_map.items() if val is not None and weights.get(k, 0) > 0)
    if active_weight_sum <= 0:
        overall_score = None
        status_label = "Insufficient Criteria for Scoring"
        final_reason = "No scored criteria or submitted evidence available to compute a quality score."
    else:
        weighted_sum = sum(
            (component_map[k] or 0.0) * weights[k]
            for k, val in component_map.items()
            if val is not None and weights.get(k, 0) > 0
        )
        overall_score = round(weighted_sum / active_weight_sum, 2)

        min_acceptable = category.min_acceptable_score if category else 75.0
        if criteria_cfg.get("score_tiers"):
            tiers = criteria_cfg["score_tiers"]
        else:
            high_min = max(90.0, min_acceptable)
            tiers = [
                {"min": high_min, "label": "High Quality – Supervisor Approval Required"},
                {"min": min_acceptable, "label": "Good – Review Recommended"},
                {"min": min(50.0, min_acceptable), "label": "Needs Improvement"},
                {"min": 0, "label": "Rework Recommended"},
            ]
        status_label = "Rework Recommended"
        for tier in sorted(tiers, key=lambda t: t["min"], reverse=True):
            if overall_score >= float(tier["min"]):
                status_label = tier["label"]
                break

        if mandatory_override:
            status_label = "Mandatory Criteria Failed – Rework Recommended"
            final_reason = "; ".join(override_reasons)
        elif missing_evidence:
            final_reason = f"Score {overall_score}/100, but {len(missing_evidence)} required evidence item(s) missing."
        elif failed_criteria:
            final_reason = f"Score {overall_score}/100 with {len(failed_criteria)} failed criterion/criteria flagged for supervisor review."
        else:
            final_reason = f"Score {overall_score}/100 meets configured quality threshold ({min_acceptable}). Supervisor final decision required."

    qs = QualityScore(
        work_order_id=work_order.id,
        company_id=work_order.company_id,
        overall_score=overall_score,
        status_label=status_label,
        image_evidence_score=image_evidence_score,
        checklist_score=checklist_score,
        visual_quality_score=visual_quality_score,
        measurement_compliance_score=measurement_compliance_score,
        instruction_compliance_score=instruction_compliance_score,
        evidence_completeness_score=evidence_completeness_score,
        component_scores_json={
            "weights": weights,
            "scores": component_map,
        },
        failed_criteria_json=failed_criteria,
        missing_evidence_json=missing_evidence,
        ai_findings_json=ai_findings,
        measurement_findings_json=measurement_findings,
        mandatory_override_triggered=mandatory_override,
        override_reason="; ".join(override_reasons) if override_reasons else None,
        final_reason=final_reason,
    )
    db.add(qs)
    db.flush()
    return qs
