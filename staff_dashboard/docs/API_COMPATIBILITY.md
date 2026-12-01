# GondarSmartQ Core Backend — Phase 3.1 Frontend API Compatibility Report

**Source of Truth:** Audited directly against `core_backend/app/main.py`, `core_backend/app/api/v1/`, `core_backend/app/schemas/`, `core_backend/app/core/dependencies.py`, and live `app.openapi()` (`OpenAPI 3.1.0`, **80 registered paths**).

---

## 1. Authentication & Session Endpoints

| Method | Path | Role / Auth | Request Schema | Response Schema | Notes |
|---|---|---|---|---|---|
| `POST` | `/api/v1/auth/login` | Public (rate-limited) | `LoginRequest` (`identifier`, `password`) | `TokenPairResponse` (`access_token`, `refresh_token`, `token_type`, `expires_in`, `user`) | Staff portal rejects `PATIENT` role client-side and calls `/logout`. |
| `POST` | `/api/v1/auth/refresh` | Public + refresh JWT (rate-limited) | `RefreshRequest` (`refresh_token`) | `TokenPairResponse` | Single-use rotation; replaying a rotated token revokes all user refresh tokens. |
| `POST` | `/api/v1/auth/logout` | Public + refresh JWT | `LogoutRequest` (`refresh_token`) | `MessageResponse` | Revokes refresh token in DB. |
| `GET` | `/api/v1/auth/me` | Authenticated active user | — | `UserResponse` | Validates `is_active` against PostgreSQL. |
| `POST` | `/api/v1/auth/change-password` | Authenticated active user | `ChangePasswordRequest` | `MessageResponse` | Verifies current password and revokes active refresh tokens. |
| `POST` | `/api/v1/auth/register` | Public (rate-limited) | `RegisterRequest` | `UserResponse` | **Not used in staff portal** (forces `PATIENT` role). |
| — | Public forgot-password / reset | **NOT IMPLEMENTED** | — | — | Only authenticated `/auth/change-password` and `ADMIN` `/admin/users/{user_id}/reset-password` exist. |

---

## 2. Health & Clinic Hierarchy Endpoints

| Method | Path | Roles | Query Parameters | Response Schema |
|---|---|---|---|---|
| `GET` | `/health` & `/api/v1/health` | Public | — | `HealthResponse` (`status`, `service`, `version`, `environment`, `database`) |
| `GET` | `/api/v1/facilities` | Any active user (`STAFF` scoped to assigned facilities) | `skip`, `limit`, `search`, `is_active` | `PaginatedResponse<FacilityResponse>` |
| `POST` / `PUT` / `PATCH` | `/api/v1/facilities...` | `ADMIN` only | — | `FacilityResponse` |
| `GET` | `/api/v1/departments` | Any active user (facility-scoped) | `skip`, `limit`, `facility_id`, `search`, `is_active` | `PaginatedResponse<DepartmentResponse>` |
| `POST` / `PUT` / `PATCH` | `/api/v1/departments...` | `ADMIN` only | — | `DepartmentResponse` |
| `GET` | `/api/v1/services` | Any active user (facility/dept-scoped) | `skip`, `limit`, `department_id`, `facility_id`, `service_type`, `search`, `is_active` | `PaginatedResponse<ServiceResponse>` |
| `POST` / `PUT` / `PATCH` | `/api/v1/services...` | `ADMIN` only | — | `ServiceResponse` |

---

## 3. Queue Management Endpoints

| Method | Path | Roles | Body / Query | Response Schema |
|---|---|---|---|---|
| `GET` | `/api/v1/staff/queue` | `STAFF`, `ADMIN` | `skip`, `limit`, `facility_id`, `department_id`, `service_id`, `provider_id`, `date`, `status`, `ticket_number` | `PaginatedResponse<StaffQueueTicketResponse>` |
| `GET` | `/api/v1/staff/queue/{ticket_id}` | `STAFF`, `ADMIN` | — | `StaffQueueTicketResponse` |
| `POST` | `/api/v1/staff/queue/walk-ins` | `STAFF` only | `WalkInCreateRequest` (`patient_phone`, `facility_id`, `department_id`, `service_id`, `provider_id?`, `priority: NORMAL\|PRIORITY`, `notes?`) | `StaffQueueTicketResponse` |
| `POST` | `/api/v1/staff/queue/call-next` | `STAFF` only | `CallNextRequest` | `StaffQueueTicketResponse` |
| `POST` | `/api/v1/staff/queue/{ticket_id}/call` | `STAFF`, `ADMIN` | `QueueActionReasonRequest` | `StaffQueueTicketResponse` |
| `POST` | `/api/v1/staff/queue/{ticket_id}/start` | `STAFF`, `ADMIN` | `QueueActionReasonRequest` | `StaffQueueTicketResponse` |
| `POST` | `/api/v1/staff/queue/{ticket_id}/complete` | `STAFF`, `ADMIN` | `QueueActionReasonRequest` | `StaffQueueTicketResponse` |
| `POST` | `/api/v1/staff/queue/{ticket_id}/skip` | `STAFF`, `ADMIN` | `QueueActionReasonRequest` | `StaffQueueTicketResponse` |
| `POST` | `/api/v1/staff/queue/{ticket_id}/requeue` | `STAFF`, `ADMIN` | `QueueActionReasonRequest` | `StaffQueueTicketResponse` |
| `POST` | `/api/v1/staff/queue/{ticket_id}/cancel` | `STAFF`, `ADMIN` | `QueueActionReasonRequest` | `StaffQueueTicketResponse` |
| `GET` | `/api/v1/staff/queue/{ticket_id}/estimate` | `STAFF`, `ADMIN` | — | `WaitingTimeEstimateResponse` (experimental / excludes `EMERGENCY`) |
| `GET` | `/api/v1/staff/queue/{ticket_id}/history` | `STAFF`, `ADMIN` | — | `QueueEventResponse[]` |
| `GET` | `/api/v1/providers/me/queue` | `PROVIDER` only | `skip`, `limit`, `date`, `status` | `PaginatedResponse<StaffQueueTicketResponse>` |
| `POST` | `/api/v1/providers/me/queue/call-next` | `PROVIDER` only | — | `StaffQueueTicketResponse` |
| `POST` | `/api/v1/providers/me/queue/{ticket_id}/{call\|start\|complete}` | `PROVIDER` only | `QueueActionReasonRequest` | `StaffQueueTicketResponse` |
| WebSockets / SSE | Real-time push stream | **NOT IMPLEMENTED** | — | Uses polling (`QueuePositionResponse.update_mechanism = "polling"`). |

---

## 4. Appointment Management Endpoints

| Method | Path | Roles | Body / Query | Response Schema |
|---|---|---|---|---|
| `GET` | `/api/v1/staff/appointments` | `STAFF` only | `skip`, `limit`, `reference_number`, `date`, `department_id`, `service_id`, `provider_id`, `status` | `PaginatedResponse<AppointmentResponse>` |
| `GET` | `/api/v1/staff/appointments/{id}` | `STAFF` only | — | `AppointmentResponse` |
| `PATCH` | `/api/v1/staff/appointments/{id}/confirm` | `STAFF` only | — | `AppointmentResponse` |
| `PATCH` | `/api/v1/staff/appointments/{id}/check-in` | `STAFF` only | — | `AppointmentResponse` (atomically issues `QueueTicket` & `QUEUE_CHECKED_IN` SMS) |
| `PATCH` | `/api/v1/staff/appointments/{id}/complete` | `STAFF` only | — | `AppointmentResponse` |
| `PATCH` | `/api/v1/staff/appointments/{id}/no-show` | `STAFF` only | — | `AppointmentResponse` |
| `POST` | `/api/v1/staff/appointments/{id}/cancel` | `STAFF` only | `AppointmentCancelRequest` (`cancellation_reason`, min 3 chars) | `AppointmentResponse` |
| `POST` | `/api/v1/staff/appointments/{id}/reschedule` | `STAFF` only | `AppointmentRescheduleRequest` (`provider_id?`, `scheduled_at` ISO-8601 tz-aware, `reason?`) | `AppointmentResponse` |
| `GET` / `PATCH` | `/api/v1/providers/me/appointments...` | `PROVIDER` only | `skip`, `limit`, `date`, `status` | `PaginatedResponse<AppointmentResponse>` / `AppointmentResponse` (`/complete`) |
| `GET` / `POST` | `/api/v1/admin/appointments...` | `ADMIN` only | Filters + `cancel` / `reschedule` | `PaginatedResponse<AppointmentResponse>` / `AppointmentResponse` |

---

## 5. Providers, Schedules, Patients, Reports & Admin Endpoints

- **Providers & Availability:**
  - `GET /api/v1/providers` (`ADMIN`, `STAFF`, `PROVIDER`; `PATIENT` → `403`)
  - `GET /api/v1/providers/{provider_id}` & `/api/v1/providers/{provider_id}/availability`
  - `GET/POST /api/v1/admin/providers/{provider_id}/schedules`, `PUT/PATCH .../schedules/{schedule_id}` (`ADMIN` or facility `STAFF`)
  - `POST /api/v1/admin/providers`, `PATCH .../department`, `PATCH .../status` (`ADMIN` only)
- **Admin User, Staff Assignment & Notification Audit:**
  - `GET/POST /api/v1/admin/users`, `GET /api/v1/admin/users/{id}`, `PATCH .../status`, `POST .../reset-password` (`ADMIN` only)
  - `GET/POST/PATCH /api/v1/admin/staff-assignments...` (`ADMIN` only)
  - `GET /api/v1/admin/notifications`, `GET /api/v1/admin/notifications/{id}` (`ADMIN` all; `STAFF` assigned facilities)
- **Unavailable / NOT IMPLEMENTED Features:**
  - **Staff Patient Directory / Search / Front-Desk Onboarding:** `NOT IMPLEMENTED` (`GET /api/v1/admin/users` is `ADMIN` only). `STAFF` looks up patients via appointment `reference_number` or registers walk-ins for existing patient phone numbers.
  - **Historical Reports & Analytics:** `NOT IMPLEMENTED` (no `/api/v1/reports/*` endpoints exist; dashboard KPIs are aggregated strictly from today's live `/staff/queue` and `/appointments` responses).
  - **Push Stream (WebSockets/SSE):** `NOT IMPLEMENTED` (polling used instead).
