import { Suspense, lazy } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  AlertTriangle,
  ArrowRight,
  Building2,
  CalendarClock,
  CalendarDays,
  Clock,
  Shield,
  Users,
} from 'lucide-react'
import { useAuth } from '../features/auth/authContextStore'
import { queueService } from '../services/queueService'
import { appointmentService } from '../services/appointmentService'
import { clinicService } from '../services/clinicService'
import { PageHeader } from '../components/PageHeader'
import { MetricCard } from '../components/MetricCard'
import { EmptyState, ErrorState, LoadingSkeleton } from '../components/StatePanels'
import { QueuePriorityBadge, QueueStatusBadge } from '../components/StatusBadge'
import { getTodayClinicIsoDate, formatClinicTime } from '../utils/datetime'
import { getErrorMessage } from '../utils/error'
import type { QueueStatus } from '../types/api'

const QueueStatusChart = lazy(() => import('../components/QueueStatusChart'))

const QUEUE_CHART_STATUSES: QueueStatus[] = [
  'WAITING',
  'CALLED',
  'IN_SERVICE',
  'COMPLETED',
  'SKIPPED',
  'CANCELLED',
]

export function DashboardPage() {
  const { user } = useAuth()
  const role = user?.role ?? 'STAFF'
  const today = getTodayClinicIsoDate()

  const queueQuery = useQuery({
    queryKey: ['dashboard-queue', role, today],
    queryFn: () => queueService.listQueue(role, { date: today, limit: 100 }),
    refetchInterval: 15000,
    enabled: Boolean(user),
  })

  const appointmentsQuery = useQuery({
    queryKey: ['dashboard-appointments', role, today],
    queryFn: () => appointmentService.listAppointments(role, { date: today, limit: 100 }),
    refetchInterval: 30000,
    enabled: Boolean(user),
  })

  const facilitiesQuery = useQuery({
    queryKey: ['dashboard-facilities'],
    queryFn: () => clinicService.listFacilities({ limit: 50 }),
    enabled: Boolean(user),
  })

  const tickets = queueQuery.data?.items ?? []
  const waitingCount = tickets.filter((t) => t.status === 'WAITING').length
  const activeServiceCount = tickets.filter(
    (t) => t.status === 'CALLED' || t.status === 'IN_SERVICE',
  ).length
  const emergencyActiveCount = tickets.filter(
    (t) =>
      t.emergency_escalated &&
      t.status !== 'COMPLETED' &&
      t.status !== 'CANCELLED',
  ).length

  const chartData = QUEUE_CHART_STATUSES.map((st) => ({
    status: st.replace('_', ' '),
    count: tickets.filter((t) => t.status === st).length,
  }))

  const activeQueueSlice = tickets
    .filter((t) => t.status === 'WAITING' || t.status === 'CALLED' || t.status === 'IN_SERVICE')
    .slice(0, 6)

  return (
    <div>
      <PageHeader
        title="Clinic Operations Dashboard"
        description={`Live facility overview for ${today} (Africa/Addis_Ababa)`}
        breadcrumbs={[{ label: 'Dashboard' }]}
        actions={
          <>
            <Link
              to="/queue"
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-800 px-3.5 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
            >
              Open Queue Desk
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/appointments"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              View Appointments
            </Link>
            {(role === 'ADMIN' || role === 'STAFF') && (
              <Link
                to="/schedules"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              >
                <CalendarDays className="h-4 w-4" />
                Schedules
              </Link>
            )}
            {role === 'ADMIN' && (
              <Link
                to="/admin/clinic"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-900 bg-slate-900 px-3.5 py-2 text-sm font-semibold text-white hover:bg-slate-800"
              >
                <Shield className="h-4 w-4" />
                Clinic Admin
              </Link>
            )}
          </>
        }
      />

      {emergencyActiveCount > 0 && (
        <div
          role="alert"
          className="mb-6 flex items-center justify-between gap-4 rounded-xl border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-900"
        >
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="h-5 w-5 shrink-0 text-red-600" />
            <span>
              <strong>{emergencyActiveCount} emergency queue ticket(s)</strong> require
              immediate clinical attention and bypass ordinary queue delays.
            </span>
          </div>
          <Link
            to="/queue"
            className="shrink-0 font-semibold text-red-800 underline hover:text-red-950"
          >
            Review Queue
          </Link>
        </div>
      )}

      {/* KPI Cards strictly computed from live backend queries */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Patients Waiting Today"
          value={queueQuery.isLoading ? '—' : waitingCount}
          subtitle={
            queueQuery.data
              ? `From ${queueQuery.data.total} total ticket(s) today`
              : 'Polling every 15s'
          }
          icon={Clock}
          tone="amber"
        />
        <MetricCard
          title="Called / In Consultation"
          value={queueQuery.isLoading ? '—' : activeServiceCount}
          subtitle="Active front-desk & room flow"
          icon={Users}
          tone="emerald"
        />
        <MetricCard
          title="Appointments Today"
          value={appointmentsQuery.isLoading ? '—' : (appointmentsQuery.data?.total ?? 0)}
          subtitle="Scoped to your authorized facilities"
          icon={CalendarClock}
          tone="default"
        />
        <MetricCard
          title="Authorized Facilities"
          value={facilitiesQuery.isLoading ? '—' : (facilitiesQuery.data?.total ?? 0)}
          subtitle={
            emergencyActiveCount > 0
              ? `${emergencyActiveCount} active emergency alert(s)`
              : 'No active emergency escalation'
          }
          icon={emergencyActiveCount > 0 ? AlertTriangle : Building2}
          tone={emergencyActiveCount > 0 ? 'red' : 'default'}
        />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        {/* Live Queue Status Distribution */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-3">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Today&apos;s Live Queue Breakdown
              </h2>
              <p className="text-xs text-slate-500">
                Computed directly from GET{' '}
                {role === 'PROVIDER' ? '/providers/me/queue' : '/staff/queue'}
              </p>
            </div>
          </div>

          {queueQuery.isLoading ? (
            <LoadingSkeleton rows={4} />
          ) : queueQuery.isError ? (
            <ErrorState
              message={getErrorMessage(queueQuery.error)}
              onRetry={() => void queueQuery.refetch()}
            />
          ) : tickets.length === 0 ? (
            <EmptyState
              title="No queue activity yet today"
              description="Checked-in appointments and walk-in registrations for today will appear in this live breakdown."
            />
          ) : (
            <Suspense fallback={<LoadingSkeleton rows={4} />}>
              <QueueStatusChart data={chartData} />
            </Suspense>
          )}
        </section>

        {/* Active Queue Snapshot */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Active Queue Snapshot</h2>
              <p className="text-xs text-slate-500">Next waiting &amp; called tickets</p>
            </div>
            <Link
              to="/queue"
              className="text-xs font-semibold text-emerald-800 hover:underline"
            >
              Manage all
            </Link>
          </div>

          {queueQuery.isLoading ? (
            <LoadingSkeleton rows={4} />
          ) : queueQuery.isError ? (
            <ErrorState
              message={getErrorMessage(queueQuery.error)}
              onRetry={() => void queueQuery.refetch()}
            />
          ) : activeQueueSlice.length === 0 ? (
            <EmptyState
              title="No active patients in queue"
              description="No WAITING, CALLED, or IN_SERVICE tickets are currently open."
            />
          ) : (
            <ul className="divide-y divide-slate-100">
              {activeQueueSlice.map((ticket) => (
                <li key={ticket.id} className="flex items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900">
                      {ticket.ticket_number}
                    </p>
                    <p className="truncate text-xs text-slate-600">
                      {ticket.patient_name} &middot; {ticket.service_name}
                    </p>
                    <p className="text-[11px] text-slate-400">
                      Checked in {formatClinicTime(ticket.checked_in_at)}
                    </p>
                  </div>
                  <div className="flex shrink-0 flex-col items-end gap-1">
                    <QueueStatusBadge status={ticket.status} />
                    <QueuePriorityBadge priority={ticket.priority} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  )
}
