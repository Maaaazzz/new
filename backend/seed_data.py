"""Optional multi-industry sample seed script for ProofOps AI local evaluation."""
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from app.auth.security import generate_device_token, hash_password, hash_token
from app.config import get_settings
from app.database import SessionLocal, init_db
from app.models.entities import (
    Asset,
    Checklist,
    ChecklistItem,
    ChecklistResponse,
    Company,
    Department,
    EvidenceFile,
    IoTDevice,
    IoTReading,
    IoTSensor,
    ReworkRequest,
    Role,
    SupervisorReview,
    User,
    WorkCategory,
    WorkOrder,
    WorkOrderMeasurement,
)
from app.services.ai_verification import compute_dhash, compute_sha256, verify_work_order_evidence
from app.services.audit_service import log_audit
from app.services.industry_service import ensure_default_industries
from app.services.pdf_report import generate_work_order_pdf_report
from app.services.quality_scoring import calculate_quality_score


def _save_sample_photo(company_id: int, wo_id: int, filename: str, label: str, clean_state: bool) -> tuple[str, int, str, str]:
    settings = get_settings()
    wo_dir = settings.upload_path / f"company_{company_id}" / f"wo_{wo_id}"
    wo_dir.mkdir(parents=True, exist_ok=True)
    path = wo_dir / filename

    rng = np.random.default_rng(wo_id * 100 + (2 if clean_state else 1))
    img = rng.integers(55, 200, size=(360, 520, 3), dtype=np.uint8)
    bg_color = (22, 65, 92) if clean_state else (45, 48, 56)
    cv2.rectangle(img, (25, 25), (495, 335), bg_color, 4)
    cv2.line(img, (25, 180), (495, 180), (13, 148, 136) if clean_state else (40, 80, 180), 3)
    if clean_state:
        cv2.rectangle(img, (180, 210), (340, 305), (22, 163, 74), -1)
        cv2.putText(img, "VERIFIED OK", (195, 265), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    else:
        cv2.circle(img, (260, 255), 42, (38, 38, 220), -1)
        cv2.putText(img, "BEFORE", (215, 263), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
    cv2.putText(img, label[:28], (42, 125), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (255, 255, 255), 2)

    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    raw = buf.tobytes()
    path.write_bytes(raw)
    return str(path), len(raw), compute_sha256(raw), compute_dhash(img)


def _enrich_demo_lifecycle(db, company: Company) -> None:
    if db.query(WorkOrder).filter(WorkOrder.work_order_code == "WO-SEED-002").first():
        return

    depts = {d.name: d for d in db.query(Department).filter(Department.company_id == company.id).all()}
    dept_elec = depts.get("Electrical Engineering")
    dept_it = depts.get("IT & Data Center")
    dept_fac = depts.get("Facility Management")

    users = db.query(User).filter(User.company_id == company.id).all()
    admin = next((u for u in users if u.role and u.role.name == "admin"), users[0])
    sup = next((u for u in users if u.role and u.role.name == "supervisor"), admin)
    tech = next((u for u in users if u.role and u.role.name == "technician"), admin)

    cats = {c.name: c for c in db.query(WorkCategory).filter(WorkCategory.company_id == company.id).all()}
    cat_it = cats.get("Data Center Server Rack & UPS Verification")
    cat_elec = cats.get("Main Switchgear & Panel Inspection")

    cat_plumb = cats.get("High-Pressure Manifold Valve Replacement")
    if not cat_plumb:
        cat_plumb = WorkCategory(
            company_id=company.id,
            department_id=dept_fac.id if dept_fac else None,
            name="High-Pressure Manifold Valve Replacement",
            industry="Plumbing and Installation",
            work_type="Corrective Maintenance",
            description="Isolate pressurized manifold, replace valve, torque flange, and run pressure hold check.",
            default_asset_name="Manifold Valve",
            default_asset_code_prefix="PLM",
            work_instructions="1. Isolate water line.\n2. Capture BEFORE photo.\n3. Replace valve & seal.\n4. Measure line PSI.\n5. Capture AFTER photo.",
            required_photos_json=[
                {"evidence_type": "before", "label": "Valve Before", "min_count": 1, "required": True},
                {"evidence_type": "after", "label": "Valve After", "min_count": 1, "required": True},
            ],
            required_measurements_json=[
                {"key": "hydro_pressure", "label": "Hydrostatic Line Pressure", "unit": "PSI", "min_value": 45.0, "max_value": 75.0, "required": True}
            ],
            applicable_standards_json=["ASME B31.3", "ISO 9001"],
            expected_results="Zero weeping leaks, pressure stable between 45-75 PSI.",
            required_sensors_json=[
                {"sensor_key": "pressure", "sensor_name": "Line Pressure", "sensor_type": "pressure", "unit": "PSI", "min_acceptable": 45.0, "max_acceptable": 75.0, "required": True}
            ],
            min_acceptable_score=80.0,
            created_by=admin.id,
        )
        db.add(cat_plumb)
        db.flush()

    if cat_it and not db.query(Checklist).filter(Checklist.work_category_id == cat_it.id).first():
        chk_it = Checklist(
            company_id=company.id,
            work_category_id=cat_it.id,
            title="Server Rack & Cooling Verification Checklist",
            created_by=admin.id,
            items=[
                ChecklistItem(item_order=1, item_name="Redundant PSU LEDs green", item_type="yes_no", is_required=True, expected_result="yes"),
                ChecklistItem(item_order=2, item_name="Intake filter airflow clearance check", item_type="pass_fail", is_required=True, expected_result="pass"),
                ChecklistItem(item_order=3, item_name="Rack Intake Temperature", item_type="numeric", is_required=True, min_value=18.0, max_value=27.0, unit="C"),
            ],
        )
        db.add(chk_it)
        db.flush()
    else:
        chk_it = db.query(Checklist).filter(Checklist.work_category_id == cat_it.id).first() if cat_it else None

    asset_it = Asset(
        company_id=company.id,
        department_id=dept_it.id if dept_it else None,
        work_category_id=cat_it.id if cat_it else None,
        asset_code="SRK-DC1-14",
        name="Core Rack 14 & UPS-A",
        manufacturer="APC",
        model_number="NetShelter-SX",
        location="Data Center Hall 1 - Row C",
    )
    asset_plumb = Asset(
        company_id=company.id,
        department_id=dept_fac.id if dept_fac else None,
        work_category_id=cat_plumb.id,
        asset_code="PLM-CW-08",
        name="Chilled Water Manifold #08",
        manufacturer="Victaulic",
        model_number="Series-700",
        location="Mechanical Plant Room 2",
    )
    db.add_all([asset_it, asset_plumb])
    db.flush()

    # WO-SEED-002: Completed IT Rack Verification with Photos, Checklist, Simulated IoT, Quality Score & PDF Report
    if cat_it:
        wo2 = WorkOrder(
            work_order_code="WO-SEED-002",
            company_id=company.id,
            department_id=dept_it.id if dept_it else None,
            work_category_id=cat_it.id,
            asset_id=asset_it.id,
            title="Monthly Cooling & UPS Audit - Core Rack 14",
            description="Clean intake filters, verify UPS redundancy, and log environmental sensors.",
            priority="medium",
            status="completed",
            work_instructions=cat_it.work_instructions,
            required_evidence_json=cat_it.required_photos_json,
            assigned_technician_id=tech.id,
            assigned_supervisor_id=sup.id,
            created_by=admin.id,
            completed_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        db.add(wo2)
        db.flush()

        p_b, sz_b, sha_b, dh_b = _save_sample_photo(company.id, wo2.id, "rack14_before.jpg", "RACK 14 BEFORE", False)
        p_a, sz_a, sha_a, dh_a = _save_sample_photo(company.id, wo2.id, "rack14_after.jpg", "RACK 14 CLEANED", True)
        ef_b = EvidenceFile(
            work_order_id=wo2.id, company_id=company.id, uploaded_by=tech.id, evidence_type="before",
            file_name="rack14_before.jpg", file_path=p_b, mime_type="image/jpeg", file_size_bytes=sz_b,
            sha256_hash=sha_b, perceptual_hash=dh_b, caption="Dust buildup on intake mesh", submission_round=1,
        )
        ef_a = EvidenceFile(
            work_order_id=wo2.id, company_id=company.id, uploaded_by=tech.id, evidence_type="after",
            file_name="rack14_after.jpg", file_path=p_a, mime_type="image/jpeg", file_size_bytes=sz_a,
            sha256_hash=sha_a, perceptual_hash=dh_a, caption="Filter cleaned & cabling dressed", submission_round=1,
        )
        db.add_all([ef_b, ef_a])
        db.flush()

        if chk_it:
            for item in chk_it.items:
                val = "yes" if item.item_type == "yes_no" else ("pass" if item.item_type == "pass_fail" else "22.4")
                db.add(ChecklistResponse(
                    work_order_id=wo2.id, checklist_item_id=item.id, submitted_by=tech.id,
                    response_value=val, numeric_value=22.4 if item.item_type == "numeric" else None, submission_round=1,
                ))

        iot_it_tok = generate_device_token()
        dev_it = IoTDevice(
            company_id=company.id, work_category_id=cat_it.id, asset_id=asset_it.id, assigned_work_order_id=wo2.id,
            device_uid="ESP32-DC1-R14", device_name="Rack 14 Env Monitor", device_type="esp32",
            device_token_hash=hash_token(iot_it_tok), connection_status="online",
            last_seen_at=datetime.now(timezone.utc).replace(tzinfo=None),
            sensors=[
                IoTSensor(company_id=company.id, work_category_id=cat_it.id, sensor_key="temperature", sensor_name="Rack Intake Temp", sensor_type="temperature", unit="C", min_acceptable=18.0, max_acceptable=27.0),
                IoTSensor(company_id=company.id, work_category_id=cat_it.id, sensor_key="humidity", sensor_name="Rack Humidity", sensor_type="humidity", unit="%", min_acceptable=35.0, max_acceptable=60.0),
            ],
        )
        db.add(dev_it)
        db.flush()
        db.add_all([
            IoTReading(device_id=dev_it.id, work_order_id=wo2.id, company_id=company.id, sensor_key="temperature", sensor_value=22.4, unit="C", is_out_of_range=False, is_simulated=True),
            IoTReading(device_id=dev_it.id, work_order_id=wo2.id, company_id=company.id, sensor_key="humidity", sensor_value=46.0, unit="%", is_out_of_range=False, is_simulated=True),
        ])
        db.flush()

        verify_work_order_evidence(db, wo2, [ef_b, ef_a])
        qs2 = calculate_quality_score(db, wo2)
        db.add(SupervisorReview(
            work_order_id=wo2.id, company_id=company.id, supervisor_id=sup.id, decision="approved",
            comments="Clean airflow & environmental telemetry verified.", quality_score_snapshot=qs2.overall_score,
        ))
        log_audit(db, company_id=company.id, user_id=sup.id, work_order_id=wo2.id, action="supervisor_review_approved", entity_type="work_order", entity_id=wo2.id, details={"score": qs2.overall_score})
        generate_work_order_pdf_report(db, wo2, sup)

    # WO-SEED-003: Plumbing Valve Replacement in Rework Required state
    wo3 = WorkOrder(
        work_order_code="WO-SEED-003",
        company_id=company.id,
        department_id=dept_fac.id if dept_fac else None,
        work_category_id=cat_plumb.id,
        asset_id=asset_plumb.id,
        title="Replace Chilled Water Manifold Valve #08",
        description="Replace corroded isolation valve and run 15-min hydrostatic hold test.",
        priority="critical",
        status="rework_required",
        work_instructions=cat_plumb.work_instructions,
        required_evidence_json=cat_plumb.required_photos_json,
        measurement_requirements_json=cat_plumb.required_measurements_json,
        assigned_technician_id=tech.id,
        assigned_supervisor_id=sup.id,
        current_round=2,
        created_by=admin.id,
    )
    db.add(wo3)
    db.flush()
    p3_b, sz3_b, sha3_b, dh3_b = _save_sample_photo(company.id, wo3.id, "valve_before.jpg", "MANIFOLD VALVE BEFORE", False)
    ef3 = EvidenceFile(
        work_order_id=wo3.id, company_id=company.id, uploaded_by=tech.id, evidence_type="before",
        file_name="valve_before.jpg", file_path=p3_b, mime_type="image/jpeg", file_size_bytes=sz3_b,
        sha256_hash=sha3_b, perceptual_hash=dh3_b, caption="Corroded flange pre-replacement", submission_round=1,
    )
    db.add(ef3)
    db.add(WorkOrderMeasurement(
        work_order_id=wo3.id, company_id=company.id, submitted_by=tech.id, measurement_key="hydro_pressure",
        label="Hydrostatic Line Pressure", measured_value=84.5, unit="PSI", min_acceptable=45.0, max_acceptable=75.0,
        is_within_range=False, notes="Initial over-pressure reading prior to relief adjustment", submission_round=1,
    ))
    db.flush()
    verify_work_order_evidence(db, wo3, [ef3])
    qs3 = calculate_quality_score(db, wo3)
    rev3 = SupervisorReview(
        work_order_id=wo3.id, company_id=company.id, supervisor_id=sup.id, decision="rework_required",
        rework_instructions="Pressure exceeded 75 PSI and AFTER photo is missing. Calibrate relief valve and upload AFTER photo.",
        quality_score_snapshot=qs3.overall_score,
    )
    db.add(rev3)
    db.flush()
    db.add(ReworkRequest(
        work_order_id=wo3.id, company_id=company.id, requested_by=sup.id, assigned_to=tech.id,
        review_id=rev3.id, round_number=2, status="open",
        required_corrections="Pressure exceeded 75 PSI and AFTER photo is missing. Calibrate relief valve and upload AFTER photo.",
    ))

    # WO-SEED-004: Electrical Panel Inspection awaiting Supervisor Review
    if cat_elec:
        wo4 = WorkOrder(
            work_order_code="WO-SEED-004",
            company_id=company.id,
            department_id=dept_elec.id if dept_elec else None,
            work_category_id=cat_elec.id,
            title="Substation Busbar Torque & Thermal Check",
            description="Inspect primary feeder busbars and record phase-to-neutral line voltage.",
            priority="high",
            status="quality_review_required",
            work_instructions=cat_elec.work_instructions,
            required_evidence_json=cat_elec.required_photos_json,
            measurement_requirements_json=cat_elec.required_measurements_json,
            assigned_technician_id=tech.id,
            assigned_supervisor_id=sup.id,
            created_by=admin.id,
        )
        db.add(wo4)
        db.flush()
        p4_b, sz4_b, sha4_b, dh4_b = _save_sample_photo(company.id, wo4.id, "busbar_before.jpg", "BUSBAR BEFORE", False)
        p4_a, sz4_a, sha4_a, dh4_a = _save_sample_photo(company.id, wo4.id, "busbar_after.jpg", "BUSBAR VERIFIED", True)
        ef4_b = EvidenceFile(
            work_order_id=wo4.id, company_id=company.id, uploaded_by=tech.id, evidence_type="before",
            file_name="busbar_before.jpg", file_path=p4_b, mime_type="image/jpeg", file_size_bytes=sz4_b,
            sha256_hash=sha4_b, perceptual_hash=dh4_b, caption="Pre-cleaning feeder lugs", submission_round=1,
        )
        ef4_a = EvidenceFile(
            work_order_id=wo4.id, company_id=company.id, uploaded_by=tech.id, evidence_type="after",
            file_name="busbar_after.jpg", file_path=p4_a, mime_type="image/jpeg", file_size_bytes=sz4_a,
            sha256_hash=sha4_a, perceptual_hash=dh4_a, caption="Cleaned & torqued feeder lugs", submission_round=1,
        )
        db.add_all([ef4_b, ef4_a])
        db.add(WorkOrderMeasurement(
            work_order_id=wo4.id, company_id=company.id, submitted_by=tech.id, measurement_key="voltage",
            label="Line Voltage", measured_value=231.5, unit="V", min_acceptable=215.0, max_acceptable=245.0,
            is_within_range=True, submission_round=1,
        ))
        chk_elec = db.query(Checklist).filter(Checklist.work_category_id == cat_elec.id).first()
        if chk_elec:
            for it in chk_elec.items:
                val = "yes" if it.item_type == "yes_no" else ("pass" if it.item_type == "pass_fail" else ("231.5" if it.item_type == "numeric" else "Clean"))
                db.add(ChecklistResponse(
                    work_order_id=wo4.id, checklist_item_id=it.id, submitted_by=tech.id,
                    response_value=val, numeric_value=231.5 if it.item_type == "numeric" else None, submission_round=1,
                ))
        db.flush()
        verify_work_order_evidence(db, wo4, [ef4_b, ef4_a])
        calculate_quality_score(db, wo4)


def seed() -> None:
    init_db()
    with SessionLocal() as db:
        existing_company = db.query(Company).filter(Company.name == "Apex Multi-Industry Services").first()
        if existing_company:
            ensure_default_industries(db, existing_company.id)
            _enrich_demo_lifecycle(db, existing_company)
            db.commit()
            print("Sample multi-industry data is up to date.")
            return

        company = Company(
            name="Apex Multi-Industry Services",
            industry_focus="Industrial, Electrical, Facility & IT Infrastructure",
            address="100 Enterprise Way, Suite 400",
            contact_email="ops@apexservices.example",
            contact_phone="+1-555-0190",
        )
        db.add(company)
        db.flush()
        ensure_default_industries(db, company.id)

        dept_elec = Department(company_id=company.id, name="Electrical Engineering", description="High/low voltage & switchgear")
        dept_it = Department(company_id=company.id, name="IT & Data Center", description="Server racks, UPS & cooling")
        dept_fac = Department(company_id=company.id, name="Facility Management", description="HVAC, plumbing & sanitation")
        db.add_all([dept_elec, dept_it, dept_fac])
        db.flush()

        roles = {r.name: r.id for r in db.query(Role).all()}
        admin = User(
            company_id=company.id,
            department_id=dept_fac.id,
            role_id=roles["admin"],
            full_name="Elena Vance",
            email="admin@apex.example",
            password_hash=hash_password("Admin@123"),
        )
        sup = User(
            company_id=company.id,
            department_id=dept_elec.id,
            role_id=roles["supervisor"],
            full_name="Marcus Chen",
            email="supervisor@apex.example",
            password_hash=hash_password("Super@123"),
        )
        tech = User(
            company_id=company.id,
            department_id=dept_elec.id,
            role_id=roles["technician"],
            full_name="Jordan Patel",
            email="tech@apex.example",
            password_hash=hash_password("Tech@123"),
        )
        db.add_all([admin, sup, tech])
        db.flush()

        # Category 1: Electrical Panel Maintenance
        cat_elec = WorkCategory(
            company_id=company.id,
            department_id=dept_elec.id,
            name="Main Switchgear & Panel Inspection",
            industry="Electrical Maintenance",
            work_type="Preventive Inspection",
            description="Thermal, torque, insulation & cleanliness inspection for 480V distribution panels.",
            default_asset_name="480V Distribution Panel",
            default_asset_code_prefix="ELP",
            work_instructions="1. Lockout/Tagout panel.\n2. Capture BEFORE photo.\n3. Inspect busbars & tighten lugs.\n4. Measure line voltage & cabinet temperature.\n5. Capture AFTER photo.",
            required_photos_json=[
                {"evidence_type": "before", "label": "Panel Before Work", "min_count": 1, "required": True},
                {"evidence_type": "after", "label": "Panel After Work", "min_count": 1, "required": True},
            ],
            required_measurements_json=[
                {"key": "voltage", "label": "Line Voltage", "unit": "V", "min_value": 215.0, "max_value": 245.0, "required": True}
            ],
            applicable_standards_json=["NFPA 70B", "OSHA 1910.303"],
            expected_results="Clean contacts, zero scorch marks, voltage within 215-245V.",
            required_sensors_json=[
                {"sensor_key": "temperature", "sensor_name": "Panel Temp", "sensor_type": "thermal", "unit": "C", "min_acceptable": 15.0, "max_acceptable": 55.0, "required": True},
                {"sensor_key": "voltage", "sensor_name": "Bus Voltage", "sensor_type": "voltage", "unit": "V", "min_acceptable": 215.0, "max_acceptable": 245.0, "required": True},
            ],
            scoring_weights_json={
                "image_evidence_quality": 20.0,
                "checklist_completion": 25.0,
                "visual_quality_verification": 20.0,
                "measurement_compliance": 15.0,
                "work_instruction_compliance": 10.0,
                "evidence_completeness": 10.0,
            },
            acceptance_criteria_json={"require_all_checklist_pass": True, "require_iot_in_range": True},
            min_acceptable_score=80.0,
            created_by=admin.id,
        )

        # Category 2: IT Data Center Server Rack Cooling & UPS Check
        cat_it = WorkCategory(
            company_id=company.id,
            department_id=dept_it.id,
            name="Data Center Server Rack & UPS Verification",
            industry="IT Infrastructure and Hardware Maintenance",
            work_type="Hardware & Environmental Check",
            description="Cable dressing, airflow clearance, humidity & UPS load check.",
            default_asset_name="Server Rack",
            default_asset_code_prefix="SRK",
            work_instructions="1. Photograph rack cabling BEFORE.\n2. Verify redundant PSU LEDs & clean intake filters.\n3. Record rack temp & humidity.\n4. Photograph AFTER.",
            required_photos_json=[
                {"evidence_type": "before", "label": "Rack Before", "min_count": 1, "required": True},
                {"evidence_type": "after", "label": "Rack After", "min_count": 1, "required": True},
            ],
            required_sensors_json=[
                {"sensor_key": "temperature", "sensor_name": "Rack Intake Temp", "sensor_type": "temperature", "unit": "C", "min_acceptable": 18.0, "max_acceptable": 27.0, "required": True},
                {"sensor_key": "humidity", "sensor_name": "Rack Humidity", "sensor_type": "humidity", "unit": "%", "min_acceptable": 35.0, "max_acceptable": 60.0, "required": True},
            ],
            min_acceptable_score=85.0,
            created_by=admin.id,
        )
        db.add_all([cat_elec, cat_it])
        db.flush()

        chk_elec = Checklist(
            company_id=company.id,
            work_category_id=cat_elec.id,
            title="Switchgear Safety & Quality Checklist",
            created_by=admin.id,
            items=[
                ChecklistItem(item_order=1, item_name="LOTO safety procedure verified", item_type="yes_no", is_required=True, expected_result="yes"),
                ChecklistItem(item_order=2, item_name="No visible arc/scorch damage", item_type="pass_fail", is_required=True, expected_result="pass"),
                ChecklistItem(item_order=3, item_name="Measured Phase-to-Neutral Voltage", item_type="numeric", is_required=True, min_value=215.0, max_value=245.0, unit="V"),
                ChecklistItem(item_order=4, item_name="Terminal condition rating", item_type="dropdown", is_required=True, options_json=["Clean", "Minor Dust", "Corroded"], expected_result="Clean"),
            ],
        )
        db.add(chk_elec)

        asset_elec = Asset(
            company_id=company.id,
            department_id=dept_elec.id,
            work_category_id=cat_elec.id,
            asset_code="ELP-B2-04",
            name="Main Switchgear Panel B2",
            manufacturer="Schneider Electric",
            model_number="PrismaSeT-480",
            location="Building B - Basement Electrical Room",
        )
        db.add(asset_elec)
        db.flush()

        wo = WorkOrder(
            work_order_code="WO-SEED-001",
            company_id=company.id,
            department_id=dept_elec.id,
            work_category_id=cat_elec.id,
            asset_id=asset_elec.id,
            title="Quarterly Inspection - Main Switchgear Panel B2",
            description="Perform preventive electrical inspection and verify voltage/thermal compliance.",
            priority="high",
            status="assigned",
            work_instructions=cat_elec.work_instructions,
            required_evidence_json=cat_elec.required_photos_json,
            assigned_technician_id=tech.id,
            assigned_supervisor_id=sup.id,
            created_by=admin.id,
        )
        db.add(wo)
        db.flush()

        dev_token = generate_device_token()
        iot_dev = IoTDevice(
            company_id=company.id,
            work_category_id=cat_elec.id,
            asset_id=asset_elec.id,
            assigned_work_order_id=wo.id,
            device_uid="ESP32-ELP-B2-01",
            device_name="Switchgear B2 Telemetry Node",
            device_type="esp32",
            device_token_hash=hash_token(dev_token),
            firmware_version="1.0.0",
            connection_status="offline",
            sensors=[
                IoTSensor(company_id=company.id, work_category_id=cat_elec.id, sensor_key="temperature", sensor_name="Panel Temp", sensor_type="thermal", unit="C", min_acceptable=15.0, max_acceptable=55.0),
                IoTSensor(company_id=company.id, work_category_id=cat_elec.id, sensor_key="voltage", sensor_name="Line Voltage", sensor_type="voltage", unit="V", min_acceptable=215.0, max_acceptable=245.0),
            ],
        )
        db.add(iot_dev)
        db.flush()
        _enrich_demo_lifecycle(db, company)
        db.commit()
        print("Seeded multi-industry sample data successfully!")
        print("Admin: admin@apex.example / Admin@123")
        print("Supervisor: supervisor@apex.example / Super@123")
        print("Technician: tech@apex.example / Tech@123")
        print(f"Sample ESP32 Device UID: ESP32-ELP-B2-01 | Token: {dev_token}")


if __name__ == "__main__":
    seed()
