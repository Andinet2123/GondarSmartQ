# GondarSmartQ Android — Core Backend API Integration Plan

**Verified Source:** Audited against `C:\Projects\gondarsmartq\core_backend` OpenAPI 3.1.0 specification (**80 registered endpoints**).  
**Important Rule:** The Android app communicates exclusively with `core_backend` (`/api/v1/...`) and never connects directly to `ai_service` or any SMS gateway.

---

## 1. Phase 4.1 Active Verification Surface

| Endpoint | Purpose in Phase 4.1 | Retrofit Contract |
|---|---|---|
| `GET /api/v1/health` | Verifies live Core Backend + PostgreSQL 18.7 reachability from `HomeScreen` | `HealthApiService.getHealth()` |

All other DTOs and Retrofit interfaces (`AuthApiService`, `ClinicApiService`, `AppointmentApiService`, `QueueApiService`, `NotificationApiService`) are defined in `data/models/` and `core/network/BackendApiServices.kt` strictly matching `core_backend` OpenAPI schemas, with execution intentionally deferred to Phases 4.2–4.4.

---

## 2. Phase 4.2 — Patient Authentication & Session Lifecycle

| Endpoint | Request / Response Schema | Client Integration Behavior |
|---|---|---|
| `POST /api/v1/auth/register` | `RegisterRequest` (`full_name`, `phone_number`, `email?`, `password`, `password_confirm`) → `UserResponse` (`201`) | Normalize Ethiopian mobile phone numbers (`+251...`), enforce 8+ char password & match; navigate user to sign-in upon creation. |
| `POST /api/v1/auth/login` | `LoginRequest` (`identifier`, `password`) → `TokenPairResponse` | Verify `user.role == PATIENT` (or handle cleanly); encrypt & save `access_token` + `refresh_token` in `KeystoreEncryptedTokenStorage`. Never persist plaintext passwords. |
| `POST /api/v1/auth/refresh` | `RefreshRequest` (`refresh_token`) → `TokenPairResponse` | Implement synchronized mutex refresh inside `TokenAuthenticator` so concurrent `401` responses share one rotation call (preventing single-use refresh replay revocation). |
| `GET /api/v1/auth/me` | Bearer JWT → `UserResponse` | Hydrate patient profile on startup and `ProfileScreen`. |
| `POST /api/v1/auth/change-password` | `ChangePasswordRequest` → `MessageResponse` | Invalidate/refresh tokens cleanly after password change. |
| `POST /api/v1/auth/logout` | `LogoutRequest` (`refresh_token`) → `MessageResponse` | Revoke server refresh token and wipe `TokenStorage` + Room caches. |

---

## 3. Phase 4.3 — Clinic Discovery, Appointments & Live Queue

- **Clinic Browsing (`ClinicApiService`):**
  - `GET /api/v1/facilities`, `GET /api/v1/departments`, `GET /api/v1/services`, `GET /api/v1/providers`
  - `GET /api/v1/providers/{provider_id}/availability?date=YYYY-MM-DD` (slots displayed in `Africa/Addis_Ababa`)
- **Appointments (`AppointmentApiService`):**
  - `POST /api/v1/appointments` (`AppointmentCreateRequest` → `AppointmentResponse`)
  - `GET /api/v1/appointments/my`, `GET /api/v1/appointments/{id}`
  - `POST /api/v1/appointments/{id}/cancel` (`cancellation_reason`), `POST /api/v1/appointments/{id}/reschedule`
- **Queue Check-In & Tracking (`QueueApiService`):**
  - `POST /api/v1/queue/check-in` (`appointment_id` → `PatientQueueTicketResponse`)
  - `GET /api/v1/queue/my`, `GET /api/v1/queue/my/position` (polling interval driven by backend guidance; note WebSockets/SSE are not implemented on backend)

---

## 4. Phase 4.4 — AI Waiting-Time & SMS Notification Fallback

- **AI Waiting-Time Prediction (`QueueApiService`):**
  - `GET /api/v1/queue/my/estimate` → `WaitingTimeEstimateResponse` (always display `disclaimer` and handle null `estimated_wait_minutes` / `emergency_guidance` gracefully for non-predictable or escalated states).
- **SMS Fallback Notifications & Consent (`NotificationApiService`):**
  - `GET /api/v1/notifications/my` → patient notification delivery statuses (`PENDING`, `SUBMITTED`, `DELIVERED`, `FAILED`, `SUPPRESSED`)
  - `GET` & `PUT /api/v1/notifications/my/preferences` → manage `sms_opted_in`, `sms_opted_out`, essential vs. informational SMS, and `quiet_hours_enabled`.
- **Offline & Background Prep:** Wire `FacilityCacheDao`, `QueueSnapshotDao`, and `QueueSyncWorkerPlaceholder` cleanly to preserve last-known clinic/queue context in low-connectivity clinic zones.

---

## 5. Known Phase 4.1 Limitations

- `LoginScreen`, `RegisterScreen`, and all 7 module screens on `HomeScreen` are foundation UIs / honest placeholders; live patient authentication and booking workflows are deferred to Phases 4.2–4.4.
- `TokenAuthenticator` returns `null` intentionally until `/auth/refresh` rotation is integrated in Phase 4.2.
- `gradle-wrapper.jar`, Android SDK (`compileSdk = 35`), and JDK 17/21 must be present on the developer workstation to execute Gradle compilation and tests locally.
