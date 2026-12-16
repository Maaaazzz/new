import os
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

# Configure isolated test DB and storage before importing app
TEST_TMP = Path(tempfile.mkdtemp(prefix="proofops_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_TMP / 'test.db'}"
os.environ["UPLOAD_DIR"] = str(TEST_TMP / "uploads")
os.environ["REPORT_DIR"] = str(TEST_TMP / "reports")
os.environ["AI_VISION_PROVIDER"] = "none"
os.environ["MQTT_ENABLED"] = "false"

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.database import engine, init_db  # noqa: E402
from app.main import app  # noqa: E402


def _make_sharp_image(seed_val: int, add_box: bool = False) -> bytes:
    rng = np.random.default_rng(seed_val)
    img = rng.integers(40, 210, size=(360, 480, 3), dtype=np.uint8)
    # Draw crisp geometric shapes for high Laplacian variance
    cv2.rectangle(img, (40, 40), (440, 320), (15, 39, 68), 3)
    cv2.line(img, (40, 180), (440, 180), (13, 148, 136), 4)
    cv2.putText(img, f"PROOFOPS-{seed_val}", (70, 140), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 3)
    if add_box:
        cv2.rectangle(img, (150, 200), (350, 300), (0, 220, 120), -1)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


def _make_blurry_image() -> bytes:
    img = np.full((360, 480, 3), 120, dtype=np.uint8)
    cv2.circle(img, (240, 180), 60, (128, 128, 128), -1)
    img = cv2.GaussianBlur(img, (51, 51), 20)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


@pytest.fixture(scope="module")
def client():
    init_db(engine)
    with TestClient(app) as c:
        yield c


def test_full_universal_proofops_workflow(client: TestClient):
    # 1. Register Company A & Admin
    reg_a = client.post(
        "/api/v1/auth/register-company",
        json={
            "company_name": "Universal Field Corp",
            "industry_focus": "Multi-Industry Operations",
            "contact_email": "info@universalfield.example",
            "admin_full_name": "Alice Admin",
            "admin_email": "alice@universalfield.example",
            "admin_password": "Password123!",
        },
    )
    assert reg_a.status_code == 201, reg_a.text
    admin_token = reg_a.json()["access_token"]
    refresh_tok = reg_a.json()["refresh_token"]
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}

    # Refresh token rotation works
    ref_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
    assert ref_resp.status_code == 200
    admin_hdr = {"Authorization": f"Bearer {ref_resp.json()['access_token']}"}

    # Register Company B to test tenant isolation
    reg_b = client.post(
        "/api/v1/auth/register-company",
        json={
            "company_name": "Rival Org",
            "contact_email": "ops@rival.example",
            "admin_full_name": "Bob Rival",
            "admin_email": "bob@rival.example",
            "admin_password": "Password123!",
        },
    )
    assert reg_b.status_code == 201
    rival_hdr = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # 2. Admin creates Department, Technician, and Supervisor
    dept_resp = client.post(
        "/api/v1/admin/departments",
        headers=admin_hdr,
        json={"name": "Plumbing & Piping", "description": "Industrial water lines"},
    )
    assert dept_resp.status_code == 201
    dept_id = dept_resp.json()["id"]

    tech_resp = client.post(
        "/api/v1/admin/users",
        headers=admin_hdr,
        json={
            "full_name": "Tom Tech",
            "email": "tom@universalfield.example",
            "password": "TechPass123!",
            "role": "technician",
            "department_id": dept_id,
        },
    )
    assert tech_resp.status_code == 201
    tech_id = tech_resp.json()["id"]

    sup_resp = client.post(
        "/api/v1/admin/users",
        headers=admin_hdr,
        json={
            "full_name": "Sue Supervisor",
            "email": "sue@universalfield.example",
            "password": "SuperPass123!",
            "role": "supervisor",
            "department_id": dept_id,
        },
    )
    assert sup_resp.status_code == 201
    sup_id = sup_resp.json()["id"]

    # Login as Technician and Supervisor
    tech_login = client.post(
        "/api/v1/auth/login",
        json={"email": "tom@universalfield.example", "password": "TechPass123!"},
    )
    assert tech_login.status_code == 200
    tech_hdr = {"Authorization": f"Bearer {tech_login.json()['access_token']}"}

    sup_login = client.post(
        "/api/v1/auth/login",
        json={"email": "sue@universalfield.example", "password": "SuperPass123!"},
    )
    assert sup_login.status_code == 200
    sup_hdr = {"Authorization": f"Bearer {sup_login.json()['access_token']}"}

    # 3. Create Universal Work Category (Plumbing Valve Replacement - NOT AC!)
    cat_resp = client.post(
        "/api/v1/categories",
        headers=admin_hdr,
        json={
            "department_id": dept_id,
            "name": "High-Pressure Valve Replacement",
            "industry": "Plumbing and Installation",
            "work_type": "Corrective Replacement",
            "description": "Replace corroded manifold pressure valve and verify seal.",
            "default_asset_name": "Manifold Valve",
            "work_instructions": "1. Isolate main line.\n2. Capture before photo.\n3. Install valve.\n4. Pressure test.\n5. Capture after photo.",
            "required_photos": [
                {"evidence_type": "before", "label": "Old Valve Before", "min_count": 1, "required": True},
                {"evidence_type": "after", "label": "New Valve After", "min_count": 1, "required": True},
            ],
            "required_sensors": [
                {"sensor_key": "pressure", "sensor_name": "Line Pressure", "sensor_type": "pressure", "unit": "PSI", "min_acceptable": 40.0, "max_acceptable": 80.0, "required": True}
            ],
            "scoring_weights": {
                "image_evidence_quality": 20,
                "checklist_completion": 20,
                "visual_quality_verification": 20,
                "measurement_compliance": 15,
                "work_instruction_compliance": 10,
                "evidence_completeness": 15,
            },
            "acceptance_criteria": {"require_all_checklist_pass": True, "require_iot_in_range": True},
            "min_acceptable_score": 75.0,
        },
    )
    assert cat_resp.status_code == 201, cat_resp.text
    cat_id = cat_resp.json()["id"]

    # RBAC check: Technician cannot create category
    rbac_cat = client.post(
        "/api/v1/categories",
        headers=tech_hdr,
        json={"name": "Unauthorized", "industry": "IT", "work_type": "Repair"},
    )
    assert rbac_cat.status_code == 403

    # 4. Create Checklist for Category
    chk_resp = client.post(
        "/api/v1/checklists",
        headers=admin_hdr,
        json={
            "work_category_id": cat_id,
            "title": "Valve Replacement Quality Checklist",
            "items": [
                {"item_order": 1, "item_name": "Main line isolated before work", "item_type": "yes_no", "is_required": True, "expected_result": "yes"},
                {"item_order": 2, "item_name": "Leak test result", "item_type": "pass_fail", "is_required": True, "expected_result": "pass"},
                {"item_order": 3, "item_name": "Static Hydrostatic Pressure", "item_type": "numeric", "is_required": True, "min_value": 40.0, "max_value": 80.0, "unit": "PSI"},
                {"item_order": 4, "item_name": "Sealant grade", "item_type": "dropdown", "is_required": True, "options": ["PTFE-Industrial", "Standard"], "expected_result": "PTFE-Industrial"},
            ],
        },
    )
    assert chk_resp.status_code == 201, chk_resp.text
    chk_items = chk_resp.json()["items"]

    # 5. Create Asset & Work Order
    asset_resp = client.post(
        "/api/v1/assets",
        headers=admin_hdr,
        json={"department_id": dept_id, "work_category_id": cat_id, "asset_code": "PLM-V-109", "name": "Main Manifold Valve #109", "location": "Plant 2 - Bay A"},
    )
    assert asset_resp.status_code == 201
    asset_id = asset_resp.json()["id"]

    wo_resp = client.post(
        "/api/v1/work-orders",
        headers=admin_hdr,
        json={
            "department_id": dept_id,
            "work_category_id": cat_id,
            "asset_id": asset_id,
            "title": "Replace Manifold Valve #109",
            "priority": "high",
            "assigned_technician_id": tech_id,
            "assigned_supervisor_id": sup_id,
        },
    )
    assert wo_resp.status_code == 201
    wo_id = wo_resp.json()["id"]
    assert wo_resp.json()["status"] == "assigned"

    # Company isolation check: Rival Org cannot access this work order
    rival_wo = client.get(f"/api/v1/work-orders/{wo_id}", headers=rival_hdr)
    assert rival_wo.status_code == 403

    # 6. Technician starts work, uploads BEFORE & AFTER sharp images
    start_resp = client.post(f"/api/v1/work-orders/{wo_id}/status", headers=tech_hdr, json={"status": "in_progress"})
    assert start_resp.status_code == 200
    assert start_resp.json()["status"] == "in_progress"

    before_bytes = _make_sharp_image(101, add_box=False)
    after_bytes = _make_sharp_image(102, add_box=True)

    up_before = client.post(
        f"/api/v1/evidence/work-orders/{wo_id}/upload",
        headers=tech_hdr,
        data={"evidence_type": "before", "caption": "Corroded valve prior to replacement"},
        files={"file": ("before.jpg", before_bytes, "image/jpeg")},
    )
    assert up_before.status_code == 201

    up_after = client.post(
        f"/api/v1/evidence/work-orders/{wo_id}/upload",
        headers=tech_hdr,
        data={"evidence_type": "after", "caption": "New manifold valve installed"},
        files={"file": ("after.jpg", after_bytes, "image/jpeg")},
    )
    assert up_after.status_code == 201

    # 7. Technician submits checklist responses
    sub_chk = client.post(
        f"/api/v1/checklists/work-orders/{wo_id}/submit",
        headers=tech_hdr,
        json={
            "responses": [
                {"checklist_item_id": chk_items[0]["id"], "response_value": "yes"},
                {"checklist_item_id": chk_items[1]["id"], "response_value": "pass"},
                {"checklist_item_id": chk_items[2]["id"], "numeric_value": 62.5},
                {"checklist_item_id": chk_items[3]["id"], "response_value": "PTFE-Industrial"},
            ]
        },
    )
    assert sub_chk.status_code == 200
    assert sub_chk.json()["checklist_score"] == 100.0
    assert sub_chk.json()["is_complete"] is True

    # 8. Register ESP32 IoT device & ingest sensor reading (first out-of-range, then in-range)
    dev_reg = client.post(
        "/api/v1/iot/devices/register",
        headers=admin_hdr,
        json={
            "device_uid": "ESP32-PLM-109",
            "device_name": "Manifold Pressure Node",
            "device_type": "esp32",
            "work_category_id": cat_id,
            "asset_id": asset_id,
            "assigned_work_order_id": wo_id,
            "sensors": [
                {"sensor_key": "pressure", "sensor_name": "Line Pressure", "sensor_type": "pressure", "unit": "PSI", "min_acceptable": 40.0, "max_acceptable": 80.0}
            ],
        },
    )
    assert dev_reg.status_code == 201
    dev_token = dev_reg.json()["device_token"]

    # Out-of-range reading triggers alert
    bad_ingest = client.post(
        "/api/v1/iot/readings/ingest",
        headers={"X-Device-Token": dev_token},
        json={"device_uid": "ESP32-PLM-109", "work_order_id": wo_id, "readings": [{"sensor_key": "pressure", "sensor_value": 105.0, "unit": "PSI"}]},
    )
    assert bad_ingest.status_code == 201
    assert bad_ingest.json()["out_of_range_count"] == 1

    # Valid in-range reading after calibration
    good_ingest = client.post(
        "/api/v1/iot/readings/ingest",
        headers={"X-Device-Token": dev_token},
        json={"device_uid": "ESP32-PLM-109", "work_order_id": wo_id, "readings": [{"sensor_key": "pressure", "sensor_value": 64.0, "unit": "PSI"}]},
    )
    assert good_ingest.status_code == 201
    assert good_ingest.json()["out_of_range_count"] == 0

    # 9. Technician submits for AI Verification & Quality Scoring
    submit_wo = client.post(f"/api/v1/work-orders/{wo_id}/submit-for-verification", headers=tech_hdr)
    assert submit_wo.status_code == 200
    assert submit_wo.json()["status"] == "quality_review_required"
    assert submit_wo.json()["quality_score"] >= 80.0

    # Check AI results explicitly mark local simulation mode when external API key isn't set
    ai_res = client.get(f"/api/v1/evidence/work-orders/{wo_id}/ai-results", headers=sup_hdr)
    assert ai_res.status_code == 200
    assert len(ai_res.json()) == 2
    assert all(r["is_simulated_vision"] is True for r in ai_res.json())

    # 10. Supervisor requests rework -> Technician resubmits -> Supervisor approves!
    rw_resp = client.post(
        f"/api/v1/quality/work-orders/{wo_id}/review",
        headers=sup_hdr,
        json={"decision": "rework_required", "rework_instructions": "Please tighten flange bolt #3 and attach a final close-up."},
    )
    assert rw_resp.status_code == 200
    assert rw_resp.json()["work_order_status"] == "rework_required"
    assert rw_resp.json()["current_round"] == 2

    # Technician uploads round-2 photo and resubmits
    round2_bytes = _make_sharp_image(203, add_box=True)
    up_r2 = client.post(
        f"/api/v1/evidence/work-orders/{wo_id}/upload",
        headers=tech_hdr,
        data={"evidence_type": "after", "caption": "Flange bolt #3 torqued and verified"},
        files={"file": ("after_r2.jpg", round2_bytes, "image/jpeg")},
    )
    assert up_r2.status_code == 201

    # Also submit checklist in round 2
    sub_chk_r2 = client.post(
        f"/api/v1/checklists/work-orders/{wo_id}/submit",
        headers=tech_hdr,
        json={
            "responses": [
                {"checklist_item_id": chk_items[0]["id"], "response_value": "yes"},
                {"checklist_item_id": chk_items[1]["id"], "response_value": "pass"},
                {"checklist_item_id": chk_items[2]["id"], "numeric_value": 63.0},
                {"checklist_item_id": chk_items[3]["id"], "response_value": "PTFE-Industrial"},
            ]
        },
    )
    assert sub_chk_r2.status_code == 200

    resub = client.post(f"/api/v1/work-orders/{wo_id}/submit-for-verification", headers=tech_hdr)
    assert resub.status_code == 200

    # Reject without reason must fail validation
    bad_rej = client.post(
        f"/api/v1/quality/work-orders/{wo_id}/review",
        headers=sup_hdr,
        json={"decision": "rejected"},
    )
    assert bad_rej.status_code == 400

    # Approve work
    app_resp = client.post(
        f"/api/v1/quality/work-orders/{wo_id}/review",
        headers=sup_hdr,
        json={"decision": "approved", "comments": "All pressure readings, photos, and checklist criteria verified.", "mark_completed": True},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["work_order_status"] == "completed"

    # 11. Generate & Download PDF Report
    pdf_gen = client.post(f"/api/v1/reports/work-orders/{wo_id}/generate", headers=sup_hdr)
    assert pdf_gen.status_code == 201
    dl_url = pdf_gen.json()["download_url"]
    pdf_dl = client.get(dl_url, headers=sup_hdr)
    assert pdf_dl.status_code == 200
    assert pdf_dl.headers["content-type"] == "application/pdf"
    assert pdf_dl.content[:4] == b"%PDF"
    assert len(pdf_dl.content) > 2000

    # 12. Verify Dynamic Admin Dashboard & Audit Trail
    dash = client.get("/api/v1/admin/dashboard", headers=admin_hdr)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["total_work_orders"] == 1
    assert dash.json()["kpis"]["approved_work"] == 1
    assert dash.json()["kpis"]["active_iot_devices"] == 1

    audit = client.get(f"/api/v1/audit?work_order_id={wo_id}", headers=admin_hdr)
    assert audit.status_code == 200
    actions = {a["action"] for a in audit.json()}
    assert "work_order_created" in actions
    assert "evidence_uploaded" in actions
    assert "supervisor_review_approved" in actions
    assert "pdf_report_generated" in actions


def test_duplicate_and_blurry_image_detection(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register-company",
        json={
            "company_name": "Vision Test Co",
            "contact_email": "vt@vision.example",
            "admin_full_name": "Vera Admin",
            "admin_email": "vera@vision.example",
            "admin_password": "Password123!",
        },
    )
    hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    cat = client.post(
        "/api/v1/categories",
        headers=hdr,
        json={"name": "Solar Cleaning", "industry": "Energy", "work_type": "Cleaning"},
    ).json()
    wo = client.post(
        "/api/v1/work-orders",
        headers=hdr,
        json={"work_category_id": cat["id"], "title": "Solar Array Row 4"},
    ).json()

    img_bytes = _make_sharp_image(555)
    # Upload same exact image twice -> duplicate detection must trigger
    r1 = client.post(
        f"/api/v1/evidence/work-orders/{wo['id']}/upload",
        headers=hdr,
        data={"evidence_type": "before"},
        files={"file": ("b.jpg", img_bytes, "image/jpeg")},
    )
    assert r1.status_code == 201
    r2 = client.post(
        f"/api/v1/evidence/work-orders/{wo['id']}/upload",
        headers=hdr,
        data={"evidence_type": "after"},
        files={"file": ("a.jpg", img_bytes, "image/jpeg")},
    )
    assert r2.status_code == 201

    blur_bytes = _make_blurry_image()
    r3 = client.post(
        f"/api/v1/evidence/work-orders/{wo['id']}/upload",
        headers=hdr,
        data={"evidence_type": "during"},
        files={"file": ("blur.jpg", blur_bytes, "image/jpeg")},
    )
    assert r3.status_code == 201

    verify = client.post(f"/api/v1/evidence/work-orders/{wo['id']}/verify", headers=hdr)
    assert verify.status_code == 200
    results = verify.json()
    assert any(res["is_duplicate"] for res in results)
    assert any(res["blur_metric"] < 35.0 for res in results)

    # Blank uniform image should be flagged low-detail / not relevant
    blank = np.full((360, 480, 3), 200, dtype=np.uint8)
    ok_b, buf_b = cv2.imencode(".jpg", blank)
    assert ok_b
    r4 = client.post(
        f"/api/v1/evidence/work-orders/{wo['id']}/upload",
        headers=hdr,
        data={"evidence_type": "during"},
        files={"file": ("blank.jpg", buf_b.tobytes(), "image/jpeg")},
    )
    assert r4.status_code == 201
    v2 = client.post(f"/api/v1/evidence/work-orders/{wo['id']}/verify", headers=hdr).json()
    assert any(res["is_relevant"] is False for res in v2)

    score = client.post(f"/api/v1/quality/work-orders/{wo['id']}/calculate", headers=hdr)
    assert score.status_code == 200
    assert score.json()["mandatory_override_triggered"] is True


def test_forgot_password_esp32_cam_and_notifications(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register-company",
        json={
            "company_name": "IT Infra Co",
            "contact_email": "it@infra.example",
            "admin_full_name": "Ian Admin",
            "admin_email": "ian@infra.example",
            "admin_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Forgot & Reset password flow
    fp = client.post("/api/v1/auth/forgot-password", json={"email": "ian@infra.example"})
    assert fp.status_code == 200
    code = fp.json()["dev_reset_code"]

    rp = client.post(
        "/api/v1/auth/reset-password",
        json={"email": "ian@infra.example", "reset_token": code, "new_password": "NewPassword456!"},
    )
    assert rp.status_code == 200

    relogin = client.post("/api/v1/auth/login", json={"email": "ian@infra.example", "password": "NewPassword456!"})
    assert relogin.status_code == 200
    hdr = {"Authorization": f"Bearer {relogin.json()['access_token']}"}

    # Create IT Category & Work Order
    cat = client.post(
        "/api/v1/categories",
        headers=hdr,
        json={"name": "Server Rack Audit", "industry": "IT Infrastructure", "work_type": "Audit"},
    ).json()
    wo = client.post(
        "/api/v1/work-orders",
        headers=hdr,
        json={"work_category_id": cat["id"], "title": "Rack 14 Cooling & Cable Check"},
    ).json()

    # Register ESP32-CAM & upload snapshot
    cam_reg = client.post(
        "/api/v1/iot/devices/register",
        headers=hdr,
        json={
            "device_uid": "ESP32CAM-R14",
            "device_name": "Rack 14 Camera",
            "device_type": "esp32_cam",
            "assigned_work_order_id": wo["id"],
        },
    )
    assert cam_reg.status_code == 201
    cam_token = cam_reg.json()["device_token"]

    snap_bytes = _make_sharp_image(777)
    cam_up = client.post(
        "/api/v1/iot/devices/ESP32CAM-R14/esp32-cam/upload",
        headers={"X-Device-Token": cam_token},
        data={"evidence_type": "iot_snapshot", "caption": "Rack 14 thermal camera view"},
        files={"file": ("cam.jpg", snap_bytes, "image/jpeg")},
    )
    assert cam_up.status_code == 201
    assert cam_up.json()["work_order_id"] == wo["id"]


def test_rbac_isolation_measurements_rework_replacement_and_pdf_escaping(client: TestClient):
    # Register company and test default industries + custom industry
    reg = client.post(
        "/api/v1/auth/register-company",
        json={
            "company_name": "Sec & QA Corp",
            "contact_email": "qa@seccorp.example",
            "admin_full_name": "Admin One",
            "admin_email": "admin1@seccorp.example",
            "admin_password": "Password123!",
        },
    )
    assert reg.status_code == 201
    adm_hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    inds = client.get("/api/v1/admin/industries", headers=adm_hdr)
    assert inds.status_code == 200
    assert len(inds.json()) >= 16

    cust_ind = client.post(
        "/api/v1/admin/industries",
        headers=adm_hdr,
        json={"name": "Biomedical Equipment Calibration", "description": "Hospital devices"},
    )
    assert cust_ind.status_code == 201

    # Create Tech A, Tech B, Sup A, Sup B
    def mk_user(name, email, role):
        r = client.post(
            "/api/v1/admin/users",
            headers=adm_hdr,
            json={"full_name": name, "email": email, "password": "Password123!", "role": role},
        )
        assert r.status_code == 201
        tok = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]
        return r.json()["id"], {"Authorization": f"Bearer {tok}"}

    tech_a_id, tech_a_hdr = mk_user("Tech A", "techa@seccorp.example", "technician")
    _tech_b_id, tech_b_hdr = mk_user("Tech B", "techb@seccorp.example", "technician")
    sup_a_id, sup_a_hdr = mk_user("Sup A", "supa@seccorp.example", "supervisor")
    _sup_b_id, sup_b_hdr = mk_user("Sup B", "supb@seccorp.example", "supervisor")

    # Category with required measurements & mandatory range enforcement
    cat = client.post(
        "/api/v1/categories",
        headers=adm_hdr,
        json={
            "name": "Autoclave Sterilizer Calibration",
            "industry": "Biomedical Equipment Calibration",
            "work_type": "Calibration & QA",
            "required_photos": [
                {"evidence_type": "before", "label": "Before", "min_count": 1, "required": True},
                {"evidence_type": "after", "label": "After", "min_count": 1, "required": True},
            ],
            "required_measurements": [
                {"key": "chamber_temp", "label": "Chamber Temp <C>", "unit": "C", "min_value": 120.0, "max_value": 135.0, "required": True}
            ],
            "acceptance_criteria": {"require_measurements_in_range": True},
            "min_acceptable_score": 80.0,
        },
    ).json()

    # Work order with XML special characters in description to test ReportLab escaping
    wo = client.post(
        "/api/v1/work-orders",
        headers=adm_hdr,
        json={
            "work_category_id": cat["id"],
            "title": "Sterilizer Unit #1 <Main & ICU>",
            "description": "Verify chamber temp > 120C & pressure < 35 PSI.",
            "assigned_technician_id": tech_a_id,
            "assigned_supervisor_id": sup_a_id,
        },
    ).json()
    wo_id = wo["id"]

    # Round 1: Tech A uploads sharp before + blurry after + out-of-range measurement
    up_b = client.post(
        f"/api/v1/evidence/work-orders/{wo_id}/upload",
        headers=tech_a_hdr,
        data={"evidence_type": "before"},
        files={"file": ("b.jpg", _make_sharp_image(801), "image/jpeg")},
    )
    assert up_b.status_code == 201
    b_file_id = up_b.json()["id"]

    up_a_blur = client.post(
        f"/api/v1/evidence/work-orders/{wo_id}/upload",
        headers=tech_a_hdr,
        data={"evidence_type": "after"},
        files={"file": ("a_blur.jpg", _make_blurry_image(), "image/jpeg")},
    )
    assert up_a_blur.status_code == 201

    # Isolation check: Tech B and Sup B must NOT access Tech A / Sup A's work order or evidence file
    assert client.get(f"/api/v1/work-orders/{wo_id}", headers=tech_b_hdr).status_code == 403
    assert client.get(f"/api/v1/evidence/files/{b_file_id}", headers=tech_b_hdr).status_code == 403
    assert client.get(f"/api/v1/work-orders/{wo_id}", headers=sup_b_hdr).status_code == 403
    assert client.get(f"/api/v1/audit?work_order_id={wo_id}", headers=tech_b_hdr).status_code == 403

    # Out-of-range standalone measurement triggers mandatory override
    m_bad = client.post(
        f"/api/v1/work-orders/{wo_id}/measurements",
        headers=tech_a_hdr,
        json={"measurements": [{"measurement_key": "chamber_temp", "measured_value": 105.0}]},
    )
    assert m_bad.status_code == 201
    assert m_bad.json()[0]["is_within_range"] is False

    sub1 = client.post(f"/api/v1/work-orders/{wo_id}/submit-for-verification", headers=tech_a_hdr)
    assert sub1.status_code == 200
    assess1 = client.get(f"/api/v1/quality/work-orders/{wo_id}/assessment", headers=sup_a_hdr).json()
    assert assess1["mandatory_override_triggered"] is True

    # Sup A requests rework -> Round 2
    rw = client.post(
        f"/api/v1/quality/work-orders/{wo_id}/review",
        headers=sup_a_hdr,
        json={"decision": "rework_required", "rework_instructions": "Recapture after photo & re-calibrate temp."},
    )
    assert rw.status_code == 200
    assert rw.json()["current_round"] == 2

    # Round 2: Tech A uploads crisp after photo + valid measurement (Round 1 blurry file preserved in DB!)
    up_a_sharp = client.post(
        f"/api/v1/evidence/work-orders/{wo_id}/upload",
        headers=tech_a_hdr,
        data={"evidence_type": "after"},
        files={"file": ("a_sharp.jpg", _make_sharp_image(802, add_box=True), "image/jpeg")},
    )
    assert up_a_sharp.status_code == 201

    m_good = client.post(
        f"/api/v1/work-orders/{wo_id}/measurements",
        headers=tech_a_hdr,
        json={"measurements": [{"measurement_key": "chamber_temp", "measured_value": 126.5}]},
    )
    assert m_good.status_code == 201
    assert m_good.json()[0]["is_within_range"] is True

    sub2 = client.post(f"/api/v1/work-orders/{wo_id}/submit-for-verification", headers=tech_a_hdr)
    assert sub2.status_code == 200
    assess2 = client.get(f"/api/v1/quality/work-orders/{wo_id}/assessment", headers=sup_a_hdr).json()
    assert assess2["mandatory_override_triggered"] is False
    assert assess2["overall_score"] >= 80.0

    # Prior Round 1 evidence must still be preserved
    all_ev = client.get(f"/api/v1/evidence/work-orders/{wo_id}", headers=sup_a_hdr).json()
    assert len(all_ev) == 3

    # Test IoT simulation endpoint & enrichment
    dev_reg = client.post(
        "/api/v1/iot/devices/register",
        headers=adm_hdr,
        json={
            "device_uid": "ESP32-BIO-01",
            "device_name": "Autoclave Sensor",
            "assigned_work_order_id": wo_id,
            "sensors": [{"sensor_key": "temperature", "sensor_name": "Chamber Probe", "sensor_type": "thermal", "unit": "C", "min_acceptable": 120.0, "max_acceptable": 135.0}],
        },
    )
    assert dev_reg.status_code == 201
    dev_id = dev_reg.json()["id"]
    sim_resp = client.post(f"/api/v1/iot/devices/{dev_id}/simulate-reading", headers=tech_a_hdr, json={})
    assert sim_resp.status_code == 201
    assert sim_resp.json()["is_simulated"] is True

    devs = client.get("/api/v1/iot/devices", headers=tech_a_hdr).json()
    assert len(devs[0]["latest_readings"]) >= 1

    # Sup A approves & generates PDF with XML special chars
    assert client.post(
        f"/api/v1/quality/work-orders/{wo_id}/review",
        headers=sup_a_hdr,
        json={"decision": "approved", "comments": "Verified <135C & >120C OK!"},
    ).status_code == 200

    pdf = client.post(f"/api/v1/reports/work-orders/{wo_id}/generate", headers=sup_a_hdr)
    assert pdf.status_code == 201
    rep_id = pdf.json()["id"]

    # Tech B must NOT list or download Tech A's PDF report
    assert len(client.get("/api/v1/reports", headers=tech_b_hdr).json()) == 0
    assert client.get(f"/api/v1/reports/{rep_id}/download", headers=tech_b_hdr).status_code == 403
    assert client.get(f"/api/v1/reports/{rep_id}/download", headers=sup_a_hdr).status_code == 200

    # Profile update & web portal HTML check
    me_up = client.put("/api/v1/auth/me", headers=tech_a_hdr, json={"full_name": "Tech A Updated", "phone": "+1-555-9999"})
    assert me_up.status_code == 200
    assert me_up.json()["full_name"] == "Tech A Updated"

    home_resp = client.get("/")
    assert home_resp.status_code == 200
    assert "ProofOps AI" in home_resp.text
    assert client.get("/static/css/styles.css").status_code == 200
    assert client.get("/static/js/api.js").status_code == 200
    assert client.get("/static/js/charts.js").status_code == 200
    assert client.get("/static/js/app.js").status_code == 200
    assert client.get("/favicon.ico").status_code == 200
    assert client.get("/health").status_code == 200

    # Work-order search & priority filtering
    searched = client.get("/api/v1/work-orders?search=Sterilizer&priority=medium", headers=adm_hdr)
    assert searched.status_code == 200
    assert len(searched.json()) == 1
    assert client.get("/api/v1/work-orders?search=NONEXISTENT_XYZ", headers=adm_hdr).json() == []

    # Category standard create & delete
    std = client.post(
        "/api/v1/categories/standards",
        headers=adm_hdr,
        json={"work_category_id": cat["id"], "name": "ISO 17665", "standard_code": "ISO-17665"},
    )
    assert std.status_code == 201
    assert client.delete(f"/api/v1/categories/standards/{std.json()['id']}", headers=adm_hdr).status_code == 200

    # Checklist create, update (in-place + versioned), and soft-delete
    chk_new = client.post(
        "/api/v1/checklists",
        headers=adm_hdr,
        json={
            "work_category_id": cat["id"],
            "title": "Autoclave QA",
            "items": [{"item_name": "Seal clean", "item_type": "pass_fail", "expected_result": "pass", "is_required": True}],
        },
    ).json()
    chk_up = client.put(
        f"/api/v1/checklists/{chk_new['id']}",
        headers=adm_hdr,
        json={
            "title": "Autoclave QA v1b",
            "items": [
                {"item_name": "Seal clean", "item_type": "pass_fail", "expected_result": "pass", "is_required": True},
                {"item_name": "Optional log", "item_type": "notes", "is_required": False},
            ],
        },
    )
    assert chk_up.status_code == 200
    assert len(chk_up.json()["items"]) == 2
    assert client.delete(f"/api/v1/checklists/{chk_new['id']}", headers=adm_hdr).status_code == 200

    # Mark all notifications read
    ra = client.post("/api/v1/notifications/read-all", headers=tech_a_hdr)
    assert ra.status_code == 200
    assert client.get("/api/v1/notifications?unread_only=true", headers=tech_a_hdr).json() == []



