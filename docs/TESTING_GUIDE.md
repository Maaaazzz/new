# ProofOps AI – Testing & Validation Guide

## 1. Automated End-to-End Backend Tests
Run the pytest suite from the repository root:
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```
This suite validates:
- Company registration, JWT login, refresh token rotation, password reset token revocation, and profile updates
- Strict RBAC & multi-tenant + per-assignment isolation across Admin, Technician, and Supervisor roles
- Configurable industries (`/admin/industries`), dynamic multi-industry work categories, inspection standards, and dynamic checklists
- Standalone technical measurement readings & range validation
- Image upload (with perceptual dHash computation) & OpenCV verification (clarity, blur, low-detail relevance, SHA-256 & perceptual hash duplicate detection, before/after comparison)
- ESP32 device token authentication, ESP32-CAM snapshot uploads, sensor ingestion, explicitly labeled simulation endpoint, and out-of-range alerts
- Configurable quality scoring weights & mandatory pass condition overrides
- Supervisor rework request, technician resubmission (preserving prior round evidence while replacing flawed files), rejection validation, and final approval
- ReportLab PDF generation (with XML-safe escaping) and protected binary download
- Live database-driven Admin Dashboard KPIs and Audit Trail

## 2. Flutter Static Verification (Once Flutter SDK is Installed)
```powershell
cd mobile_app
flutter pub get
flutter analyze
flutter test
```
