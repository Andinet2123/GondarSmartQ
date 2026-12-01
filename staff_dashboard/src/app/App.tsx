import { Suspense, lazy } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { createAppQueryClient } from './queryClient'
import { AuthProvider } from '../features/auth/AuthContext'
import { ToastProvider } from '../features/auth/ToastContext'
import { ProtectedRoute, RoleRoute } from '../features/auth/ProtectedRoute'
import { DashboardLayout } from '../layouts/DashboardLayout'
import { LoadingSkeleton } from '../components/StatePanels'

const LoginPage = lazy(() =>
  import('../pages/LoginPage').then((m) => ({ default: m.LoginPage })),
)
const DashboardPage = lazy(() =>
  import('../pages/DashboardPage').then((m) => ({ default: m.DashboardPage })),
)
const QueueManagementPage = lazy(() =>
  import('../pages/QueueManagementPage').then((m) => ({
    default: m.QueueManagementPage,
  })),
)
const AppointmentsPage = lazy(() =>
  import('../pages/AppointmentsPage').then((m) => ({ default: m.AppointmentsPage })),
)
const ProvidersPage = lazy(() =>
  import('../pages/ProvidersPage').then((m) => ({ default: m.ProvidersPage })),
)
const ProviderSchedulesPage = lazy(() =>
  import('../pages/ProviderSchedulesPage').then((m) => ({
    default: m.ProviderSchedulesPage,
  })),
)
const PatientsPage = lazy(() =>
  import('../pages/PatientsPage').then((m) => ({ default: m.PatientsPage })),
)
const ReportsPage = lazy(() =>
  import('../pages/ReportsPage').then((m) => ({ default: m.ReportsPage })),
)
const SettingsPage = lazy(() =>
  import('../pages/SettingsPage').then((m) => ({ default: m.SettingsPage })),
)
const AdminClinicPage = lazy(() =>
  import('../pages/admin/AdminClinicPage').then((m) => ({
    default: m.AdminClinicPage,
  })),
)
const AdminUsersPage = lazy(() =>
  import('../pages/admin/AdminUsersPage').then((m) => ({
    default: m.AdminUsersPage,
  })),
)

const defaultQueryClient = createAppQueryClient()

function RouteFallback() {
  return (
    <div className="mx-auto max-w-6xl p-4 sm:p-6">
      <LoadingSkeleton rows={6} />
    </div>
  )
}

export function AppRoutes() {
  return (
    <Suspense fallback={<RouteFallback />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<DashboardLayout />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/queue" element={<QueueManagementPage />} />
            <Route path="/appointments" element={<AppointmentsPage />} />
            <Route path="/providers" element={<ProvidersPage />} />
            <Route element={<RoleRoute allowedRoles={['ADMIN', 'STAFF']} />}>
              <Route path="/schedules" element={<ProviderSchedulesPage />} />
              <Route
                path="/providers/:providerId/schedules"
                element={<ProviderSchedulesPage />}
              />
            </Route>
            <Route element={<RoleRoute allowedRoles={['ADMIN']} />}>
              <Route path="/admin/clinic" element={<AdminClinicPage />} />
              <Route path="/admin/users" element={<AdminUsersPage />} />
            </Route>
            <Route path="/patients" element={<PatientsPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Route>
        </Route>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </Suspense>
  )
}

export function App() {
  return (
    <QueryClientProvider client={defaultQueryClient}>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </QueryClientProvider>
  )
}

export default App
