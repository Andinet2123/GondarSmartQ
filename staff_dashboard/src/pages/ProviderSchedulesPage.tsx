import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Edit3, Plus, RefreshCw, X } from 'lucide-react'
import { useAuth } from '../features/auth/authContextStore'
import { useToast } from '../features/auth/toastContextStore'
import { clinicService } from '../services/clinicService'
import { adminService } from '../services/adminService'
import { PageHeader } from '../components/PageHeader'
import { DataTable, type TableColumn } from '../components/DataTable'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { UnauthorizedState } from '../components/StatePanels'
import {
  WEEKDAYS,
  findOverlappingSchedule,
  formatTimeHm,
  getWeekdayName,
  normalizeTimeToHms,
} from '../utils/schedule'
import { getErrorMessage } from '../utils/error'
import type { ProviderScheduleResponse } from '../types/api'

const scheduleSchema = z
  .object({
    day_of_week: z.coerce.number().int().min(0).max(6),
    start_time: z.string().regex(/^\d{2}:\d{2}(:\d{2})?$/, 'Enter valid HH:MM time'),
    end_time: z.string().regex(/^\d{2}:\d{2}(:\d{2})?$/, 'Enter valid HH:MM time'),
    slot_duration_minutes: z.coerce
      .number()
      .int()
      .min(5, 'Minimum slot duration is 5 minutes')
      .max(240, 'Maximum slot duration is 240 minutes'),
    effective_from: z.string().optional(),
    effective_until: z.string().optional(),
  })
  .refine(
    (vals) => normalizeTimeToHms(vals.end_time) > normalizeTimeToHms(vals.start_time),
    {
      path: ['end_time'],
      message: 'End time must be strictly after start time.',
    },
  )
  .refine(
    (vals) =>
      !vals.effective_from ||
      !vals.effective_until ||
      vals.effective_until >= vals.effective_from,
    {
      path: ['effective_until'],
      message: 'Effective until date must be on or after start date.',
    },
  )

type ScheduleFormInput = z.input<typeof scheduleSchema>
type ScheduleFormOutput = z.output<typeof scheduleSchema>

export function ProviderSchedulesPage() {
  const { providerId: paramProviderId } = useParams<{ providerId?: string }>()
  const { user } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()
  const role = user?.role ?? 'STAFF'

  const [selectedProviderId, setSelectedProviderId] = useState(paramProviderId ?? '')
  const [activeFilter, setActiveFilter] = useState<'all' | 'true' | 'false'>('all')
  const [modalOpen, setModalOpen] = useState(false)
  const [editingSchedule, setEditingSchedule] =
    useState<ProviderScheduleResponse | null>(null)
  const [overlapError, setOverlapError] = useState<string | null>(null)
  const [statusTarget, setStatusTarget] = useState<ProviderScheduleResponse | null>(null)

  useEffect(() => {
    if (paramProviderId) {
      setSelectedProviderId(paramProviderId)
    }
  }, [paramProviderId])

  const canManage = role === 'ADMIN' || role === 'STAFF'

  const providersQuery = useQuery({
    queryKey: ['schedule-providers-select'],
    queryFn: () => clinicService.listProviders({ limit: 100 }),
    enabled: Boolean(user && canManage),
  })

  useEffect(() => {
    if (!selectedProviderId && providersQuery.data?.items.length) {
      setSelectedProviderId(providersQuery.data.items[0].id)
    }
  }, [selectedProviderId, providersQuery.data])

  const schedulesQuery = useQuery({
    queryKey: ['provider-schedules', selectedProviderId, activeFilter],
    queryFn: () =>
      adminService.listProviderSchedules(selectedProviderId, {
        is_active: activeFilter === 'all' ? undefined : activeFilter === 'true',
      }),
    enabled: Boolean(canManage && selectedProviderId),
  })

  const form = useForm<ScheduleFormInput, unknown, ScheduleFormOutput>({
    resolver: zodResolver(scheduleSchema),
    defaultValues: {
      day_of_week: 0,
      start_time: '08:00',
      end_time: '12:00',
      slot_duration_minutes: 20,
      effective_from: '',
      effective_until: '',
    },
  })

  const openCreateModal = () => {
    setEditingSchedule(null)
    setOverlapError(null)
    form.reset({
      day_of_week: 0,
      start_time: '08:00',
      end_time: '12:00',
      slot_duration_minutes: 20,
      effective_from: '',
      effective_until: '',
    })
    setModalOpen(true)
  }

  const openEditModal = (sched: ProviderScheduleResponse) => {
    setEditingSchedule(sched)
    setOverlapError(null)
    form.reset({
      day_of_week: sched.day_of_week,
      start_time: formatTimeHm(sched.start_time),
      end_time: formatTimeHm(sched.end_time),
      slot_duration_minutes: sched.slot_duration_minutes,
      effective_from: sched.effective_from ?? '',
      effective_until: sched.effective_until ?? '',
    })
    setModalOpen(true)
  }

  const invalidateSchedules = () => {
    void queryClient.invalidateQueries({
      queryKey: ['provider-schedules', selectedProviderId],
    })
  }

  const saveMutation = useMutation({
    mutationFn: async (vals: ScheduleFormOutput) => {
      const payload = {
        day_of_week: vals.day_of_week,
        start_time: normalizeTimeToHms(vals.start_time),
        end_time: normalizeTimeToHms(vals.end_time),
        slot_duration_minutes: vals.slot_duration_minutes,
        effective_from: vals.effective_from?.trim() || null,
        effective_until: vals.effective_until?.trim() || null,
      }
      if (editingSchedule) {
        return adminService.updateProviderSchedule(
          selectedProviderId,
          editingSchedule.id,
          payload,
        )
      }
      return adminService.createProviderSchedule(selectedProviderId, payload)
    },
    onSuccess: (saved) => {
      setModalOpen(false)
      invalidateSchedules()
      showToast({
        variant: 'success',
        title: editingSchedule ? 'Schedule updated' : 'Schedule created',
        description: `${getWeekdayName(saved.day_of_week)} ${formatTimeHm(saved.start_time)}–${formatTimeHm(saved.end_time)} (Africa/Addis_Ababa).`,
      })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Unable to save schedule',
        description: getErrorMessage(err),
      })
    },
  })

  const statusMutation = useMutation({
    mutationFn: ({ scheduleId, isActive }: { scheduleId: string; isActive: boolean }) =>
      adminService.setProviderScheduleStatus(selectedProviderId, scheduleId, {
        is_active: isActive,
      }),
    onSuccess: (updated) => {
      setStatusTarget(null)
      invalidateSchedules()
      showToast({
        variant: 'success',
        title: `Schedule ${updated.is_active ? 'activated' : 'deactivated'}`,
        description: `${getWeekdayName(updated.day_of_week)} window updated.`,
      })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Status update failed',
        description: getErrorMessage(err),
      })
    },
  })

  const handleSubmitSchedule = (vals: ScheduleFormOutput) => {
    setOverlapError(null)
    const existing = schedulesQuery.data ?? []
    const conflict = findOverlappingSchedule(
      existing,
      {
        day_of_week: vals.day_of_week,
        start_time: vals.start_time,
        end_time: vals.end_time,
      },
      editingSchedule?.id,
    )
    if (conflict) {
      setOverlapError(
        `Overlaps with an existing active ${getWeekdayName(conflict.day_of_week)} window (${formatTimeHm(conflict.start_time)}–${formatTimeHm(conflict.end_time)}).`,
      )
      return
    }
    saveMutation.mutate(vals)
  }

  if (!canManage) {
    return (
      <div>
        <PageHeader
          title="Provider Schedules"
          breadcrumbs={[
            { label: 'Dashboard', to: '/dashboard' },
            { label: 'Providers', to: '/providers' },
            { label: 'Schedules' },
          ]}
        />
        <UnauthorizedState
          title="Schedule Management Restricted"
          message="Backend endpoints under /api/v1/admin/providers/{provider_id}/schedules are restricted to ADMIN and facility-assigned STAFF users."
        />
      </div>
    )
  }

  const columns: TableColumn<ProviderScheduleResponse>[] = [
    {
      key: 'day',
      header: 'Working Day',
      render: (s) => (
        <span className="font-semibold text-slate-900">{getWeekdayName(s.day_of_week)}</span>
      ),
    },
    {
      key: 'hours',
      header: 'Clinic Hours (Africa/Addis_Ababa)',
      render: (s) => (
        <span className="font-medium text-slate-800">
          {formatTimeHm(s.start_time)} – {formatTimeHm(s.end_time)}
        </span>
      ),
    },
    {
      key: 'slot',
      header: 'Slot Length',
      render: (s) => `${s.slot_duration_minutes} min`,
    },
    {
      key: 'effective',
      header: 'Effective Dates',
      render: (s) =>
        s.effective_from || s.effective_until
          ? `${s.effective_from ?? 'Start'} → ${s.effective_until ?? 'Open'}`
          : 'Recurring Weekly',
    },
    {
      key: 'status',
      header: 'Status',
      render: (s) => (
        <span
          className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium ${
            s.is_active
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-slate-200 bg-slate-100 text-slate-600'
          }`}
        >
          {s.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (s) => (
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => openEditModal(s)}
            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Edit3 className="h-3.5 w-3.5" />
            Edit
          </button>
          <button
            type="button"
            onClick={() => setStatusTarget(s)}
            className={`rounded-md border px-2.5 py-1 text-xs font-medium ${
              s.is_active
                ? 'border-red-200 bg-red-50 text-red-700 hover:bg-red-100'
                : 'border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100'
            }`}
          >
            {s.is_active ? 'Deactivate' : 'Activate'}
          </button>
        </div>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        title="Provider Schedule Management"
        description="Configure recurring weekly clinic hours in Africa/Addis_Ababa (UTC+03:00)"
        breadcrumbs={[
          { label: 'Dashboard', to: '/dashboard' },
          { label: 'Providers', to: '/providers' },
          { label: 'Schedules' },
        ]}
        actions={
          <>
            <button
              type="button"
              disabled={!selectedProviderId}
              onClick={openCreateModal}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-800 px-3.5 py-2 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              New Schedule Window
            </button>
            <button
              type="button"
              disabled={!selectedProviderId}
              onClick={() => void schedulesQuery.refetch()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-4 w-4" />
              Refresh
            </button>
          </>
        }
      />

      <div className="mb-5 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2">
        <div>
          <label htmlFor="sched-provider" className="block text-xs font-medium text-slate-600">
            Select Provider
          </label>
          <select
            id="sched-provider"
            value={selectedProviderId}
            onChange={(e) => setSelectedProviderId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Choose a provider...</option>
            {providersQuery.data?.items.map((p) => (
              <option key={p.id} value={p.id}>
                {p.full_name} — {p.department_name} ({p.facility_name})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="sched-active" className="block text-xs font-medium text-slate-600">
            Window Status
          </label>
          <select
            id="sched-active"
            value={activeFilter}
            onChange={(e) => setActiveFilter(e.target.value as 'all' | 'true' | 'false')}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="all">All Schedule Windows</option>
            <option value="true">Active Only</option>
            <option value="false">Inactive Only</option>
          </select>
        </div>
      </div>

      <DataTable
        columns={columns}
        data={schedulesQuery.data ?? []}
        getRowKey={(s) => s.id}
        isLoading={providersQuery.isLoading || schedulesQuery.isLoading}
        errorMessage={
          schedulesQuery.isError ? getErrorMessage(schedulesQuery.error) : null
        }
        onRetry={() => void schedulesQuery.refetch()}
        emptyTitle="No schedule windows configured"
        emptyDescription="Add a recurring weekly clinic window for this provider. Hard deletion is not supported on backend; deactivate windows to disable booking."
      />

      {/* Create / Edit Schedule Modal */}
      {modalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="schedule-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between">
              <div>
                <h2 id="schedule-modal-title" className="text-lg font-semibold text-slate-900">
                  {editingSchedule ? 'Edit Schedule Window' : 'Create Schedule Window'}
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Times use Africa/Addis_Ababa clinic local hours.
                </p>
              </div>
              <button
                type="button"
                aria-label="Close schedule modal"
                onClick={() => setModalOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {overlapError && (
              <div
                role="alert"
                className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-800"
              >
                {overlapError}
              </div>
            )}

            <form
              onSubmit={form.handleSubmit(handleSubmitSchedule)}
              className="mt-4 space-y-3.5"
            >
              <div>
                <label htmlFor="sched-day" className="block text-xs font-medium text-slate-700">
                  Working Day *
                </label>
                <select
                  id="sched-day"
                  {...form.register('day_of_week')}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {WEEKDAYS.map((name, idx) => (
                    <option key={name} value={idx}>
                      {name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="sched-start" className="block text-xs font-medium text-slate-700">
                    Start Time *
                  </label>
                  <input
                    id="sched-start"
                    type="time"
                    {...form.register('start_time')}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  {form.formState.errors.start_time && (
                    <p className="mt-1 text-xs text-red-600">
                      {form.formState.errors.start_time.message}
                    </p>
                  )}
                </div>

                <div>
                  <label htmlFor="sched-end" className="block text-xs font-medium text-slate-700">
                    End Time *
                  </label>
                  <input
                    id="sched-end"
                    type="time"
                    {...form.register('end_time')}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  {form.formState.errors.end_time && (
                    <p className="mt-1 text-xs text-red-600">
                      {form.formState.errors.end_time.message}
                    </p>
                  )}
                </div>
              </div>

              <div>
                <label htmlFor="sched-duration" className="block text-xs font-medium text-slate-700">
                  Slot Duration (minutes, 5–240) *
                </label>
                <input
                  id="sched-duration"
                  type="number"
                  min={5}
                  max={240}
                  {...form.register('slot_duration_minutes')}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                {form.formState.errors.slot_duration_minutes && (
                  <p className="mt-1 text-xs text-red-600">
                    {form.formState.errors.slot_duration_minutes.message}
                  </p>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="sched-from" className="block text-xs font-medium text-slate-700">
                    Effective From
                  </label>
                  <input
                    id="sched-from"
                    type="date"
                    {...form.register('effective_from')}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="sched-until" className="block text-xs font-medium text-slate-700">
                    Effective Until
                  </label>
                  <input
                    id="sched-until"
                    type="date"
                    {...form.register('effective_until')}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  {form.formState.errors.effective_until && (
                    <p className="mt-1 text-xs text-red-600">
                      {form.formState.errors.effective_until.message}
                    </p>
                  )}
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saveMutation.isPending}
                  className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-60"
                >
                  {saveMutation.isPending
                    ? 'Saving...'
                    : editingSchedule
                      ? 'Save Changes'
                      : 'Create Schedule'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Soft Deactivate / Activate Confirmation */}
      <ConfirmDialog
        open={Boolean(statusTarget)}
        title={`${statusTarget?.is_active ? 'Deactivate' : 'Activate'} Schedule Window?`}
        description="Deactivating a schedule prevents future appointment bookings in this time window while keeping historical records intact."
        confirmTone={statusTarget?.is_active ? 'danger' : 'primary'}
        reasonLabel=""
        isSubmitting={statusMutation.isPending}
        onCancel={() => setStatusTarget(null)}
        onConfirm={() => {
          if (!statusTarget) return
          statusMutation.mutate({
            scheduleId: statusTarget.id,
            isActive: !statusTarget.is_active,
          })
        }}
      />
    </div>
  )
}
