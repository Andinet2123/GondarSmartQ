import { Link, Navigate, Outlet, useLocation } from 'react-router-dom'
import { LogOut } from 'lucide-react'
import { useAuth } from './authContextStore'
import { LoadingSkeleton, UnauthorizedState } from '../../components/StatePanels'
import type { StaffDashboardRole } from '../../types/api'

export function ProtectedRoute() {
  const { isInitializing, isAuthenticated, isStaffAuthorized, user, logout } = useAuth()
  const location = useLocation()

  if (isInitializing) {
    return (
      <div className="mx-auto max-w-4xl p-6">
        <LoadingSkeleton rows={6} />
      </div>
    )
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace state={{ from: location }} />
  }

  if (!isStaffAuthorized) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 p-4">
        <UnauthorizedState
          title="Staff Operations Access Required"
          message={`Your account (${user.full_name}) holds the PATIENT role. The GondarSmartQ Staff Dashboard is restricted to STAFF, PROVIDER, and ADMIN accounts. Patients should use the GondarSmartQ patient application.`}
          action={
            <button
              type="button"
              onClick={() => void logout()}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
            >
              <LogOut className="h-4 w-4" />
              Sign out &amp; switch account
            </button>
          }
        />
      </div>
    )
  }

  return <Outlet />
}

export function RoleRoute({
  allowedRoles,
}: {
  allowedRoles: StaffDashboardRole[]
}) {
  const { user } = useAuth()
  if (!user || user.role === 'PATIENT' || !allowedRoles.includes(user.role)) {
    return (
      <div className="py-10">
        <UnauthorizedState
          title="Insufficient Role Permissions"
          message={`This administrative view requires one of: ${allowedRoles.join(', ')}. Your current role is ${user?.role ?? 'UNKNOWN'}.`}
          action={
            <Link
              to="/dashboard"
              className="inline-flex items-center rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
            >
              Return to Dashboard
            </Link>
          }
        />
      </div>
    )
  }
  return <Outlet />
}
