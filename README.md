# ProofOps AI – Universal Work Quality Verification Platform

> **"Don't just say the work is done — assess its quality with evidence."**

ProofOps AI is a complete, multi-industry work quality verification platform built with **Flutter (Material Design 3)**, **Python (FastAPI)**, **OpenCV + AI Vision**, **MySQL**, **ESP32 / ESP32-CAM IoT**, and **ReportLab PDF generation**.

## Key Capabilities
- **Universal Multi-Industry Engine**: Dynamically configure work categories, industries, departments, inspection standards, required photos, checklists, IoT sensors, scoring weights, and acceptance criteria—without touching source code.
- **Role-Based Access Control & Company Isolation**: Strict tenant isolation across `Admin`, `Technician`, and `Supervisor` roles with JWT authentication and refresh token rotation.
- **AI-Powered Visual Verification**: OpenCV image clarity/Laplacian blur/exposure checks, SHA-256 + perceptual dHash duplicate detection, before-and-after structural comparison, plus configurable Gemini / OpenAI-compatible Vision API integration (with clearly labeled local OpenCV heuristic mode when no external key is set).
- **Dynamic Checklists & Quality Scoring**: Supports 8 checklist field types, weighted scoring out of 100, and mandatory pass-condition overrides.
- **ESP32 & ESP32-CAM IoT Integration**: Authenticated telemetry ingestion over HTTP or MQTT, real-time threshold alerts, and historical readings.
- **Supervisor Review, Rework & PDF Reports**: Complete 10-status work order lifecycle, round-based rework history preserving prior evidence, audit trail, and downloadable ReportLab PDF quality reports.

## Project Structure
- `backend/` — FastAPI REST API, SQLAlchemy models, OpenCV/Vision verifier, scoring engine, IoT ingestion, ReportLab PDF generator, and pytest suite.
- `backend/database/mysql_schema.sql` — Complete 26-table MySQL 8.0+ relational schema.
- `frontend/` — Modular full-stack web application (`index.html`, CSS, JS, SVG charts, and standalone Node `server.js` proxy on `http://127.0.0.1:3000`, also served at `/` by FastAPI on `http://127.0.0.1:8000`).
- `mobile_app/` — Flutter Android-first Material Design 3 mobile app containing all 26 screens wired to live backend endpoints.
- `iot_firmware/` — Arduino `.ino` firmware for ESP32 sensor nodes & ESP32-CAM, plus an explicitly labeled Python simulator.
- `docs/` — Architecture, API, Database, App, ESP32, and Testing guides.

## Documentation
- [API Documentation](file:///c:/Users/hafsa/OneDrive/Desktop/new/docs/API_DOCUMENTATION.md)
- [Database Setup](file:///c:/Users/hafsa/OneDrive/Desktop/new/docs/DATABASE_SETUP.md)
- [Application Setup](file:///c:/Users/hafsa/OneDrive/Desktop/new/docs/APPLICATION_SETUP.md)
- [ESP32 Setup](file:///c:/Users/hafsa/OneDrive/Desktop/new/docs/ESP32_SETUP.md)
- [Testing Guide](file:///c:/Users/hafsa/OneDrive/Desktop/new/docs/TESTING_GUIDE.md)
