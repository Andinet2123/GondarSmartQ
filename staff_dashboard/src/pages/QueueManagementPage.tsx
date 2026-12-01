import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import {
  AlertTriangle,
  Brain,
  Megaphone,
  Plus,
  RefreshCw,
  X,
} from 'lucide-react'
import { useAuth } from '../features/auth/authContextStore'
import { useToast } from '../features/auth/toastContextStore'
import { queueService, type QueueAction } from '../services/queueService'
import { clinicService } from '../services/clinicService'
import { PageHeader } from '../components/PageHeader'
import { DataTable, type TableColumn } from '../components/DataTable'
import { ConfirmDialog } from '../components/ConfirmDialog'
import {
  QueuePriorityBadge,
  QueueStatusBadge,
  ServiceTypeBadge,
} from '../components/StatusBadge'
import { formatClinicTime, getTodayClinicIsoDate } from '../utils/datetime'
import { getErrorMessage } from '../utils/error'
import type {
  QueueStatus,
  StaffQueueTicketResponse,
  WaitingTimeEstimateResponse,
} from '../types/api'

const walkInSchema = z.object({
  patient_phone: z
    .string()
    .trim()
    .min(9, 'Enter valid patient phone (e.g. 0912345678 or +251912345678)')
    .max(25),
  facility_id: z.string().min(1, 'Select a facility'),
  department_id: z.string().min(1, 'Select a department'),
  service_id: z.string().min(1, 'Select a service'),
  provider_id: z.string().optional(),
  priority: z.enum(['NORMAL', 'PRIORITY']),
  notes: z.string().max(500).optional(),
})

type WalkInFormValues = z.infer<typeof walkInSchema>

const STATUS_OPTIONS: Array<{ value: '' | QueueStatus; label: string }> = [
  { value: '', label: 'All Statuses' },
  { value: 'WAITING', label: 'WAITING' },
  { value: 'CALLED', label: 'CALLED' },
  { value: 'IN_SERVICE', label: 'IN SERVICE' },
  { value: 'SKIPPED', label: 'SKIPPED' },
  { value: 'COMPLETED', label: 'COMPLETED' },
  { value: 'CANCELLED', label: 'CANCELLED' },
]

export function QueueManagementPage() {
  const { user } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()
  const role = user?.role ?? 'STAFF'
  const today = getTodayClinicIsoDate()

  const [queueDate, setQueueDate] = useState(today)
  const [statusFilter, setStatusFilter] = useState<'' | QueueStatus>('')
  const [ticketSearch, setTicketSearch] = useState('')
  const [skip, setSkip] = useState(0)
  const limit = 20

  const [pendingAction, setPendingAction] = useState<{
    ticket: StaffQueueTicketResponse
    action: QueueAction
    title: string
    description: string
    tone: 'primary' | 'danger'
  } | null>(null)

  const [walkInOpen, setWalkInOpen] = useState(false)
  const [estimateTicket, setEstimateTicket] = useState<StaffQueueTicketResponse | null>(null)

  const queueQuery = useQuery({
    queryKey: ['queue-list', role, queueDate, statusFilter, ticketSearch, skip],
    queryFn: () =>
      queueService.listQueue(role, {
        skip,
        limit,
        date: queueDate || undefined,
        status: statusFilter || undefined,
        ticket_number: ticketSearch.trim() || undefined,
      }),
    refetchInterval: 10000,
    enabled: Boolean(user),
  })

  const facilitiesQuery = useQuery({
    queryKey: ['clinic-facilities'],
    queryFn: () => clinicService.listFacilities({ limit: 50, is_active: true }),
    enabled: Boolean(user && role === 'STAFF' && walkInOpen),
  })

  const walkInForm = useForm<WalkInFormValues>({
    resolver: zodResolver(walkInSchema),
    defaultValues: {
      patient_phone: '',
      facility_id: '',
      department_id: '',
      service_id: '',
      provider_id: '',
      priority: 'NORMAL',
      notes: '',
    },
  })

  const selectedFacilityId = walkInForm.watch('facility_id')
  const selectedDepartmentId = walkInForm.watch('department_id')

  const departmentsQuery = useQuery({
    queryKey: ['clinic-departments', selectedFacilityId],
    queryFn: () =>
      clinicService.listDepartments({
        facility_id: selectedFacilityId,
        is_active: true,
        limit: 50,
      }),
    enabled: Boolean(selectedFacilityId && walkInOpen),
  })

  const servicesQuery = useQuery({
    queryKey: ['clinic-services', selectedDepartmentId],
    queryFn: () =>
      clinicService.listServices({
        department_id: selectedDepartmentId,
        is_active: true,
        limit: 50,
      }),
    enabled: Boolean(selectedDepartmentId && walkInOpen),
  })

  const providersQuery = useQuery({
    queryKey: ['clinic-providers', selectedDepartmentId],
    queryFn: () =>
      clinicService.listProviders({
        department_id: selectedDepartmentId,
        is_active: true,
        limit: 50,
      }),
    enabled: Boolean(selectedDepartmentId && walkInOpen),
  })

  const estimateQuery = useQuery<WaitingTimeEstimateResponse>({
    queryKey: ['ticket-estimate', estimateTicket?.id],
    queryFn: () => queueService.getEstimate(estimateTicket!.id),
    enabled: Boolean(estimateTicket && (role === 'STAFF' || role === 'ADMIN')),
  })

  const invalidateQueue = () => {
    void queryClient.invalidateQueries({ queryKey: ['queue-list'] })
    void queryClient.invalidateQueries({ queryKey: ['dashboard-queue'] })
  }

  const callNextMutation = useMutation({
    mutationFn: () => queueService.callNext(role),
    onSuccess: (called) => {
      invalidateQueue()
      showToast({
        variant: 'success',
        title: `Called ${called.ticket_number}`,
        description: `${called.patient_name} has been called for ${called.service_name}.`,
      })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to call next patient',
        description: getErrorMessage(err),
      })
    },
  })

  const transitionMutation = useMutation({
    mutationFn: ({
      ticketId,
      action,
      reason,
    }: {
      ticketId: string
      action: QueueAction
      reason?: string
    }) => queueService.transitionTicket(role, ticketId, action, { reason }),
    onSuccess: (updated) => {
      setPendingAction(null)
      invalidateQueue()
      showToast({
        variant: 'success',
        title: `Ticket ${updated.ticket_number} updated`,
        description: `Status is now ${updated.status}.`,
      })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Queue action failed',
        description: getErrorMessage(err),
      })
    },
  })

  const walkInMutation = useMutation({
    mutationFn: (values: WalkInFormValues) =>
      queueService.registerWalkIn({
        patient_phone: values.patient_phone,
        facility_id: values.facility_id,
        department_id: values.department_id,
        service_id: values.service_id,
        provider_id: values.provider_id || null,
        priority: values.priority,
        notes: values.notes || null,
      }),
    onSuccess: (created) => {
      setWalkInOpen(false)
      walkInForm.reset()
      invalidateQueue()
      showToast({
        variant: 'success',
        title: `Walk-in registered: ${created.ticket_number}`,
        description: `${created.patient_name} added to ${created.service_name}.`,
      })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Walk-in registration failed',
        description: getErrorMessage(err),
      })
    },
  })

  const tickets = queueQuery.data?.items ?? []
  const total = queueQuery.data?.total ?? 0
  const hasEmergency = tickets.some(
    (t) =>
      t.emergency_escalated &&
      t.status !== 'COMPLETED' &&
      t.status !== 'CANCELLED',
  )

  const openConfirm = (
    ticket: StaffQueueTicketResponse,
    action: QueueAction,
    title: string,
    description: string,
    tone: 'primary' | 'danger' = 'primary',
  ) => {
    setPendingAction({ ticket, action, title, description, tone })
  }

  const columns: TableColumn<StaffQueueTicketResponse>[] = [
    {
      key: 'ticket',
      header: 'Ticket',
      render: (t) => (
        <div>
          <p className="font-semibold text-slate-900">{t.ticket_number}</p>
          <p className="text-xs text-slate-500">
            #{t.queue_number} {t.is_walk_in ? '· Walk-in' : '· Appointment'}
          </p>
        </div>
      ),
    },
    {
      key: 'patient',
      header: 'Patient',
      render: (t) => (
        <div>
          <p className="font-medium text-slate-900">{t.patient_name}</p>
          <p className="text-xs text-slate-500">Checked in {formatClinicTime(t.checked_in_at)}</p>
        </div>
      ),
    },
    {
      key: 'service',
      header: 'Service & Room',
      render: (t) => (
        <div className="space-y-1">
          <div className="flex items-center gap-1.5">
            <span className="font-medium text-slate-800">{t.service_name}</span>
            <ServiceTypeBadge serviceType={t.service_type} />
          </div>
          <p className="text-xs text-slate-500">
            {t.department_name}
            {t.provider_name ? ` · ${t.provider_name}` : ''}
          </p>
        </div>
      ),
    },
    {
      key: 'priority',
      header: 'Priority & Position',
      render: (t) => (
        <div className="space-y-1">
          <QueuePriorityBadge priority={t.priority} />
          <p className="text-xs text-slate-500">
            {t.status === 'WAITING'
              ? `Pos ${t.queue_position ?? '—'} (${t.queue_ahead} ahead)`
              : '—'}
          </p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (t) => <QueueStatusBadge status={t.status} />,
    },
    {
      key: 'actions',
      header: 'Operations',
      render: (t) => {
        const isStaffOrAdmin = role === 'STAFF' || role === 'ADMIN'
        return (
          <div className="flex flex-wrap gap-1.5">
            {t.status === 'WAITING' && (
              <button
                type="button"
                onClick={() =>
                  openConfirm(
                    t,
                    'call',
                    `Call ${t.ticket_number}?`,
                    `Call ${t.patient_name} now. This transitions the ticket to CALLED and triggers SMS notification if applicable.`,
                  )
                }
                className="rounded-md bg-sky-700 px-2.5 py-1 text-xs font-semibold text-white hover:bg-sky-800"
              >
                Call
              </button>
            )}
            {t.status === 'CALLED' && (
              <>
                <button
                  type="button"
                  onClick={() =>
                    openConfirm(
                      t,
                      'start',
                      `Start service for ${t.ticket_number}?`,
                      `Mark ${t.patient_name} as IN SERVICE.`,
                    )
                  }
                  className="rounded-md bg-emerald-800 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-900"
                >
                  Start
                </button>
                {isStaffOrAdmin && (
                  <button
                    type="button"
                    onClick={() =>
                      openConfirm(
                        t,
                        'skip',
                        `Skip ${t.ticket_number}?`,
                        `Mark ${t.patient_name} as SKIPPED if they did not respond when called.`,
                      )
                    }
                    className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Skip
                  </button>
                )}
              </>
            )}
            {t.status === 'IN_SERVICE' && (
              <button
                type="button"
                onClick={() =>
                  openConfirm(
                    t,
                    'complete',
                    `Complete ${t.ticket_number}?`,
                    `Mark consultation complete for ${t.patient_name}.`,
                  )
                }
                className="rounded-md bg-slate-900 px-2.5 py-1 text-xs font-semibold text-white hover:bg-slate-800"
              >
                Complete
              </button>
            )}
            {t.status === 'SKIPPED' && isStaffOrAdmin && (
              <button
                type="button"
                onClick={() =>
                  openConfirm(
                    t,
                    'requeue',
                    `Requeue ${t.ticket_number}?`,
                    `Return ${t.patient_name} to WAITING status.`,
                  )
                }
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Requeue
              </button>
            )}
            {isStaffOrAdmin &&
              (t.status === 'WAITING' || t.status === 'CALLED' || t.status === 'SKIPPED') && (
                <button
                  type="button"
                  onClick={() =>
                    openConfirm(
                      t,
                      'cancel',
                      `Cancel ${t.ticket_number}?`,
                      `Cancel this active queue ticket for ${t.patient_name}.`,
                      'danger',
                    )
                  }
                  className="rounded-md border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-100"
                >
                  Cancel
                </button>
              )}
            {isStaffOrAdmin && (
              <button
                type="button"
                onClick={() => setEstimateTicket(t)}
                title="View experimental AI waiting-time estimate"
                className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
              >
                <Brain className="h-3.5 w-3.5" />
                AI Wait
              </button>
            )}
          </div>
        )
      },
    },
  ]

  return (
    <div>
      <PageHeader
        title="Live Queue Management"
        description="Operational clinic queue board, walk-in registration, and AI wait estimates"
        breadcrumbs={[{ label: 'Dashboard', to: '/dashboard' }, { label: 'Queue Management' }]}
        actions={
          <>
            {(role === 'STAFF' || role === 'PROVIDER') && (
              <button
                type="button"
                disabled={callNextMutation.isPending}
                onClick={() => callNextMutation.mutate()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-800 px-3.5 py-2 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-60"
              >
                <Megaphone className="h-4 w-4" />
                {callNextMutation.isPending ? 'Calling...' : 'Call Next Patient'}
              </button>
            )}
            {role === 'STAFF' && (
              <button
                type="button"
                onClick={() => setWalkInOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
              >
                <Plus className="h-4 w-4" />
                Register Walk-In
              </button>
            )}
            <button
              type="button"
              onClick={() => void queueQuery.refetch()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-4 w-4" />
              Refresh
            </button>
          </>
        }
      />

      {hasEmergency && (
        <div
          role="alert"
          className="mb-5 flex items-start gap-3 rounded-xl border border-red-300 bg-red-50 p-4 text-sm text-red-900"
        >
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />
          <div>
            <p className="font-semibold">Emergency Priority Active</p>
            <p className="text-xs text-red-800">
              Emergency tickets bypass ordinary waiting-time prediction and must be attended
              immediately. Experimental AI waiting-time estimates are never clinical triage.
            </p>
          </div>
        </div>
      )}

      {/* Filter Bar */}
      <div className="mb-5 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-3">
        <div>
          <label htmlFor="queue-date" className="block text-xs font-medium text-slate-600">
            Queue Date (Clinic Local)
          </label>
          <input
            id="queue-date"
            type="date"
            value={queueDate}
            onChange={(e) => {
              setSkip(0)
              setQueueDate(e.target.value)
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="queue-status" className="block text-xs font-medium text-slate-600">
            Status Filter
          </label>
          <select
            id="queue-status"
            value={statusFilter}
            onChange={(e) => {
              setSkip(0)
              setStatusFilter(e.target.value as '' | QueueStatus)
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.label} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="queue-search" className="block text-xs font-medium text-slate-600">
            Ticket Number {role === 'PROVIDER' && '(Staff/Admin only)'}
          </label>
          <input
            id="queue-search"
            type="text"
            disabled={role === 'PROVIDER'}
            placeholder="Search e.g. GEN-2026..."
            value={ticketSearch}
            onChange={(e) => {
              setSkip(0)
              setTicketSearch(e.target.value)
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
          />
        </div>
      </div>

      <DataTable
        columns={columns}
        data={tickets}
        getRowKey={(row) => row.id}
        isLoading={queueQuery.isLoading}
        errorMessage={queueQuery.isError ? getErrorMessage(queueQuery.error) : null}
        onRetry={() => void queueQuery.refetch()}
        emptyTitle="No queue tickets match your filters"
        emptyDescription="Select another clinic date/status or check in an arriving patient."
      />

      {/* Pagination */}
      {total > limit && (
        <div className="mt-4 flex items-center justify-between text-xs text-slate-600">
          <span>
            Showing {skip + 1}–{Math.min(skip + limit, total)} of {total} tickets
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={skip === 0}
              onClick={() => setSkip((s) => Math.max(0, s - limit))}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-medium disabled:opacity-50"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={skip + limit >= total}
              onClick={() => setSkip((s) => s + limit)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-medium disabled:opacity-50"
            >
              Next
            </button>
          </div>
        </div>
      )}

      {/* Confirm Queue Transition */}
      <ConfirmDialog
        open={Boolean(pendingAction)}
        title={pendingAction?.title ?? ''}
        description={pendingAction?.description ?? ''}
        confirmTone={pendingAction?.tone ?? 'primary'}
        isSubmitting={transitionMutation.isPending}
        onCancel={() => setPendingAction(null)}
        onConfirm={(reason) => {
          if (!pendingAction) return
          transitionMutation.mutate({
            ticketId: pendingAction.ticket.id,
            action: pendingAction.action,
            reason,
          })
        }}
      />

      {/* Experimental AI Waiting-Time Estimate Modal */}
      {estimateTicket && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="ai-estimate-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 id="ai-estimate-title" className="text-lg font-semibold text-slate-900">
                  Experimental AI Wait Estimate
                </h2>
                <p className="text-xs text-slate-500">
                  Ticket {estimateTicket.ticket_number} &middot; {estimateTicket.service_name}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setEstimateTicket(null)}
                aria-label="Close AI estimate"
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4">
              {estimateQuery.isLoading ? (
                <p className="text-sm text-slate-600">Requesting estimate from backend AI client...</p>
              ) : estimateQuery.isError ? (
                <p className="text-sm text-red-700">{getErrorMessage(estimateQuery.error)}</p>
              ) : estimateQuery.data ? (
                <div className="space-y-3 text-sm">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <p className="text-xs text-slate-500">Estimated Waiting Time</p>
                    <p className="mt-1 text-2xl font-bold text-slate-900">
                      {estimateQuery.data.estimated_wait_minutes !== null
                        ? `~${Math.round(estimateQuery.data.estimated_wait_minutes)} min`
                        : 'Unavailable / Excluded'}
                    </p>
                    <p className="mt-1 text-xs text-slate-600">
                      Status: <strong>{estimateQuery.data.prediction_status}</strong> &middot;
                      Ahead: {estimateQuery.data.queue_ahead}
                    </p>
                  </div>
                  {estimateQuery.data.emergency_guidance && (
                    <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-900">
                      {estimateQuery.data.emergency_guidance}
                    </div>
                  )}
                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                    <strong>Experimental Notice:</strong> {estimateQuery.data.disclaimer}{' '}
                    {estimateQuery.data.data_source &&
                      `(Data source: ${estimateQuery.data.data_source}. Not for clinical triage.)`}
                  </div>
                </div>
              ) : null}
            </div>
          </div>
        </div>
      )}

      {/* Walk-In Registration Modal (STAFF only) */}
      {walkInOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="walkin-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between">
              <div>
                <h2 id="walkin-modal-title" className="text-lg font-semibold text-slate-900">
                  Register Walk-In Patient
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Requires an existing registered patient phone number (POST /staff/queue/walk-ins).
                </p>
              </div>
              <button
                type="button"
                onClick={() => setWalkInOpen(false)}
                aria-label="Close walk-in modal"
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form
              onSubmit={walkInForm.handleSubmit((vals) => walkInMutation.mutate(vals))}
              className="mt-4 space-y-3.5"
            >
              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Patient Phone Number *
                </label>
                <input
                  type="text"
                  placeholder="0912345678 or +251912345678"
                  {...walkInForm.register('patient_phone')}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                {walkInForm.formState.errors.patient_phone && (
                  <p className="mt-1 text-xs text-red-600">
                    {walkInForm.formState.errors.patient_phone.message}
                  </p>
                )}
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-medium text-slate-700">
                    Facility *
                  </label>
                  <select
                    {...walkInForm.register('facility_id', {
                      onChange: () => {
                        walkInForm.setValue('department_id', '')
                        walkInForm.setValue('service_id', '')
                        walkInForm.setValue('provider_id', '')
                      },
                    })}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Select facility...</option>
                    {facilitiesQuery.data?.items.map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.facility_name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-700">
                    Department *
                  </label>
                  <select
                    disabled={!selectedFacilityId}
                    {...walkInForm.register('department_id', {
                      onChange: () => {
                        walkInForm.setValue('service_id', '')
                        walkInForm.setValue('provider_id', '')
                      },
                    })}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-100"
                  >
                    <option value="">Select department...</option>
                    {departmentsQuery.data?.items.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.department_name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-medium text-slate-700">
                    Service *
                  </label>
                  <select
                    disabled={!selectedDepartmentId}
                    {...walkInForm.register('service_id')}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-100"
                  >
                    <option value="">Select service...</option>
                    {servicesQuery.data?.items.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.service_name} ({s.service_type})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-700">
                    Priority
                  </label>
                  <select
                    {...walkInForm.register('priority')}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="NORMAL">NORMAL</option>
                    <option value="PRIORITY">PRIORITY</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Optional Provider Assignment
                </label>
                <select
                  disabled={!selectedDepartmentId}
                  {...walkInForm.register('provider_id')}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-100"
                >
                  <option value="">Unassigned (Department Queue)</option>
                  {providersQuery.data?.items.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.full_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setWalkInOpen(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={walkInMutation.isPending}
                  className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-60"
                >
                  {walkInMutation.isPending ? 'Registering...' : 'Add to Queue'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
