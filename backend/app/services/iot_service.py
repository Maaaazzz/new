from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.entities import IoTDevice, IoTReading, IoTSensor, WorkOrder
from app.schemas.all_schemas import IoTReadingBatchIn
from app.services.notification_service import notify_user


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def ingest_iot_readings(
    db: Session,
    device: IoTDevice,
    payload: IoTReadingBatchIn,
    ip_address: Optional[str] = None,
) -> list[IoTReading]:
    target_wo_id = payload.work_order_id or device.assigned_work_order_id
    work_order: Optional[WorkOrder] = None
    if target_wo_id:
        work_order = (
            db.query(WorkOrder)
            .filter(WorkOrder.id == target_wo_id, WorkOrder.company_id == device.company_id)
            .first()
        )

    sensors_by_key = {
        s.sensor_key: s
        for s in db.query(IoTSensor).filter(IoTSensor.device_id == device.id, IoTSensor.is_active == True).all()  # noqa: E712
    }

    # Fallback category range definitions if sensor rows don't specify min/max
    cat_ranges = {}
    if work_order and work_order.work_category and work_order.work_category.required_sensors_json:
        for req_s in work_order.work_category.required_sensors_json:
            cat_ranges[req_s.get("sensor_key")] = req_s

    device.connection_status = "online"
    device.last_seen_at = utcnow()
    if ip_address:
        device.ip_address = ip_address

    created_readings: list[IoTReading] = []
    alerts: list[str] = []

    for item in payload.readings:
        sensor = sensors_by_key.get(item.sensor_key)
        cat_cfg = cat_ranges.get(item.sensor_key, {})

        min_acc = sensor.min_acceptable if (sensor and sensor.min_acceptable is not None) else cat_cfg.get("min_acceptable")
        max_acc = sensor.max_acceptable if (sensor and sensor.max_acceptable is not None) else cat_cfg.get("max_acceptable")
        unit = item.unit or (sensor.unit if sensor else cat_cfg.get("unit", ""))

        is_out = False
        alert_msg = None
        if min_acc is not None and item.sensor_value < float(min_acc):
            is_out = True
            alert_msg = f"{item.sensor_key} value {item.sensor_value} {unit} below minimum {min_acc} {unit}"
        elif max_acc is not None and item.sensor_value > float(max_acc):
            is_out = True
            alert_msg = f"{item.sensor_key} value {item.sensor_value} {unit} exceeds maximum {max_acc} {unit}"

        reading = IoTReading(
            device_id=device.id,
            sensor_id=sensor.id if sensor else None,
            work_order_id=work_order.id if work_order else None,
            company_id=device.company_id,
            sensor_key=item.sensor_key,
            sensor_value=item.sensor_value,
            unit=unit,
            is_out_of_range=is_out,
            alert_message=alert_msg,
            is_simulated=payload.is_simulated,
            recorded_at=item.recorded_at or utcnow(),
        )
        db.add(reading)
        created_readings.append(reading)
        if alert_msg:
            alerts.append(alert_msg)

    if alerts and work_order:
        alert_summary = "; ".join(alerts)
        notify_user(
            db,
            company_id=device.company_id,
            user_id=work_order.assigned_supervisor_id,
            title=f"IoT Threshold Alert: {work_order.work_order_code}",
            message=f"Device {device.device_name} reported out-of-range readings: {alert_summary}",
            notification_type="iot_alert",
            work_order_id=work_order.id,
        )
        notify_user(
            db,
            company_id=device.company_id,
            user_id=work_order.assigned_technician_id,
            title=f"IoT Threshold Alert: {work_order.work_order_code}",
            message=f"Sensor out of configured limits: {alert_summary}",
            notification_type="iot_alert",
            work_order_id=work_order.id,
        )

    db.flush()
    return created_readings
