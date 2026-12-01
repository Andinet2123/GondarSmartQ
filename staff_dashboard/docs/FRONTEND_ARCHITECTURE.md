# GondarSmartQ Staff Dashboard — Frontend Architecture

## 1. Directory Layout

```text
staff_dashboard/
  docs/
    API_COMPATIBILITY.md
    FRONTEND_ARCHITECTURE.md
  vite.config.ts                  # Manual Rollup chunk splitting (vendor-react, vendor-query, vendor-forms, vendor-charts)
  src/
    app/
      App.tsx                     # React.lazy route code-splitting + Suspense + RoleRoute guards
      queryClient.ts              # Shared TanStack Query client factory
    components/                   # Reusable MetricCard, DataTable, StatusBadge, PageHeader, ConfirmDialog, StatePanels, QueueStatusChart
    features/auth/                # AuthContext, authContextStore, ToastContext, toastContextStore, ProtectedRoute + RoleRoute
    layouts/DashboardLayout.tsx   # Role-filtered sidebar, mobile drawer, API health header, logout
    pages/
      LoginPage.tsx
      DashboardPage.tsx
      QueueManagementPage.tsx
      AppointmentsPage.tsx
      ProvidersPage.tsx
      ProviderSchedulesPage.tsx
      PatientsPage.tsx
      ReportsPage.tsx
      SettingsPage.tsx
      PlaceholderPages.tsx        # Re-export shim preserving backwards-compatible imports
      admin/
        AdminClinicPage.tsx       # ADMIN-only Facilities, Departments & Services management
        AdminUsersPage.tsx        # ADMIN-only System Users provisioning/reset & Staff Facility Assignments
    services/                     # apiClient, tokenStorage, authService, clinicService, queueService, appointmentService, adminService
    types/api.ts                  # OpenAPI-aligned TypeScript domain types
    utils/                        # env, error normalization, Africa/Addis_Ababa formatting, schedule overlap utilities
    test/                         # Vitest setup and route/auth/role/workflow test suite
```

## 2. Token Handling & Concurrency-Safe Refresh

Because the FastAPI backend implements **single-use refresh token rotation** (replaying an already rotated refresh token revokes all user sessions):
- `tokenStorage.ts` centralizes session persistence under `localStorage` (`gondarsmartq_staff_session_v1`) and emits change events to `AuthContext`.
- `apiClient.ts` attaches `Authorization: Bearer <accessToken>` on outgoing requests and uses a single shared `refreshPromise` mutex when `401` responses arrive concurrently, preventing parallel `/auth/refresh` calls from invalidating the token chain.
- On refresh failure, `clearStoredSession(true)` clears tokens, flushes TanStack Query caches, and notifies `/login` to display a session-expired message.

## 3. Role-Based Behavior & Route Protection

- `PATIENT`: Denied access by `LoginPage` (immediate logout + notice) and `ProtectedRoute`.
- `STAFF`: Accesses `/staff/queue`, `/staff/queue/walk-ins`, `/staff/queue/call-next`, `/staff/appointments` (confirm, atomic check-in, no-show, complete, cancel), `/staff/queue/{id}/estimate`, read-only `/providers`, and `/schedules` (for assigned facilities). Blocked from `/admin/*` by `RoleRoute`.
- `PROVIDER`: Scoped to `/providers/me/queue`, `/providers/me/appointments`, and read-only `/providers`. Blocked from `/schedules` and `/admin/*` by `RoleRoute`.
- `ADMIN`: Full operational access plus `/admin/clinic`, `/admin/users`, provider creation/reassignment/status toggles, user provisioning/password reset/deactivation, and staff facility assignments.

## 4. Performance & Build Optimization

- Route-level `React.lazy` + `Suspense` splits page bundles (`DashboardPage`, `QueueManagementPage`, `AppointmentsPage`, `ProvidersPage`, `ProviderSchedulesPage`, `AdminClinicPage`, `AdminUsersPage`, `ReportsPage`, `PatientsPage`, `SettingsPage`).
- `QueueStatusChart` is lazy-loaded inside `DashboardPage` so `vendor-charts` (Recharts + D3) only loads when rendering chart metrics.
- `authContextStore.ts`, `toastContextStore.ts`, and `queryClient.ts` separate non-component exports cleanly for Fast Refresh (`0` ESLint warnings).
