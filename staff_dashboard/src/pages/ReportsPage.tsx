import { useQuery } from '@tanstack/react-query'
import { AlertCircle, BarChart3, Clock, FileWarning } from 'lucide-react'
import { useAuth } from '../features/auth/authContextStore'
import { queueService } from '../services/queueService'
import { appointmentService } from '../services/appointmentService'
import { PageHeader } from '../components/PageHeader'
import { MetricCard } from '../components/MetricCard'
import { ErrorState, LoadingSkeleton } from '../components/StatePanels'
import { getTodayClinicIsoDate } from '../utils/datetime'
import { getErrorMessage } from '../utils/error'
import type { AppointmentStatus, QueueStatus, ServiceType } from '../types/api'

const MISSING_REPORT_ENDPOINTS = [
  {
    capability: 'Multi-Day / Historical Wait-Time & Throughput Trends',
    expectedPath: 'GET /api/v1/reports/queue-metrics (Not Implemented)',
    status: 'NOT IMPLEMENTED',
  },
  {
    capability: 'AI Wait-Time Accuracy vs Actual Consultation Duration',
    expectedPath: 'GET /api/v1/reports/ai-accuracy (Not Implemented)',
    status: 'NOT IMPLEMENTED',
  },
  {
    capability: 'Provider Utilization & No-Show Analytics',
    expectedPath: 'GET /api/v1/reports/appointments-summary (Not Implemented)',
    status: 'NOT IMPLEMENTED',
  },
  {
    capability: 'CSV / PDF Clinic Report Export',
    expectedPath: 'GET /api/v1/reports/export (Not Implemented)',
    status: 'NOT IMPLEMENTED',
  },
]

export function ReportsPage() {
  const { user } = useAuth()
  const role = user?.role ?? 'STAFF'
  const today = getTodayClinicIsoDate()

  const queueQuery = useQuery({
    queryKey: ['reports-today-queue', role, today],
    queryFn: () => queueService.listQueue(role, { date: today, limit: 100 }),
    enabled: Boolean(user),
  })

  const appointmentsQuery = useQuery({
    queryKey: ['reports-today-appts', role, today],
    queryFn: () => appointmentService.listAppointments(role, { date: today, limit: 100 }),
    enabled: Boolean(user),
  })

  const tickets = queueQuery.data?.items ?? []
  const appointments = appointmentsQuery.data?.items ?? []

  const countQueueStatus = (status: QueueStatus) =>
    tickets.filter((t) => t.status === status).length
  const countServiceType = (st: ServiceType) =>
    tickets.filter((t) => t.service_type === st).length
  const countApptStatus = (st: AppointmentStatus) =>
    appointments.filter((a) => a.status === st).length

  const isLoading = queueQuery.isLoading || appointmentsQuery.isLoading

  return (
    <div>
      <PageHeader
        title="Operational Summary & Reports"
        description={`Current live operational snapshot for ${today} (Africa/Addis_Ababa)`}
        breadcrumbs={[{ label: 'Dashboard', to: '/dashboard' }, { label: 'Reports' }]}
      />

      <div
        role="status"
        className="mb-6 flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"
      >
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
        <div>
          <p className="font-semibold">
            Current Operational Data Only — Historical Analytics API Not Implemented
          </p>
          <p className="mt-0.5 text-xs text-amber-800">
            Metrics below are calculated directly from today&apos;s live{' '}
            <code>{role === 'PROVIDER' ? '/providers/me/*' : '/staff/queue'}</code> and
            appointments endpoints (up to 100 fetched records). No synthetic or fabricated
            historical statistics are generated.
          </p>
        </div>
      </div>

      {isLoading ? (
        <LoadingSkeleton rows={4} />
      ) : queueQuery.isError ? (
        <ErrorState
          message={getErrorMessage(queueQuery.error)}
          onRetry={() => void queueQuery.refetch()}
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              title="Today's Queue Volume"
              value={queueQuery.data?.total ?? 0}
              subtitle={`${tickets.filter((t) => t.is_walk_in).length} walk-in(s) in current page`}
              icon={BarChart3}
            />
            <MetricCard
              title="Completed Consultations Today"
              value={countQueueStatus('COMPLETED')}
              subtitle={`${countQueueStatus('WAITING')} currently waiting`}
              icon={Clock}
              tone="emerald"
            />
            <MetricCard
              title="Emergency Escalations Today"
              value={tickets.filter((t) => t.emergency_escalated).length}
              subtitle="Bypassed ordinary queue & AI waits"
              icon={FileWarning}
              tone="red"
            />
            <MetricCard
              title="Appointments Scheduled Today"
              value={appointmentsQuery.data?.total ?? 0}
              subtitle={`${countApptStatus('CHECKED_IN')} checked in · ${countApptStatus('NO_SHOW')} no-show`}
              icon={Clock}
            />
          </div>

          <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-base font-semibold text-slate-900">
                Today&apos;s Queue by Service Type (Current Operational Data)
              </h2>
              <dl className="mt-4 space-y-2.5 text-sm">
                {(['GENERAL', 'PEDIATRIC', 'MATERNITY', 'EMERGENCY'] as ServiceType[]).map(
                  (svcType) => (
                    <div
                      key={svcType}
                      className="flex items-center justify-between border-b border-slate-100 pb-2"
                    >
                      <dt className="font-medium text-slate-700">{svcType}</dt>
                      <dd className="font-semibold text-slate-900">
                        {countServiceType(svcType)} ticket(s)
                      </dd>
                    </div>
                  ),
                )}
              </dl>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-base font-semibold text-slate-900">
                Missing Historical Reporting Endpoints
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Verified during API compatibility audit against OpenAPI 3.1.0.
              </p>
              <ul className="mt-3 space-y-2.5 text-xs">
                {MISSING_REPORT_ENDPOINTS.map((item) => (
                  <li
                    key={item.capability}
                    className="flex items-start justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5"
                  >
                    <div>
                      <p className="font-semibold text-slate-800">{item.capability}</p>
                      <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                        {item.expectedPath}
                      </p>
                    </div>
                    <span className="shrink-0 rounded border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                      {item.status}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        </>
      )}
    </div>
  )
}
