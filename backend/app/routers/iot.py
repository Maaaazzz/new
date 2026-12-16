import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.auth.security import (
    ensure_work_order_access,
    generate_device_token,
    get_current_user,
    hash_token,
    require_roles,
    verify_iot_device_auth,
)
from app.config import get_settings
from app.database import get_db
from app.models.entities import Asset, EvidenceFile, IoTDevice, IoTReading, IoTSensor, User, WorkCategory, WorkOrder
from app.schemas.all_schemas import (
    IoTDeviceConnectRequest,
    IoTDeviceRegisterRequest,
    IoTReadingBatchIn,
    IoTReadingItem,
    IoTSensorConfigUpdate,
    IoTSimulateReadingRequest,
)
from app.services.ai_verification import compute_dhash, compute_sha256
from app.services.audit_service import log_audit
from app.services.iot_service import ingest_iot_readings

router = APIRouter(prefix="/iot", tags=["IoT & ESP32 Integration"])


def _device_to_dict(d: IoTDevice, db: Optional[Session] = None) -> dict:
    latest_by_key: dict[str, dict] = {}
    if db is not None:
        recent_rows = (
            db.query(IoTReading)
            .filter(IoTReading.device_id == d.id)
            .order_by(IoTReading.recorded_at.desc())
            .limit(50)
            .all()
        )
        for rd in recent_rows:
            if rd.sensor_key not in latest_by_key:
                latest_by_key[rd.sensor_key] = {
                    "sensor_key": rd.sensor_key,
                    "sensor_value": rd.sensor_value,
                    "unit": rd.unit,
                    "is_out_of_range": rd.is_out_of_range,
                    "alert_message": rd.alert_message,
                    "is_simulated": rd.is_simulated,
                    "recorded_at": rd.recorded_at,
                }

    return {
        "id": d.id,
        "company_id": d.company_id,
        "work_category_id": d.work_category_id,
        "asset_id": d.asset_id,
        "assigned_work_order_id": d.assigned_work_order_id,
        "device_uid": d.device_uid,
        "device_name": d.device_name,
        "device_type": d.device_type,
        "firmware_version": d.firmware_version,
        "ip_address": d.ip_address,
        "connection_status": d.connection_status,
        "last_seen_at": d.last_seen_at,
        "sensors": [
            {
                "id": s.id,
                "sensor_key": s.sensor_key,
                "sensor_name": s.sensor_name,
                "sensor_type": s.sensor_type,
                "unit": s.unit,
                "min_acceptable": s.min_acceptable,
                "max_acceptable": s.max_acceptable,
                "is_required": s.is_required,
                "is_active": s.is_active,
                "latest_reading": latest_by_key.get(s.sensor_key),
            }
            for s in d.sensors
        ],
        "latest_readings": list(latest_by_key.values()),
    }


@router.post("/devices/register", status_code=status.HTTP_201_CREATED)
def register_iot_device(
    payload: IoTDeviceRegisterRequest,
    current_user: User = Depends(require_roles("admin", "supervisor", "technician")),
    db: Session = Depends(get_db),
):
    if db.query(IoTDevice).filter(IoTDevice.device_uid == payload.device_uid.strip()).first():
        raise HTTPException(status_code=400, detail="Device UID already registered")

    if payload.work_category_id is not None:
        cat = db.query(WorkCategory).filter(WorkCategory.id == payload.work_category_id, WorkCategory.company_id == current_user.company_id).first()
        if not cat:
            raise HTTPException(status_code=404, detail="Work category not found in your company")
    if payload.asset_id is not None:
        asset = db.query(Asset).filter(Asset.id == payload.asset_id, Asset.company_id == current_user.company_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found in your company")
    if payload.assigned_work_order_id is not None:
        wo = db.query(WorkOrder).filter(WorkOrder.id == payload.assigned_work_order_id).first()
        ensure_work_order_access(wo, current_user)

    raw_token = generate_device_token()
    device = IoTDevice(
        company_id=current_user.company_id,
        work_category_id=payload.work_category_id,
        asset_id=payload.asset_id,
        assigned_work_order_id=payload.assigned_work_order_id,
        device_uid=payload.device_uid.strip(),
        device_name=payload.device_name.strip(),
        device_type=payload.device_type,
        device_token_hash=hash_token(raw_token),
        firmware_version=payload.firmware_version,
        connection_status="offline",
    )
    db.add(device)
    db.flush()

    for s in payload.sensors:
        db.add(
            IoTSensor(
                device_id=device.id,
                company_id=current_user.company_id,
                work_category_id=payload.work_category_id,
                sensor_key=s.sensor_key.strip(),
                sensor_name=s.sensor_name.strip(),
                sensor_type=s.sensor_type.strip(),
                unit=s.unit.strip(),
                min_acceptable=s.min_acceptable,
                max_acceptable=s.max_acceptable,
                is_required=s.is_required,
            )
        )

    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        action="iot_device_registered",
        entity_type="iot_device",
        entity_id=device.id,
        details={"device_uid": device.device_uid, "device_type": device.device_type},
    )
    db.commit()
    db.refresh(device)

    resp = _device_to_dict(device, db)
    resp["device_token"] = raw_token  # Shown once upon registration for flashing ESP32
    return resp


@router.get("/devices")
def list_iot_devices(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    devices = (
        db.query(IoTDevice)
        .filter(IoTDevice.company_id == current_user.company_id)
        .order_by(IoTDevice.created_at.desc())
        .all()
    )
    return [_device_to_dict(d, db) for d in devices]


@router.post("/devices/{device_id}/connect")
def connect_device_to_work_order(
    device_id: int,
    payload: IoTDeviceConnectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    device = (
        db.query(IoTDevice)
        .filter(IoTDevice.id == device_id, IoTDevice.company_id == current_user.company_id)
        .first()
    )
    if not device:
        raise HTTPException(status_code=404, detail="IoT device not found")

    if payload.work_order_id is not None:
        wo = db.query(WorkOrder).filter(WorkOrder.id == payload.work_order_id).first()
        ensure_work_order_access(wo, current_user)
        device.assigned_work_order_id = wo.id
    if payload.asset_id is not None:
        asset = db.query(Asset).filter(Asset.id == payload.asset_id, Asset.company_id == current_user.company_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="Asset not found")
        device.asset_id = asset.id
    if payload.ip_address:
        device.ip_address = payload.ip_address
    device.connection_status = payload.connection_status
    device.last_seen_at = datetime.now(timezone.utc).replace(tzinfo=None)

    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        work_order_id=device.assigned_work_order_id,
        action="iot_device_connected",
        entity_type="iot_device",
        entity_id=device.id,
        details={"status": device.connection_status, "work_order_id": device.assigned_work_order_id},
    )
    db.commit()
    db.refresh(device)
    return _device_to_dict(device, db)


@router.put("/devices/{device_id}/sensors")
def update_device_sensors(
    device_id: int,
    payload: IoTSensorConfigUpdate,
    current_user: User = Depends(require_roles("admin", "supervisor")),
    db: Session = Depends(get_db),
):
    device = (
        db.query(IoTDevice)
        .filter(IoTDevice.id == device_id, IoTDevice.company_id == current_user.company_id)
        .first()
    )
    if not device:
        raise HTTPException(status_code=404, detail="IoT device not found")

    db.query(IoTSensor).filter(IoTSensor.device_id == device.id).delete()
    for s in payload.sensors:
        db.add(
            IoTSensor(
                device_id=device.id,
                company_id=current_user.company_id,
                work_category_id=device.work_category_id,
                sensor_key=s.sensor_key.strip(),
                sensor_name=s.sensor_name.strip(),
                sensor_type=s.sensor_type.strip(),
                unit=s.unit.strip(),
                min_acceptable=s.min_acceptable,
                max_acceptable=s.max_acceptable,
                is_required=s.is_required,
            )
        )
    db.commit()
    db.refresh(device)
    return _device_to_dict(device, db)


@router.post("/devices/{device_id}/simulate-reading", status_code=status.HTTP_201_CREATED)
def simulate_device_reading(
    device_id: int,
    payload: IoTSimulateReadingRequest,
    current_user: User = Depends(require_roles("admin", "supervisor", "technician")),
    db: Session = Depends(get_db),
):
    """Explicitly labeled simulation endpoint for testing IoT workflows when physical ESP32 hardware is unavailable."""
    device = (
        db.query(IoTDevice)
        .filter(IoTDevice.id == device_id, IoTDevice.company_id == current_user.company_id)
        .first()
    )
    if not device:
        raise HTTPException(status_code=404, detail="IoT device not found")

    target_wo_id = payload.work_order_id or device.assigned_work_order_id
    if target_wo_id is not None:
        wo = db.query(WorkOrder).filter(WorkOrder.id == target_wo_id).first()
        ensure_work_order_access(wo, current_user)

    items = list(payload.readings)
    if not items:
        for s in device.sensors:
            if not s.is_active:
                continue
            if s.min_acceptable is not None and s.max_acceptable is not None:
                val = round((s.min_acceptable + s.max_acceptable) / 2.0, 2)
            elif s.min_acceptable is not None:
                val = round(s.min_acceptable + 1.0, 2)
            elif s.max_acceptable is not None:
                val = round(s.max_acceptable - 1.0, 2)
            else:
                val = 25.0
            items.append(IoTReadingItem(sensor_key=s.sensor_key, sensor_value=val, unit=s.unit))

    if not items:
        raise HTTPException(status_code=400, detail="No sensors configured on device and no readings provided")

    batch = IoTReadingBatchIn(
        device_uid=device.device_uid,
        work_order_id=target_wo_id,
        is_simulated=True,
        readings=items,
    )
    created = ingest_iot_readings(db, device=device, payload=batch)
    log_audit(
        db,
        company_id=current_user.company_id,
        user_id=current_user.id,
        work_order_id=target_wo_id,
        action="iot_reading_simulated",
        entity_type="iot_device",
        entity_id=device.id,
        details={"is_simulated": True, "count": len(created)},
    )
    db.commit()
    return {
        "device_uid": device.device_uid,
        "is_simulated": True,
        "ingested_count": len(created),
        "out_of_range_count": sum(1 for r in created if r.is_out_of_range),
        "readings": [
            {
                "id": r.id,
                "sensor_key": r.sensor_key,
                "sensor_value": r.sensor_value,
                "unit": r.unit,
                "is_out_of_range": r.is_out_of_range,
                "alert_message": r.alert_message,
                "is_simulated": True,
                "recorded_at": r.recorded_at,
            }
            for r in created
        ],
    }


@router.post("/readings/ingest", status_code=status.HTTP_201_CREATED)
def ingest_readings_from_esp32(
    payload: IoTReadingBatchIn,
    request: Request,
    db: Session = Depends(get_db),
):
    device = verify_iot_device_auth(request, payload.device_uid, db)
    created = ingest_iot_readings(
        db,
        device=device,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {
        "device_uid": device.device_uid,
        "ingested_count": len(created),
        "out_of_range_count": sum(1 for r in created if r.is_out_of_range),
        "readings": [
            {
                "id": r.id,
                "sensor_key": r.sensor_key,
                "sensor_value": r.sensor_value,
                "unit": r.unit,
                "is_out_of_range": r.is_out_of_range,
                "alert_message": r.alert_message,
                "is_simulated": r.is_simulated,
                "recorded_at": r.recorded_at,
            }
            for r in created
        ],
    }


@router.post("/devices/{device_uid}/esp32-cam/upload", status_code=status.HTTP_201_CREATED)
async def esp32_cam_upload(
    device_uid: str,
    request: Request,
    evidence_type: str = Form("iot_snapshot"),
    work_order_id: Optional[int] = Form(None),
    caption: Optional[str] = Form("ESP32-CAM Capture"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    device = verify_iot_device_auth(request, device_uid, db)
    target_wo_id = work_order_id or device.assigned_work_order_id
    if not target_wo_id:
        raise HTTPException(status_code=400, detail="No work_order_id assigned to ESP32-CAM device")

    wo = (
        db.query(WorkOrder)
        .filter(WorkOrder.id == target_wo_id, WorkOrder.company_id == device.company_id)
        .first()
    )
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found")

    raw_bytes = await file.read()
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(raw_bytes) == 0 or len(raw_bytes) > max_bytes:
        raise HTTPException(status_code=400, detail="Image file is empty or exceeds max upload size")

    content_type = (file.content_type or "image/jpeg").lower()
    if content_type not in {"image/jpeg", "image/jpg", "image/png", "image/webp"}:
        raise HTTPException(status_code=400, detail=f"Unsupported image MIME type: {content_type}")

    wo_dir = settings.upload_path / f"company_{wo.company_id}" / f"wo_{wo.id}"
    wo_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"esp32cam_{uuid.uuid4().hex[:10]}.jpg"
    stored_path = wo_dir / stored_name
    stored_path.write_bytes(raw_bytes)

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
        uploaded_by=None,
        evidence_type=evidence_type if evidence_type in ("before", "after", "during", "iot_snapshot") else "iot_snapshot",
        file_name=file.filename or stored_name,
        file_path=str(stored_path),
        mime_type=content_type,
        file_size_bytes=len(raw_bytes),
        sha256_hash=compute_sha256(raw_bytes),
        perceptual_hash=dhash_val,
        caption=caption,
        submission_round=wo.current_round,
    )
    device.connection_status = "online"
    device.last_seen_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add(ef)
    db.commit()
    db.refresh(ef)
    return {"id": ef.id, "work_order_id": wo.id, "device_uid": device.device_uid, "file_name": ef.file_name}


@router.get("/readings")
def list_iot_readings(
    work_order_id: int | None = None,
    device_id: int | None = None,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if work_order_id is not None:
        wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
        ensure_work_order_access(wo, current_user)

    q = db.query(IoTReading).filter(IoTReading.company_id == current_user.company_id)
    role_name = current_user.role.name if current_user.role else ""
    if work_order_id is not None:
        q = q.filter(IoTReading.work_order_id == work_order_id)
    elif role_name == "technician":
        assigned_wo_ids = [
            row[0]
            for row in db.query(WorkOrder.id)
            .filter(
                WorkOrder.company_id == current_user.company_id,
                WorkOrder.assigned_technician_id == current_user.id,
            )
            .all()
        ]
        if not assigned_wo_ids:
            return []
        q = q.filter(IoTReading.work_order_id.in_(assigned_wo_ids))

    if device_id:
        q = q.filter(IoTReading.device_id == device_id)
    rows = q.order_by(IoTReading.recorded_at.desc()).limit(min(limit, 500)).all()
    return [
        {
            "id": r.id,
            "device_id": r.device_id,
            "work_order_id": r.work_order_id,
            "sensor_key": r.sensor_key,
            "sensor_value": r.sensor_value,
            "unit": r.unit,
            "is_out_of_range": r.is_out_of_range,
            "alert_message": r.alert_message,
            "is_simulated": r.is_simulated,
            "recorded_at": r.recorded_at,
        }
        for r in rows
    ]
