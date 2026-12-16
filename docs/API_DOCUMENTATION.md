# ProofOps AI – REST API Documentation

Base URL: `http://<host>:8000/api/v1`  
Interactive Swagger/OpenAPI Docs: `http://<host>:8000/docs`

All protected endpoints require `Authorization: Bearer <access_token>`.  
All IoT hardware endpoints require `X-Device-Token: <device_token>`.

## 1. Authentication (`/auth`)
- `POST /auth/register-company` — Register a new company + primary admin user. Returns JWT access/refresh tokens.
- `POST /auth/login` — Authenticate with `email` & `password`.
- `POST /auth/refresh` — Rotate refresh token and issue a fresh access token.
- `POST /auth/logout` — Revoke refresh token and log audit event.
- `POST /auth/forgot-password` — Generate password reset code.
- `POST /auth/reset-password` — Reset password using reset code (revokes active refresh tokens).
- `GET /auth/me`, `PUT /auth/me` — Retrieve or update authenticated user profile.

## 2. Admin & Company Management (`/admin`)
- `GET /admin/company`, `PUT /admin/company` — Read/update company details.
- `POST /admin/departments`, `GET /admin/departments` — Manage departments.
- `POST /admin/industries`, `GET /admin/industries` — List seeded multi-industry options and add custom industries.
- `POST /admin/users`, `GET /admin/users`, `PUT /admin/users/{user_id}` — Add/manage technicians, supervisors, and admins.
- `GET /admin/dashboard` — Live database KPIs (11 metrics) and chart series (work completion, score distribution, department/category performance, monthly & rework trends).

## 3. Universal Work Categories & Standards (`/categories`)
- `POST /categories`, `GET /categories`, `GET /categories/{id}`, `PUT /categories/{id}` — Configure any industry work category, required photos, required measurements, required IoT sensors, scoring weights, minimum score, and approval rules.
- `POST /categories/standards`, `GET /categories/{id}/standards` — Define industry standards & mandatory pass conditions.

## 4. Assets & Equipment (`/assets`)
- `POST /assets`, `GET /assets` — Manage company equipment/assets.

## 5. Dynamic Checklists (`/checklists`)
- `POST /checklists`, `GET /checklists` — Create dynamic checklist templates supporting `yes_no`, `pass_fail`, `text`, `numeric`, `dropdown`, `image`, `datetime`, `notes`.
- `GET /checklists/work-orders/{work_order_id}` — Retrieve checklist items & evaluation for a work order.
- `POST /checklists/work-orders/{work_order_id}/submit` — Submit responses and trigger range/completeness validation.

## 6. Work Orders (`/work-orders`)
- `POST /work-orders`, `GET /work-orders`, `GET /work-orders/{id}` — Create, filter, and inspect work orders.
- `POST /work-orders/{id}/assign` — Assign technician and/or supervisor.
- `POST /work-orders/{id}/status` — Transition work order status across the 10-state lifecycle.
- `GET /work-orders/{id}/measurements`, `POST /work-orders/{id}/measurements` — Retrieve and submit standalone technical measurements validated against category ranges.
- `POST /work-orders/{id}/submit-for-verification` — Runs AI verification, calculates quality score, marks open reworks resubmitted, and transitions to `quality_review_required` (or `approved` if category policy disables mandatory supervisor review and all checks pass).

## 7. Evidence & AI Verification (`/evidence`)
- `POST /evidence/work-orders/{id}/upload` — Multipart upload of `before`, `after`, `during`, `checklist_item`, or `iot_snapshot` image.
- `GET /evidence/work-orders/{id}`, `GET /evidence/files/{file_id}` — List & download company-isolated evidence photos.
- `POST /evidence/work-orders/{id}/verify` — Execute OpenCV quality/clarity/blur/duplicate/before-after analysis + configured AI Vision API.
- `GET /evidence/work-orders/{id}/ai-results` — Retrieve AI findings.

## 8. IoT & ESP32 Integration (`/iot`)
- `POST /iot/devices/register` — Register an ESP32 or ESP32-CAM and receive a one-time `device_token`.
- `GET /iot/devices` — List devices, connection status, and configured sensors.
- `POST /iot/devices/{id}/connect` — Bind device to a work order/asset and update connection status.
- `PUT /iot/devices/{id}/sensors` — Dynamically configure sensor keys and acceptable ranges.
- `POST /iot/readings/ingest` — Authenticated (`X-Device-Token`) batch sensor reading ingestion.
- `POST /iot/devices/{device_uid}/esp32-cam/upload` — Authenticated (`X-Device-Token`) JPEG upload from ESP32-CAM.
- `POST /iot/devices/{id}/simulate-reading` — Explicitly labeled simulation endpoint (`is_simulated=True`) for testing without physical ESP32 hardware.
- `GET /iot/readings` — Query historical sensor readings & out-of-range alerts.

## 9. Quality Scoring & Supervisor Review (`/quality`)
- `POST /quality/work-orders/{id}/calculate`, `GET /quality/work-orders/{id}/assessment` — Compute/retrieve weighted quality score & mandatory overrides.
- `POST /quality/work-orders/{id}/review` — Supervisor decision (`approved`, `rejected`, `rework_required`).
- `GET /quality/reworks` — List rework requests.
- `GET /quality/technician-performance` — Live technician metrics.

## 10. Reports, Notifications & Audit
- `POST /reports/work-orders/{id}/generate`, `GET /reports`, `GET /reports/{id}/download` — ReportLab PDF generation & protected download.
- `GET /notifications`, `POST /notifications/{id}/read` — User notifications.
- `GET /audit` — Full company/work-order audit log trail.
