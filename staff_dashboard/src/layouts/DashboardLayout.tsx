import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  BarChart3,
  Building2,
  CalendarClock,
  CalendarDays,
  LayoutDashboard,
  ListOrdered,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  Stethoscope,
  Users,
  X,
} from 'lucide-react'
import { useAuth } from '../features/auth/authContextStore'
import { clinicService } from '../services/clinicService'
import { RoleBadge } from '../components/StatusBadge'
import type { StaffDashboardRole } from '../types/api'

interface NavEntry {
  to: string
  label: string
  icon: typeof LayoutDashboard
  roles: StaffDashboardRole[]
}

const OPERATIONS_NAV: NavEntry[] = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, roles: ['STAFF', 'PROVIDER', 'ADMIN'] },
  { to: '/queue', label: 'Queue Management', icon: ListOrdered, roles: ['STAFF', 'PROVIDER', 'ADMIN'] },
  { to: '/appointments', label: 'Appointments', icon: CalendarClock, roles: ['STAFF', 'PROVIDER', 'ADMIN'] },
  { to: '/providers', label: 'Providers', icon: Stethoscope, roles: ['STAFF', 'PROVIDER', 'ADMIN'] },
  { to: '/schedules', label: 'Schedules', icon: CalendarDays, roles: ['STAFF', 'ADMIN'] },
  { to: '/patients', label: 'Patients', icon: Users, roles: ['STAFF', 'PROVIDER', 'ADMIN'] },
  { to: '/reports', label: 'Reports', icon: BarChart3, roles: ['STAFF', 'PROVIDER', 'ADMIN'] },
]

const ADMIN_NAV: NavEntry[] = [
  { to: '/admin/clinic', label: 'Clinic Administration', icon: Building2, roles: ['ADMIN'] },
  { to: '/admin/users', label: 'Users & Assignments', icon: ShieldCheck, roles: ['ADMIN'] },
]

export function DashboardLayout() {
  const { user, logout } = useAuth()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const role: StaffDashboardRole =
    user && user.role !== 'PATIENT' ? user.role : 'STAFF'

  const healthQuery = useQuery({
    queryKey: ['system-health'],
    queryFn: () => clinicService.getHealth(),
    refetchInterval: 30000,
    retry: 1,
  })

  const healthOk = healthQuery.data?.status === 'ok'

  const renderLinks = (items: NavEntry[]) =>
    items
      .filter((item) => item.roles.includes(role))
      .map((item) => {
        const Icon = item.icon
        return (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={() => setMobileMenuOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-emerald-900 text-white'
                  : 'text-slate-300 hover:bg-slate-800 hover:text-white'
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{item.label}</span>
          </NavLink>
        )
      })

  const navContent = (
    <nav aria-label="Main navigation" className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
      <div>
        <p className="px-3 pb-1.5 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
          Operations
        </p>
        <div className="space-y-1">{renderLinks(OPERATIONS_NAV)}</div>
      </div>

      {role === 'ADMIN' && (
        <div>
          <p className="px-3 pb-1.5 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
            Administration
          </p>
          <div className="space-y-1">{renderLinks(ADMIN_NAV)}</div>
        </div>
      )}

      <div>
        <p className="px-3 pb-1.5 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
          Account
        </p>
        <div className="space-y-1">
          {renderLinks([
            {
              to: '/settings',
              label: 'Settings',
              icon: Settings,
              roles: ['STAFF', 'PROVIDER', 'ADMIN'],
            },
          ])}
        </div>
      </div>
    </nav>
  )

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col bg-slate-900 text-white lg:flex">
        <div className="flex h-16 items-center gap-2.5 border-b border-slate-800 px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-700 font-bold text-white">
            GQ
          </div>
          <div>
            <p className="text-sm font-bold leading-none text-white">GondarSmartQ</p>
            <p className="mt-0.5 text-[11px] text-slate-400">Clinic Operations</p>
          </div>
        </div>
        {navContent}
        <div className="border-t border-slate-800 p-4 text-xs text-slate-400">
          <p className="font-medium text-slate-300">Africa/Addis_Ababa</p>
          <p className="mt-0.5">Core Backend: :8001</p>
        </div>
      </aside>

      {/* Mobile Slide-Over Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/60"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-50 flex w-64 flex-col bg-slate-900 text-white">
            <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
              <span className="text-sm font-bold text-white">GondarSmartQ</span>
              <button
                type="button"
                aria-label="Close navigation menu"
                onClick={() => setMobileMenuOpen(false)}
                className="rounded-lg p-1.5 text-slate-300 hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            {navContent}
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Open navigation menu"
              onClick={() => setMobileMenuOpen(true)}
              className="rounded-lg border border-slate-200 p-2 text-slate-700 hover:bg-slate-100 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs">
              <Activity
                className={`h-3.5 w-3.5 ${
                  healthQuery.isError
                    ? 'text-red-600'
                    : healthOk
                      ? 'text-emerald-600'
                      : 'text-amber-600'
                }`}
              />
              <span className="font-medium text-slate-700">
                API:{' '}
                {healthQuery.isLoading
                  ? 'Checking...'
                  : healthQuery.isError
                    ? 'Unreachable'
                    : `${healthQuery.data?.status ?? 'unknown'} (${healthQuery.data?.database ?? '—'})`}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {user && (
              <div className="hidden items-center gap-2 text-right sm:flex">
                <div>
                  <p className="text-sm font-semibold text-slate-900">{user.full_name}</p>
                  <p className="text-xs text-slate-500">{user.phone_number}</p>
                </div>
                <RoleBadge role={user.role} />
              </div>
            )}
            <button
              type="button"
              onClick={() => void logout()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
