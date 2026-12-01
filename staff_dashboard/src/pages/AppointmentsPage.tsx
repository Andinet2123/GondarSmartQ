import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { RefreshCw } from 'lucide-react'
import { useAuth } from '../features/auth/authContextStore'
import { useToast } from '../features/auth/toastContextStore'
import { appointmentService } from '../services/appointmentService'
import { PageHeader } from '../components/PageHeader'
import { DataTable, type TableColumn } from '../components/DataTable'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { AppointmentStatusBadge } from '../components/StatusBadge'
import { formatClinicDateTime } from '../utils/datetime'
import { getErrorMessage } from '../utils/error'
import type { AppointmentResponse, AppointmentStatus } from '../types/api'

type ApptAction = 'confirm' | 'check-in' | 'complete' | 'no-show' | 'cancel'

const STATUS_FILTERS: Array<{ value: '' | AppointmentStatus; label: string }> = [
  { value: '', label: 'All Statuses' },
  { value: 'BOOKED', label: 'BOOKED' },
  { value: 'CONFIRMED', label: 'CONFIRMED' },
  { value: 'CHECKED_IN', label: 'CHECKED IN' },
  { value: 'COMPLETED', label: 'COMPLETED' },
  { value: 'CANCELLED', label: 'CANCELLED' },
  { value: 'NO_SHOW', label: 'NO SHOW' },
]

export function AppointmentsPage() {
  const { user } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()
  const role = user?.role ?? 'STAFF'

  const [dateFilter, setDateFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState<'' | AppointmentStatus>('')
  const [refFilter, setRefFilter] = useState('')
  const [skip, setSkip] = useState(0)
  const limit = 20

  const [pendingAction, setPendingAction] = useState<{
    appointment: AppointmentResponse
    action: ApptAction
    title: string
    description: string
    requireReason: boolean
    tone: 'primary' | 'danger'
  } | null>(null)

  const appointmentsQuery = useQuery({
    queryKey: ['appointments-list', role, dateFilter, statusFilter, refFilter, skip],
    queryFn: () =>
      appointmentService.listAppointments(role, {
        skip,
        limit,
        date: dateFilter || undefined,
        status: statusFilter || undefined,
        reference_number: refFilter.trim() || undefined,
      }),
    refetchInterval: 20000,
    enabled: Boolean(user),
  })

  const actionMutation = useMutation({
    mutationFn: async ({
      appointmentId,
      action,
      reason,
    }: {
      appointmentId: string
      action: ApptAction
      reason?: string
    }) => {
      switch (action) {
        case 'confirm':
          return appointmentService.confirm(appointmentId)
        case 'check-in':
          return appointmentService.checkIn(appointmentId)
        case 'complete':
          return appointmentService.complete(role, appointmentId)
        case 'no-show':
          return appointmentService.markNoShow(appointmentId)
        case 'cancel':
          return appointmentService.cancel(role, appointmentId, {
            cancellation_reason: reason || 'Cancelled by staff.',
          })
      }
    },
    onSuccess: (updated, vars) => {
      setPendingAction(null)
      void queryClient.invalidateQueries({ queryKey: ['appointments-list'] })
      void queryClient.invalidateQueries({ queryKey: ['dashboard-appointments'] })
      void queryClient.invalidateQueries({ queryKey: ['queue-list'] })
      showToast({
        variant: 'success',
        title: `Appointment ${updated.reference_number} updated`,
        description:
          vars.action === 'check-in'
            ? 'Appointment checked in and QueueTicket created.'
            : `Status is now ${updated.status}.`,
      })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Appointment update failed',
        description: getErrorMessage(err),
      })
    },
  })

  const items = appointmentsQuery.data?.items ?? []
  const total = appointmentsQuery.data?.total ?? 0

  const columns: TableColumn<AppointmentResponse>[] = [
    {
      key: 'ref',
      header: 'Reference',
      render: (a) => (
        <div>
          <p className="font-semibold text-slate-900">{a.reference_number}</p>
          <p className="text-xs text-slate-500">{formatClinicDateTime(a.scheduled_at)}</p>
        </div>
      ),
    },
    {
      key: 'patient',
      header: 'Patient',
      render: (a) => (
        <div>
          <p className="font-medium text-slate-900">{a.patient_name}</p>
          {a.patient_notes && (
            <p className="max-w-xs truncate text-xs text-slate-500">{a.patient_notes}</p>
          )}
        </div>
      ),
    },
    {
      key: 'clinic',
      header: 'Clinic & Provider',
      render: (a) => (
        <div>
          <p className="font-medium text-slate-800">{a.service_name}</p>
          <p className="text-xs text-slate-500">
            {a.facility_name} &middot; {a.provider_name}
          </p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (a) => <AppointmentStatusBadge status={a.status} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (a) => (
        <div className="flex flex-wrap gap-1.5">
          {role === 'STAFF' && a.status === 'BOOKED' && (
            <button
              type="button"
              onClick={() =>
                setPendingAction({
                  appointment: a,
                  action: 'confirm',
                  title: `Confirm ${a.reference_number}?`,
                  description: `Confirm appointment for ${a.patient_name}.`,
                  requireReason: false,
                  tone: 'primary',
                })
              }
              className="rounded-md bg-sky-700 px-2.5 py-1 text-xs font-semibold text-white hover:bg-sky-800"
            >
              Confirm
            </button>
          )}

          {role === 'STAFF' && (a.status === 'BOOKED' || a.status === 'CONFIRMED') && (
            <>
              <button
                type="button"
                onClick={() =>
                  setPendingAction({
                    appointment: a,
                    action: 'check-in',
                    title: `Check in ${a.reference_number}?`,
                    description: `Marks ${a.patient_name} CHECKED_IN and issues a live QueueTicket atomically.`,
                    requireReason: false,
                    tone: 'primary',
                  })
                }
                className="rounded-md bg-emerald-800 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-900"
              >
                Check In
              </button>
              <button
                type="button"
                onClick={() =>
                  setPendingAction({
                    appointment: a,
                    action: 'no-show',
                    title: `Mark ${a.reference_number} NO_SHOW?`,
                    description: `Mark ${a.patient_name} as absent for this appointment.`,
                    requireReason: false,
                    tone: 'primary',
                  })
                }
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                No Show
              </button>
            </>
          )}

          {(role === 'STAFF' || role === 'PROVIDER') && a.status === 'CHECKED_IN' && (
            <button
              type="button"
              onClick={() =>
                setPendingAction({
                  appointment: a,
                  action: 'complete',
                  title: `Complete ${a.reference_number}?`,
                  description: `Mark ${a.patient_name}'s appointment as COMPLETED.`,
                  requireReason: false,
                  tone: 'primary',
                })
              }
              className="rounded-md bg-slate-900 px-2.5 py-1 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Complete
            </button>
          )}

          {(role === 'STAFF' || role === 'ADMIN') &&
            (a.status === 'BOOKED' || a.status === 'CONFIRMED') && (
              <button
                type="button"
                onClick={() =>
                  setPendingAction({
                    appointment: a,
                    action: 'cancel',
                    title: `Cancel ${a.reference_number}?`,
                    description: `Cancel appointment for ${a.patient_name} and release the slot.`,
                    requireReason: true,
                    tone: 'danger',
                  })
                }
                className="rounded-md border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-100"
              >
                Cancel
              </button>
            )}
        </div>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        title="Appointments"
        description="Scheduled appointments scoped to your role and authorized facilities"
        breadcrumbs={[{ label: 'Dashboard', to: '/dashboard' }, { label: 'Appointments' }]}
        actions={
          <button
            type="button"
            onClick={() => void appointmentsQuery.refetch()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        }
      />

      <div className="mb-5 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-3">
        <div>
          <label htmlFor="appt-date" className="block text-xs font-medium text-slate-600">
            Appointment Date (Clinic Local)
          </label>
          <input
            id="appt-date"
            type="date"
            value={dateFilter}
            onChange={(e) => {
              setSkip(0)
              setDateFilter(e.target.value)
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label htmlFor="appt-status" className="block text-xs font-medium text-slate-600">
            Status Filter
          </label>
          <select
            id="appt-status"
            value={statusFilter}
            onChange={(e) => {
              setSkip(0)
              setStatusFilter(e.target.value as '' | AppointmentStatus)
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {STATUS_FILTERS.map((opt) => (
              <option key={opt.label} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="appt-ref" className="block text-xs font-medium text-slate-600">
            Reference Number {role === 'PROVIDER' && '(Staff/Admin only)'}
          </label>
          <input
            id="appt-ref"
            type="text"
            disabled={role === 'PROVIDER'}
            placeholder="Search e.g. GSQ-2026..."
            value={refFilter}
            onChange={(e) => {
              setSkip(0)
              setRefFilter(e.target.value)
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
          />
        </div>
      </div>

      <DataTable
        columns={columns}
        data={items}
        getRowKey={(a) => a.id}
        isLoading={appointmentsQuery.isLoading}
        errorMessage={
          appointmentsQuery.isError ? getErrorMessage(appointmentsQuery.error) : null
        }
        onRetry={() => void appointmentsQuery.refetch()}
        emptyTitle="No appointments found"
        emptyDescription="Clear date/status filters to inspect upcoming or historical bookings."
      />

      {total > limit && (
        <div className="mt-4 flex items-center justify-between text-xs text-slate-600">
          <span>
            Showing {skip + 1}–{Math.min(skip + limit, total)} of {total} appointments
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

      <ConfirmDialog
        open={Boolean(pendingAction)}
        title={pendingAction?.title ?? ''}
        description={pendingAction?.description ?? ''}
        confirmTone={pendingAction?.tone ?? 'primary'}
        requireReason={pendingAction?.requireReason ?? false}
        reasonLabel={
          pendingAction?.action === 'cancel' ? 'Cancellation Reason' : undefined
        }
        reasonPlaceholder="Enter reason (minimum 3 characters)..."
        isSubmitting={actionMutation.isPending}
        onCancel={() => setPendingAction(null)}
        onConfirm={(reason) => {
          if (!pendingAction) return
          actionMutation.mutate({
            appointmentId: pendingAction.appointment.id,
            action: pendingAction.action,
            reason,
          })
        }}
      />
    </div>
  )
}
