# GondarSmartQ Staff Dashboard (Phase 3.2)

React + TypeScript + Vite operations and clinic-administration portal for **GondarSmartQ** clinic staff, healthcare providers, and facility administrators.

> **Scope & Safety Notice:** This dashboard communicates strictly with the GondarSmartQ Core Backend API (`http://127.0.0.1:8001/api/v1`) and never calls `ai_service` or SMS gateways directly. Never store real credentials or JWT tokens in `.env` or source files.

---

## 1. Tech Stack & Package Versions

Installed packages (see [package.json](package.json) for exact installed versions):
- **React / React DOM:** `^19.1.0`
- **TypeScript:** `~5.8.3`
- **Vite:** `^6.3.5` + `@vitejs/plugin-react` `^4.4.1`
- **Tailwind CSS:** `^4.3.5` + `@tailwindcss/vite` `^4.3.5`
- **React Router DOM:** `^7.18.7`
- **Axios:** `^1.21.1`
- **TanStack Query:** `^5.108.4`
- **React Hook Form:** `^7.92.0` + `@hookform/resolvers` `^7.0.9`
- **Zod:** `^4.6.7`
- **Recharts:** `^3.11.2`
- **Lucide React:** `^1.84.0`
- **Testing:** `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `@testing-library/user-event`, `jsdom`

---

## 2. Implemented Portal Views & Role Access

- **Operations (`STAFF`, `PROVIDER`, `ADMIN`):**
  - `/dashboard` — Live clinic operations overview with lazy-loaded Recharts queue status distribution and same-day queue/appointment metrics
  - `/queue` — Live queue monitoring, priority filtering, call-next, walk-in registration, and AI wait-time estimation triggers
  - `/appointments` — Appointment schedule lookup, confirm, atomic check-in, no-show, complete, and cancel flows
  - `/providers` — Provider directory, facility/department filtering, details modal (with department services), and `ADMIN`-only provider onboarding/reassignment/status toggles
  - `/patients` — Honest documentation of missing backend staff patient directory/onboarding APIs (`ADMIN`-only boundary preserved)
  - `/reports` — Live same-day operational summaries alongside explicit `NOT IMPLEMENTED` banners for historical/export analytics endpoints
  - `/settings` — Profile info, API connectivity health badge, and in-app password update (`POST /auth/change-password`)
- **Scheduling (`ADMIN`, facility-assigned `STAFF`):**
  - `/schedules` & `/providers/:providerId/schedules` — Weekly recurring schedule management (`Africa/Addis_Ababa`, Monday=0..Sunday=6) with time/date range validation and active-window overlap protection
- **Clinic Administration (`ADMIN` only):**
  - `/admin/clinic` — Tabbed CRUD & soft activation/deactivation for Facilities, Departments, and Services
  - `/admin/users` — System account listing, account provisioning with one-time `temporary_password` copy modal, admin password reset, soft deactivation (revoking refresh tokens), and Staff Facility Assignments

---

## 3. Environment Setup

Copy `.env.example` to `.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8001/api/v1
```

Ensure `core_backend/.env` allows `http://localhost:5173` in `CORS_ALLOWED_ORIGINS`.

---

## 4. Running Locally (Windows PowerShell)

```powershell
# 1. Start Core Backend (port 8001)
cd C:\Projects\gondarsmartq\core_backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001

# 2. Start Staff Dashboard (port 5173)
cd C:\Projects\gondarsmartq\staff_dashboard
cmd /c "npm run dev"
```

Open `http://localhost:5173` in your browser.

---

## 5. Verification Commands

```powershell
cd C:\Projects\gondarsmartq\staff_dashboard
cmd /c "npm run typecheck"
cmd /c "npm run lint"
cmd /c "npm test"
cmd /c "npm run build"
```

---

## 6. Architecture & API Documentation

- [API Compatibility Report](docs/API_COMPATIBILITY.md)
- [Frontend Architecture Guide](docs/FRONTEND_ARCHITECTURE.md)
