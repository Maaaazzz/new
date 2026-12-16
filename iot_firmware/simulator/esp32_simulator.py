"""
ProofOps AI - ESP32 & ESP32-CAM IoT Simulator (SIMULATION MODE ONLY)
--------------------------------------------------------------------
Use this script to test ProofOps AI IoT sensor ingestion and ESP32-CAM
snapshot uploads when physical ESP32 hardware is unavailable.
All readings sent by this script are explicitly marked `is_simulated=True`.
"""

import argparse
import random
import time
from datetime import datetime, timezone

import httpx


def _parse_sensor_spec(raw: str) -> tuple[str, float, float, str]:
    parts = raw.split(":")
    if len(parts) != 4:
        raise ValueError(f"Invalid --sensor format '{raw}'. Expected key:min:max:unit")
    return parts[0].strip(), float(parts[1]), float(parts[2]), parts[3].strip()


def _make_cam_frame(device_uid: str, seq: int) -> bytes:
    import cv2
    import numpy as np

    img = np.zeros((480, 640, 3), dtype=np.uint8)
    img[:, :] = (28, 38, 52)
    for y in range(60, 440, 40):
        cv2.line(img, (20, y), (620, y), (60, 90, 120), 1)
    cv2.rectangle(img, (80, 120), (560, 360), (13, 148, 136), 3)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    cv2.putText(img, f"ESP32-CAM [SIMULATED] {device_uid}", (40, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (204, 251, 241), 2)
    cv2.putText(img, f"Frame #{seq} | {ts}", (95, 250), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    if not ok:
        raise RuntimeError("Failed to encode simulated ESP32-CAM JPEG frame")
    return buf.tobytes()


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate ESP32 & ESP32-CAM telemetry for ProofOps AI")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Backend base URL")
    parser.add_argument("--device-uid", required=True, help="Registered device UID")
    parser.add_argument("--device-token", required=True, help="Device authentication token")
    parser.add_argument("--mode", choices=["readings", "cam"], default="readings", help="Simulation mode")
    parser.add_argument("--work-order-id", type=int, default=None, help="Target work order ID")
    parser.add_argument(
        "--sensor",
        action="append",
        dest="sensors",
        help="Sensor spec key:min:max:unit (repeatable, readings mode)",
    )
    parser.add_argument("--evidence-type", default="iot_snapshot", help="Evidence type for cam mode")
    parser.add_argument("--interval", type=float, default=5.0, help="Seconds between packets")
    parser.add_argument("--count", type=int, default=3, help="Number of packets/frames to send")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    headers = {"X-Device-Token": args.device_token}

    if args.mode == "cam":
        url = f"{base}/api/v1/iot/devices/{args.device_uid}/esp32-cam/upload"
        print(f"[SIMULATION MODE] Uploading {args.count} simulated ESP32-CAM frames -> {url}")
        for i in range(args.count):
            frame = _make_cam_frame(args.device_uid, i + 1)
            data = {
                "evidence_type": args.evidence_type,
                "caption": f"[SIMULATED ESP32-CAM] {args.device_uid} frame #{i + 1}",
            }
            if args.work_order_id is not None:
                data["work_order_id"] = str(args.work_order_id)
            resp = httpx.post(
                url,
                headers=headers,
                data=data,
                files={"file": (f"{args.device_uid}_sim_{i + 1}.jpg", frame, "image/jpeg")},
                timeout=15.0,
            )
            print(f"Frame {i + 1}: HTTP {resp.status_code} -> {resp.text}")
            if i + 1 < args.count:
                time.sleep(args.interval)
        return

    specs = (
        [_parse_sensor_spec(s) for s in args.sensors]
        if args.sensors
        else [("temperature", 22.0, 48.0, "C"), ("voltage", 225.0, 238.0, "V")]
    )
    url = f"{base}/api/v1/iot/readings/ingest"
    print(f"[SIMULATION MODE] Sending {args.count} telemetry batches for {args.device_uid} -> {url}")
    for i in range(args.count):
        payload = {
            "device_uid": args.device_uid,
            "work_order_id": args.work_order_id,
            "is_simulated": True,
            "readings": [
                {"sensor_key": key, "sensor_value": round(random.uniform(mn, mx), 2), "unit": unit}
                for key, mn, mx, unit in specs
            ],
        }
        resp = httpx.post(url, headers=headers, json=payload, timeout=10.0)
        print(f"Batch {i + 1}: HTTP {resp.status_code} -> {resp.text}")
        if i + 1 < args.count:
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
