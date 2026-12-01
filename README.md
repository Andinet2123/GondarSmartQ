# GondarSmartQ

**AI-Based Clinic Queue and Appointment System with Waiting-Time Prediction and SMS Fallback for Gondar Health Facilities**

> **Academic & Scope Notice:** GondarSmartQ is an academic software engineering project (University of Gondar). The Phase 1 machine-learning waiting-time model is trained on synthetic data, SMS fallback runs safely in development mock mode (`MockSmsProvider`), and all clients (`staff_dashboard/` and `patient_mobile/`) communicate exclusively with `core_backend/`. No real clinical or production patient deployments are claimed.

---

## Architecture Overview

```text
+-------------------+        HTTP/JSON + JWT        +-----------------------+
|  staff_dashboard  | ----------------------------> |     core_backend      |
|  (React + TS)     |                               |  (FastAPI + Postgres) |
+-------------------+                               +-----------+-----------+
                                                                |
+-------------------+        HTTP/JSON + JWT                    | Internal HTTP
|  patient_mobile   | ------------------------------------------+
|  (Kotlin/Compose) |                                           v
+-------------------+                               +-----------------------+
                                                    |      ai_service       |
                                                    | (FastAPI + sklearn)   |
                                                    +-----------------------+
```

- **[`ai_service/`](ai_service/README.md):** Phase 1 standalone ML training pipeline (scikit-learn) and FastAPI waiting-time prediction microservice (`/health`, `/predict`).
- **[`core_backend/`](core_backend/README.md):** Phase 2 central FastAPI backend backed by PostgreSQL 18 + Alembic (`0006_add_notifications`), Argon2id/JWT rotation auth, RBAC, clinic catalog, provider schedules, transactional appointment booking/rescheduling/cancellation, queue state & AI integration, and gateway-independent SMS outbox worker.
- **[`staff_dashboard/`](staff_dashboard/README.md):** Phase 3 React 19 + TypeScript + Vite portal for clinic staff, healthcare providers, and administrators.
- **[`patient_mobile/`](patient_mobile/README.md):** Phase 4 native Android patient app (Kotlin, Jetpack Compose, Material 3, MVVM, Hilt, Retrofit, Room, DataStore, Android Keystore AES-GCM) covering patient authentication, clinic/service browsing, and appointment booking/management in `Africa/Addis_Ababa`.

---

## Implemented Project Phases

- **Phase 1:** AI waiting-time prediction service (`ai_service/`)
- **Phase 2 (2.1–2.8):** Core Backend API, PostgreSQL schema, RBAC, scheduling, live queue, SMS fallback worker, and security hardening (`core_backend/`)
- **Phase 3 (3.1–3.2):** React & TypeScript staff operations and admin dashboard (`staff_dashboard/`)
- **Phase 4 (4.1–4.4.1):** Android patient foundation, Keystore-encrypted JWT auth & refresh rotation, clinic/service catalog browsing, and appointment booking/listing/detail/reschedule/cancel verified against Core Backend and hardware (`patient_mobile/`)

---

## Environment Configuration (No Secrets in Git)

Copy the tracked example files locally before starting services (actual `.env` and `local.properties` files are git-ignored):

- Core Backend: copy `core_backend/.env.example` to `core_backend/.env` and configure `DATABASE_URL` and a random >= 32-char `JWT_SECRET_KEY`.
- Staff Dashboard: copy `staff_dashboard/.env.example` to `staff_dashboard/.env` (`VITE_API_BASE_URL=http://127.0.0.1:8001/api/v1`).
- Patient Mobile: configure `sdk.dir` in `patient_mobile/local.properties` (and optional `GONDAR_API_BASE_URL` for physical-device dev testing; emulator defaults to `http://10.0.2.2:8001/`).

---

## Local Development Setup

### 1. AI Waiting-Time Service (`ai_service/`, port `8000`)

```powershell
cd ai_service
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Core Backend API & Worker (`core_backend/`, port `8001`)

```powershell
cd core_backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Optional SMS outbox worker (runs safely in mock mode by default):

```powershell
cd core_backend
.\.venv\Scripts\python.exe -m app.workers.notification_worker
```

### 3. Staff Web Dashboard (`staff_dashboard/`, port `5173`)

```powershell
cd staff_dashboard
npm install
npm run dev
```

### 4. Patient Mobile App (`patient_mobile/`, JDK 17 + Android SDK 35)

```powershell
cd patient_mobile
$env:JAVA_HOME = "<path-to-jdk-17>"
.\gradlew.bat :app:assembleDebug :app:testDebugUnitTest
```

See individual component READMEs for detailed API docs, Alembic/seed notes, physical-device `adb reverse` instructions, and architecture diagrams.
