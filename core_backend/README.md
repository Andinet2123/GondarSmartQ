# GondarSmartQ Core Backend API (Phases 2.1 – 2.8)

The Core Backend API manages PostgreSQL persistence, Argon2id/JWT authentication, role-based access control, clinic hierarchy, patient appointment scheduling, live queue management, internal AI waiting-time estimation, and a gateway-independent SMS notification fallback module for **GondarSmartQ** (Option A architecture: separate AI prediction microservice + central Core Backend API).

> **Security & Clinical Scope Notice:** Never store real database passwords, JWT secrets, or SMS provider credentials in source files, `.env.example`, or `README.md`. Keep actual credentials only in a git-ignored `.env` file. Patients and staff never call `ai_service` or any external SMS gateway directly; only `core_backend` communicates with `ai_service` internally and dispatches queued SMS messages via the outbox worker. For `EMERGENCY` services, ordinary advance appointment booking and AI waiting-time delays are intentionally bypassed so patients receive immediate clinical attention.

---

## 1. Implemented Backend Modules

- **Phase 2.1 (Database Foundation):** PostgreSQL 18 + SQLAlchemy 2.x + Alembic migrations + `/health` & `/api/v1/health`.
- **Phase 2.2 (Authentication & RBAC):** Argon2id password hashing, JWT access/refresh tokens with rotation & revocation (`refresh_tokens`), `PATIENT` registration, login, `/me`, and `get_current_active_user` / `require_roles`.
- **Phase 2.3 (Clinic Management):** Facilities, Departments, Services (`GENERAL`, `PEDIATRIC`, `MATERNITY`, `EMERGENCY`), `ADMIN` staff/provider management, `staff_facility_assignments` IDOR scoping, and interactive one-time admin bootstrap CLI (`python -m app.cli.bootstrap_admin`).
- **Phase 2.4 (Appointment Management):** Provider weekly schedules (`provider_schedules`), open slot availability (`GET /api/v1/availability`), transactional appointment booking (`appointments`) with overlap & concurrent-slot protection, lifecycle transitions, cancellation, rescheduling, and audit trail (`appointment_audit_logs`).
- **Phase 2.5 (Live Queue & Internal AI Integration):** Atomic daily queue numbering (`queue_counters`), appointment check-in & walk-in registration (`queue_tickets`), queue audit events (`queue_events`), emergency escalation rules, dynamic queue position polling (`/api/v1/queue/my/position`), and async HTTPX integration with `ai_service` (`/api/v1/queue/my/estimate`, `/api/v1/staff/queue/{ticket_id}/estimate`).
- **Phase 2.6 (Gateway-Independent SMS Notification Fallback):** Durable transactional outbox (`notifications`), patient SMS consent/opt-out & quiet-hours preferences (`notification_preferences`), Ethiopian mobile validation (`+2519...` / `+2517...`), pluggable `SmsProvider` interface (`MockSmsProvider` + isolated `FutureEthiopianSmsAdapter`), polling worker (`app.workers.notification_worker`), and patient/staff/admin notification endpoints (`/api/v1/notifications/my`, `/api/v1/notifications/my/preferences`, `/api/v1/admin/notifications`).
- **Phase 2.8 (Pre-Frontend Security Hardening):** Explicit CORS middleware (`CORS_ALLOWED_ORIGINS` defaulting to React Vite `http://localhost:5173`), unified front-desk staff appointment check-in issuing `QueueTicket` + `QUEUE_CHECKED_IN` SMS atomically, authentication rate limiting (`login`, `register`, `refresh`), defensive security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store`), aligned SMS default consent rules, and refresh-token revocation on deactivation/password rotation.

## 2. Real-Time Update Mechanism & AI Integration Rules

- **Queue Updates:** Clients retrieve up-to-date queue state and dynamic `queue_position` / `queue_ahead` values by polling `/api/v1/queue/my/position`, `/api/v1/queue/my`, `/api/v1/staff/queue`, and `/api/v1/providers/me/queue`.
- **AI Feature Calculation:** `core_backend` computes all 7 features (`queue_ahead`, `active_providers`, `average_consultation_minutes`, `service_type`, `hour_of_day` and `day_of_week` in `Africa/Addis_Ababa`, `new_arrivals_last_30min`) strictly from PostgreSQL state.
- **Graceful Fallback:** If `ai_service` is unreachable or times out (`AI_SERVICE_TIMEOUT_SECONDS`), queue check-in and operational transitions continue normally and estimate endpoints return `prediction_status="ai_unavailable"` with `estimated_wait_minutes=null`.
- **Emergency Safety:** `EMERGENCY` tickets trigger immediate escalation events and return `prediction_status="excluded_emergency"` without invoking ordinary AI wait estimates.

## 3. Timezone & Date/Time Convention (`Africa/Addis_Ababa`)

- **Business Timezone:** `Africa/Addis_Ababa` (`UTC+03:00`).
- **Storage:** All timestamps are persisted in UTC (`DateTime(timezone=True)`).
- **API Input Format:** Appointment booking and rescheduling require **explicit timezone-aware ISO-8601 datetimes** (for example `2026-12-01T09:00:00+03:00` or `2026-12-01T06:00:00Z`). Naive datetimes without a timezone offset are rejected (`HTTP 422`).

## 4. Running Services, Migrations & Tests

```powershell
# Terminal 1 — Phase 1 AI Waiting-Time Service (port 8000)
cd C:\Projects\gondarsmartq\ai_service
.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Core Backend API (port 8001, Swagger: http://127.0.0.1:8001/docs)
cd C:\Projects\gondarsmartq\core_backend
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload

# Automated tests
.venv\Scripts\python.exe -m pytest -v

# Terminal 3 — Phase 2.6 SMS Outbox Polling Worker (runs in mock mode by default)
cd C:\Projects\gondarsmartq\core_backend
.venv\Scripts\python.exe -m app.workers.notification_worker

# Single worker batch pass (useful for verification and cron triggers)
.venv\Scripts\python.exe -m app.workers.notification_worker --once
```

---

## 5. SMS Notification Architecture & Mock Mode (Phase 2.6)

- **Gateway-Independent Provider Interface:** `app/services/notifications/base.py` defines `SmsProvider` and `SmsSendResult`. Business logic never couples to an external HTTP gateway.
- **Safe Default Mock Mode:** Development defaults to `SMS_PROVIDER=mock`, `SMS_ENABLED=true`, and `SMS_MOCK_MODE=true`. `MockSmsProvider` validates recipients, masks phone numbers in logs (`+2519****344`), and records `SUBMITTED` status with a `mock-...` provider reference without making real network calls. **Note:** Automated and live verification tested the `MockSmsProvider` pipeline; real external Ethiopian SMS delivery remains intentionally unconfigured pending official gateway documentation and credentials.
- **Transactional Outbox & Worker:** Appointment and queue actions write `Notification` rows atomically within the same PostgreSQL transaction (`idempotency_key` unique constraint) and **never** invoke an SMS gateway inside a DB transaction. The polling worker claims due rows using PostgreSQL `FOR UPDATE SKIP LOCKED`, recovers stale `PROCESSING` locks after `SMS_WORKER_STALE_SECONDS`, retries temporary failures with exponential backoff up to `SMS_MAX_RETRIES`, and marks permanent rejections as `FAILED`.
- **Supported Event Lifecycle:** `APPOINTMENT_BOOKED`, `APPOINTMENT_CONFIRMED`, `APPOINTMENT_CANCELLED`, `APPOINTMENT_RESCHEDULED`, `QUEUE_CHECKED_IN`, `QUEUE_APPROACHING` (triggered once per ticket when queue advances into `0 <= queue_ahead <= SMS_NEAR_TURN_THRESHOLD`, never on read polling), and `QUEUE_CALLED`.
- **Recipient Validation, Consent & Quiet Hours:** Only Ethiopian mobile numbers (`+2519...` / `+2517...`) are accepted for SMS (`058...`/`011...` landlines fail safely in the outbox without blocking appointments or check-ins). Patients manage opt-in/opt-out and optional quiet hours via `GET/PUT /api/v1/notifications/my/preferences`. Urgent `QUEUE_CALLED` notifications bypass quiet hours unless the patient has opted out.
- **Environment Variables:** Configure `SMS_PROVIDER`, `SMS_ENABLED`, `SMS_MOCK_MODE`, `SMS_API_BASE_URL`, `SMS_API_KEY`, `SMS_SENDER_ID`, `SMS_TIMEOUT_SECONDS`, `SMS_MAX_RETRIES`, `SMS_NEAR_TURN_THRESHOLD`, `SMS_QUIET_HOURS_ENABLED`, `SMS_QUIET_HOURS_START`, `SMS_QUIET_HOURS_END`, `SMS_WORKER_POLL_SECONDS`, and `SMS_WORKER_STALE_SECONDS` in `.env` (keep real provider secrets out of `.env.example` and Git).
- **Adding a Real Ethiopian SMS Provider Later:** Implement `SmsProvider` in `app/services/notifications/future_http_provider.py` (or a new adapter class registered in `provider_factory.py`) using official provider API docs, supply credentials in `.env`, set `SMS_MOCK_MODE=false`, and verify against the provider sandbox before production rollout.
- **Consent Consistency Note:** Both missing preference records and newly created default `NotificationPreference` rows allow essential operational SMS (`APPOINTMENT_*`, `QUEUE_CHECKED_IN`, `QUEUE_CALLED`) unless opted out, and suppress informational `QUEUE_APPROACHING` alerts until the patient opts in (`sms_opted_in=true` or `allow_informational_sms=true`).
- **Known Limitations:** SMS `SUBMITTED` means accepted for mock/queued submission and not carrier-confirmed `DELIVERED` until gateway delivery webhooks are added; templates currently ship in English (`en`) with localization structure ready for Amharic (`am`).

---

## 6. CORS, Rate Limiting, Security Headers & Pre-Frontend Hardening (Phase 2.8)

- **CORS Configuration (`CORS_ALLOWED_ORIGINS`):** Configured via comma-separated origins in `.env` (`http://localhost:5173,http://127.0.0.1:5173` for the Phase 3 React Vite development server). Wildcard `*` is rejected whenever credentials are enabled; configure explicit production origins before deployment.
- **Unified Staff Check-In Workflow:** `PATCH /api/v1/staff/appointments/{appointment_id}/check-in` authorizes facility staff, delegates to `queue_service.staff_check_in_appointment`, atomically updates `Appointment` to `CHECKED_IN`, issues exactly one `QueueTicket`, records `AppointmentAuditLog` + `QueueEvent`, and enqueues `QUEUE_CHECKED_IN` SMS.
- **Authentication Rate Limiting & Trusted Proxy IP:** `POST /api/v1/auth/login`, `POST /api/v1/auth/register`, and `POST /api/v1/auth/refresh` enforce sliding-window limits configured via `AUTH_RATE_LIMIT_ENABLED`, `AUTH_RATE_LIMIT_WINDOW_SECONDS`, `AUTH_LOGIN_RATE_LIMIT`, `AUTH_REGISTER_RATE_LIMIT`, and `AUTH_REFRESH_RATE_LIMIT` (`HTTP 429` + `Retry-After`). Login rate limits are keyed per `(client_ip, hashed_identifier)` plus a higher per-IP ceiling so users behind a shared clinic NAT do not block one another. Forwarded IP headers (`X-Forwarded-For`) are ignored unless `TRUST_PROXY_HEADERS=true` **and** the peer IP is in `TRUSTED_PROXY_IPS`. **Deployment Limitation:** The built-in limiter is in-memory per process; multi-worker production deployments should back rate limiting with a shared Redis store or reverse-proxy ingress rules.
- **Security Response Headers:** All responses include `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`; `/api/v1/auth/`, `/api/v1/users/`, `/api/v1/notifications/`, and `/api/v1/admin/` also emit `Cache-Control: no-store`.
- **Account Provisioning, Deactivation & Password Rotation:** Deactivating a user (`PATCH /api/v1/admin/users/{id}/status`), resetting via `POST /api/v1/admin/users/{id}/reset-password`, or changing password via `POST /api/v1/auth/change-password` revokes all active `RefreshToken` rows immediately (`get_current_active_user` also blocks inactive access tokens). When `ADMIN` omits `password` on `POST /api/v1/admin/users`, a one-time `temporary_password` is returned once over `no-store` so staff can sign in and rotate it immediately.
