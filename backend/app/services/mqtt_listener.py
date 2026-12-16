import json
import logging
from typing import Optional

import paho.mqtt.client as mqtt

from app.auth.security import hash_token
from app.config import get_settings
from app.database import SessionLocal
from app.models.entities import IoTDevice
from app.schemas.all_schemas import IoTReadingBatchIn, IoTReadingItem
from app.services.iot_service import ingest_iot_readings

logger = logging.getLogger("proofops.mqtt")
_mqtt_client: Optional[mqtt.Client] = None


def start_mqtt_listener() -> None:
    global _mqtt_client
    settings = get_settings()
    if not settings.MQTT_ENABLED:
        return

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if settings.MQTT_USERNAME:
        client.username_pw_set(settings.MQTT_USERNAME, settings.MQTT_PASSWORD)

    topic = f"{settings.MQTT_TOPIC_PREFIX.rstrip('/')}/+/readings"

    def on_connect(c, _userdata, _flags, reason_code, _properties=None):
        logger.info("Connected to MQTT broker (code=%s), subscribing to %s", reason_code, topic)
        c.subscribe(topic)

    def on_message(_c, _userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
            device_uid = payload.get("device_uid")
            device_token = payload.get("device_token", "")
            if not device_uid or not device_token:
                return
            with SessionLocal() as db:
                device = db.query(IoTDevice).filter(IoTDevice.device_uid == device_uid).first()
                if not device or device.device_token_hash != hash_token(device_token):
                    logger.warning("Unauthorized MQTT reading from device_uid=%s", device_uid)
                    return
                items = [IoTReadingItem(**r) for r in payload.get("readings", [])]
                batch = IoTReadingBatchIn(
                    device_uid=device_uid,
                    work_order_id=payload.get("work_order_id"),
                    is_simulated=bool(payload.get("is_simulated", False)),
                    readings=items,
                )
                ingest_iot_readings(db, device, batch)
                db.commit()
        except Exception as exc:
            logger.exception("Failed processing MQTT message: %s", exc)

    client.on_connect = on_connect
    client.on_message = on_message
    try:
        client.connect_async(settings.MQTT_BROKER_HOST, settings.MQTT_BROKER_PORT, 60)
        client.loop_start()
        _mqtt_client = client
    except Exception as exc:
        logger.warning("Could not start MQTT listener: %s", exc)


def stop_mqtt_listener() -> None:
    global _mqtt_client
    if _mqtt_client:
        _mqtt_client.loop_stop()
        _mqtt_client.disconnect()
        _mqtt_client = None
