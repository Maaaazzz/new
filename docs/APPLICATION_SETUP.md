# ProofOps AI – Application Setup & Execution Guide

## 1. Backend Setup (Python / FastAPI)
1. Open a terminal in `backend/`:
   ```powershell
   cd backend
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and configure:
   - `DATABASE_URL` (MySQL 8.0+ connection string)
   - `JWT_SECRET_KEY` (a strong 32+ character random secret)
   - Optional AI Vision API credentials:
     - `AI_VISION_PROVIDER=gemini` (or `openai_compatible`, or `none` for local OpenCV heuristic mode)
     - `AI_VISION_API_KEY=<your_api_key>`
     - `AI_VISION_MODEL=gemini-2.5-flash`
3. Start the backend API server:
   ```powershell
   .venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
4. Verify API health at `http://127.0.0.1:8000/health` and Swagger docs at `http://127.0.0.1:8000/docs`.

## 2. Full-Stack Web Frontend Setup (`frontend/`)
1. Start the standalone Node frontend server (requires Node.js 18+; no npm install needed):
   ```powershell
   cd frontend
   node server.js
   ```
   Or launch both Backend (`:8000`) and Frontend (`:3000`) together from the root directory:
   ```powershell
   .\start_server.ps1
   ```
2. Open `http://127.0.0.1:3000` in your browser (`frontend/server.js` serves the UI and proxies `/api/*` and `/health` to the FastAPI backend).

## 3. Frontend Setup (Flutter Android-First Mobile App)
1. Install the Flutter SDK (3.24+ / Dart 3.3+) and Android Studio / Android SDK.
2. Navigate to `mobile_app/` and fetch dependencies:
   ```powershell
   cd mobile_app
   flutter pub get
   ```
3. Run on an Android emulator or physical Android device:
   ```powershell
   flutter run
   ```
4. If running on a physical Android device over Wi-Fi, open **Settings** (gear icon on Login screen) and set the Backend Base URL to `http://<YOUR_PC_LAN_IP>:8000`. On the Android Emulator, the default `http://10.0.2.2:8000` maps directly to `localhost:8000`.
