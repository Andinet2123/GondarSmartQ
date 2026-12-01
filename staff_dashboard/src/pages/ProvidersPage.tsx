import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Building2, CalendarDays, Eye, Plus, RefreshCw, X } from 'lucide-react'
import { useAuth } from '../features/auth/authContextStore'
import { useToast } from '../features/auth/toastContextStore'
import { clinicService } from '../services/clinicService'
import { adminService } from '../services/adminService'
import { PageHeader } from '../components/PageHeader'
import { DataTable, type TableColumn } from '../components/DataTable'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { ServiceTypeBadge } from '../components/StatusBadge'
import { formatClinicDateTime } from '../utils/datetime'
import { getErrorMessage } from '../utils/error'
import type { ProviderResponse } from '../types/api'

const createProviderSchema = z.object({
  user_id: z.string().min(1, 'Select a PROVIDER user account.'),
  facility_id: z.string().min(1, 'Select a facility.'),
  department_id: z.string().min(1, 'Select a department.'),
})

type CreateProviderValues = z.infer<typeof createProviderSchema>

export function ProvidersPage() {
  const { user } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()
  const role = user?.role ?? 'STAFF'
  const isAdmin = role === 'ADMIN'
  const canManageSchedules = role === 'ADMIN' || role === 'STAFF'

  const [search, setSearch] = useState('')
  const [facilityFilter, setFacilityFilter] = useState('')
  const [departmentFilter, setDepartmentFilter] = useState('')
  const [activeFilter, setActiveFilter] = useState<'all' | 'true' | 'false'>('all')
  const [skip, setSkip] = useState(0)
  const limit = 20

  const [detailProviderId, setDetailProviderId] = useState<string | null>(null)
  const [createOpen, setCreateOpen] = useState(false)
  const [reassignTarget, setReassignTarget] = useState<ProviderResponse | null>(null)
  const [reassignFacilityId, setReassignFacilityId] = useState('')
  const [reassignDeptId, setReassignDeptId] = useState('')
  const [statusTarget, setStatusTarget] = useState<ProviderResponse | null>(null)

  const providersQuery = useQuery({
    queryKey: [
      'providers-directory',
      search,
      facilityFilter,
      departmentFilter,
      activeFilter,
      skip,
    ],
    queryFn: () =>
      clinicService.listProviders({
        skip,
        limit,
        search: search.trim() || undefined,
        facility_id: facilityFilter || undefined,
        department_id: departmentFilter || undefined,
        is_active:
          activeFilter === 'all' ? undefined : activeFilter === 'true',
      }),
    enabled: Boolean(user),
  })

  const facilitiesQuery = useQuery({
    queryKey: ['filter-facilities'],
    queryFn: () => clinicService.listFacilities({ limit: 100 }),
    enabled: Boolean(user),
  })

  const departmentsFilterQuery = useQuery({
    queryKey: ['filter-departments', facilityFilter],
    queryFn: () =>
      clinicService.listDepartments({
        facility_id: facilityFilter || undefined,
        limit: 100,
      }),
    enabled: Boolean(user),
  })

  const detailQuery = useQuery({
    queryKey: ['provider-detail', detailProviderId],
    queryFn: () => clinicService.getProvider(detailProviderId!),
    enabled: Boolean(detailProviderId),
  })

  const detailServicesQuery = useQuery({
    queryKey: ['provider-dept-services', detailQuery.data?.department_id],
    queryFn: () =>
      clinicService.listServices({
        department_id: detailQuery.data!.department_id,
        limit: 50,
      }),
    enabled: Boolean(detailQuery.data?.department_id),
  })

  // ADMIN-only queries for assigning PROVIDER users
  const providerUsersQuery = useQuery({
    queryKey: ['admin-provider-users'],
    queryFn: () =>
      adminService.listUsers({ role: 'PROVIDER', is_active: true, limit: 100 }),
    enabled: Boolean(isAdmin && createOpen),
  })

  const createForm = useForm<CreateProviderValues>({
    resolver: zodResolver(createProviderSchema),
    defaultValues: { user_id: '', facility_id: '', department_id: '' },
  })
  const createFacilityId = createForm.watch('facility_id')

  const createDepartmentsQuery = useQuery({
    queryKey: ['create-provider-depts', createFacilityId],
    queryFn: () =>
      clinicService.listDepartments({
        facility_id: createFacilityId,
        is_active: true,
        limit: 100,
      }),
    enabled: Boolean(isAdmin && createOpen && createFacilityId),
  })

  const reassignDepartmentsQuery = useQuery({
    queryKey: ['reassign-provider-depts', reassignFacilityId],
    queryFn: () =>
      clinicService.listDepartments({
        facility_id: reassignFacilityId || undefined,
        is_active: true,
        limit: 100,
      }),
    enabled: Boolean(isAdmin && reassignTarget),
  })

  const invalidateProviders = () => {
    void queryClient.invalidateQueries({ queryKey: ['providers-directory'] })
    void queryClient.invalidateQueries({ queryKey: ['provider-detail'] })
  }

  const createMutation = useMutation({
    mutationFn: (vals: CreateProviderValues) =>
      adminService.createProvider({
        user_id: vals.user_id,
        department_id: vals.department_id,
      }),
    onSuccess: (created) => {
      setCreateOpen(false)
      createForm.reset()
      invalidateProviders()
      showToast({
        variant: 'success',
        title: `Provider assigned: ${created.full_name}`,
        description: `${created.department_name} (${created.facility_name})`,
      })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Provider creation failed',
        description: getErrorMessage(err),
      })
    },
  })

  const reassignMutation = useMutation({
    mutationFn: ({ providerId, departmentId }: { providerId: string; departmentId: string }) =>
      adminService.updateProviderDepartment(providerId, { department_id: departmentId }),
    onSuccess: (updated) => {
      setReassignTarget(null)
      invalidateProviders()
      showToast({
        variant: 'success',
        title: `Reassigned ${updated.full_name}`,
        description: `Moved to ${updated.department_name} (${updated.facility_name}).`,
      })
    },
    onError: (err) => {
      showToast({
        variant: 'error',
        title: 'Reassignment failed',
        description: getErrorMessage(err),
      })
    },
  })

  const statusMutation = useMutation({
    mutationFn: ({ providerId, isActive }: { providerId: string; isActive: boolean }) =>
      adminService.setProviderStatus(providerId, { is_active: isActive }),
    onSuccess: (updated) => {
      setStatusTarget(null)
      invalidateProviders()
      showToast({
        variant: 'success',
        title: `Provider ${updated.is_active ? 'activated' : 'deactivated'}`,
        description: `${updated.full_name} is now ${updated.is_active ? 'active' : 'inactive'}.`,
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

  const providers = providersQuery.data?.items ?? []
  const total = providersQuery.data?.total ?? 0

  const columns: TableColumn<ProviderResponse>[] = [
    {
      key: 'name',
      header: 'Provider',
      render: (p) => (
        <div>
          <p className="font-semibold text-slate-900">{p.full_name}</p>
          <p className="text-xs text-slate-500">Added {formatClinicDateTime(p.created_at)}</p>
        </div>
      ),
    },
    {
      key: 'department',
      header: 'Department & Facility',
      render: (p) => (
        <div>
          <p className="font-medium text-slate-800">{p.department_name}</p>
          <p className="text-xs text-slate-500">{p.facility_name}</p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (p) => (
        <span
          className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium ${
            p.is_active
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-slate-200 bg-slate-100 text-slate-600'
          }`}
        >
          {p.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (p) => (
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setDetailProviderId(p.id)}
            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Eye className="h-3.5 w-3.5" />
            Details
          </button>

          {canManageSchedules && (
            <Link
              to={`/providers/${p.id}/schedules`}
              className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-900 hover:bg-emerald-100"
            >
              <CalendarDays className="h-3.5 w-3.5" />
              Schedules
            </Link>
          )}

          {isAdmin && (
            <>
              <button
                type="button"
                onClick={() => {
                  setReassignTarget(p)
                  setReassignFacilityId(p.facility_id)
                  setReassignDeptId(p.department_id)
                }}
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Building2 className="h-3.5 w-3.5" />
                Department
              </button>
              <button
                type="button"
                onClick={() => setStatusTarget(p)}
                className={`rounded-md border px-2.5 py-1 text-xs font-medium ${
                  p.is_active
                    ? 'border-red-200 bg-red-50 text-red-700 hover:bg-red-100'
                    : 'border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100'
                }`}
              >
                {p.is_active ? 'Deactivate' : 'Activate'}
              </button>
            </>
          )}
        </div>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        title="Provider Management"
        description="Facility-scoped providers, department service mappings, and weekly schedules"
        breadcrumbs={[{ label: 'Dashboard', to: '/dashboard' }, { label: 'Providers' }]}
        actions={
          <>
            {isAdmin && (
              <button
                type="button"
                onClick={() => setCreateOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-800 px-3.5 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
              >
                <Plus className="h-4 w-4" />
                Assign Provider
              </button>
            )}
            <button
              type="button"
              onClick={() => void providersQuery.refetch()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-4 w-4" />
              Refresh
            </button>
          </>
        }
      />

      {/* Search & Filters */}
      <div className="mb-5 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <label htmlFor="prov-search" className="block text-xs font-medium text-slate-600">
            Provider Name
          </label>
          <input
            id="prov-search"
            type="text"
            placeholder="Search by full name..."
            value={search}
            onChange={(e) => {
              setSkip(0)
              setSearch(e.target.value)
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="prov-fac" className="block text-xs font-medium text-slate-600">
            Facility
          </label>
          <select
            id="prov-fac"
            value={facilityFilter}
            onChange={(e) => {
              setSkip(0)
              setFacilityFilter(e.target.value)
              setDepartmentFilter('')
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Authorized Facilities</option>
            {facilitiesQuery.data?.items.map((f) => (
              <option key={f.id} value={f.id}>
                {f.facility_name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="prov-dept" className="block text-xs font-medium text-slate-600">
            Department
          </label>
          <select
            id="prov-dept"
            value={departmentFilter}
            onChange={(e) => {
              setSkip(0)
              setDepartmentFilter(e.target.value)
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Departments</option>
            {departmentsFilterQuery.data?.items.map((d) => (
              <option key={d.id} value={d.id}>
                {d.department_name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="prov-active" className="block text-xs font-medium text-slate-600">
            Status {role !== 'ADMIN' && '(Admin filter only)'}
          </label>
          <select
            id="prov-active"
            disabled={!isAdmin}
            value={activeFilter}
            onChange={(e) => {
              setSkip(0)
              setActiveFilter(e.target.value as 'all' | 'true' | 'false')
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-100"
          >
            <option value="all">All Statuses</option>
            <option value="true">Active Only</option>
            <option value="false">Inactive Only</option>
          </select>
        </div>
      </div>

      <DataTable
        columns={columns}
        data={providers}
        getRowKey={(p) => p.id}
        isLoading={providersQuery.isLoading}
        errorMessage={
          providersQuery.isError ? getErrorMessage(providersQuery.error) : null
        }
        onRetry={() => void providersQuery.refetch()}
        emptyTitle="No providers match the filter"
        emptyDescription="Adjust filters or, if you are an ADMIN, assign a PROVIDER user to a department."
      />

      {total > limit && (
        <div className="mt-4 flex items-center justify-between text-xs text-slate-600">
          <span>
            Showing {skip + 1}–{Math.min(skip + limit, total)} of {total} providers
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

      {/* Provider Details Modal */}
      {detailProviderId && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="provider-detail-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between">
              <h2 id="provider-detail-title" className="text-lg font-semibold text-slate-900">
                Provider Details
              </h2>
              <button
                type="button"
                aria-label="Close provider details"
                onClick={() => setDetailProviderId(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {detailQuery.isLoading ? (
              <p className="mt-4 text-sm text-slate-600">Loading provider record...</p>
            ) : detailQuery.isError ? (
              <p className="mt-4 text-sm text-red-700">{getErrorMessage(detailQuery.error)}</p>
            ) : detailQuery.data ? (
              <div className="mt-4 space-y-4 text-sm">
                <dl className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Full Name</dt>
                    <dd className="font-semibold text-slate-900">{detailQuery.data.full_name}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Facility</dt>
                    <dd className="font-medium text-slate-900">{detailQuery.data.facility_name}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Department</dt>
                    <dd className="font-medium text-slate-900">{detailQuery.data.department_name}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Status</dt>
                    <dd className="font-medium text-slate-900">
                      {detailQuery.data.is_active ? 'Active' : 'Inactive'}
                    </dd>
                  </div>
                </dl>

                <div>
                  <h3 className="text-xs font-semibold tracking-wide text-slate-600 uppercase">
                    Services in Assigned Department
                  </h3>
                  <p className="mt-0.5 text-xs text-slate-500">
                    On the backend, services are bound to departments rather than individual providers.
                  </p>
                  {detailServicesQuery.isLoading ? (
                    <p className="mt-2 text-xs text-slate-500">Loading services...</p>
                  ) : detailServicesQuery.data?.items.length ? (
                    <ul className="mt-2 space-y-1.5">
                      {detailServicesQuery.data.items.map((svc) => (
                        <li
                          key={svc.id}
                          className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs"
                        >
                          <span className="font-medium text-slate-800">{svc.service_name}</span>
                          <div className="flex items-center gap-2">
                            <ServiceTypeBadge serviceType={svc.service_type} />
                            <span className="text-slate-500">
                              {svc.average_consultation_minutes} min
                            </span>
                          </div>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-xs text-slate-500">No services in this department.</p>
                  )}
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}

      {/* ADMIN: Assign Provider User to Department */}
      {isAdmin && createOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="assign-provider-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-start justify-between">
              <div>
                <h2 id="assign-provider-title" className="text-lg font-semibold text-slate-900">
                  Assign Provider to Department
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Links an existing active PROVIDER user via POST /admin/providers.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                aria-label="Close modal"
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form
              onSubmit={createForm.handleSubmit((vals) => createMutation.mutate(vals))}
              className="mt-4 space-y-3.5"
            >
              <div>
                <label className="block text-xs font-medium text-slate-700">
                  PROVIDER Account *
                </label>
                <select
                  {...createForm.register('user_id')}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Select user...</option>
                  {providerUsersQuery.data?.items.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.full_name} ({u.phone_number})
                    </option>
                  ))}
                </select>
                {createForm.formState.errors.user_id && (
                  <p className="mt-1 text-xs text-red-600">
                    {createForm.formState.errors.user_id.message}
                  </p>
                )}
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Facility *
                </label>
                <select
                  {...createForm.register('facility_id', {
                    onChange: () => createForm.setValue('department_id', ''),
                  })}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Select facility...</option>
                  {facilitiesQuery.data?.items
                    .filter((f) => f.is_active)
                    .map((f) => (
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
                  disabled={!createFacilityId}
                  {...createForm.register('department_id')}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-100"
                >
                  <option value="">Select department...</option>
                  {createDepartmentsQuery.data?.items.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.department_name}
                    </option>
                  ))}
                </select>
                {createForm.formState.errors.department_id && (
                  <p className="mt-1 text-xs text-red-600">
                    {createForm.formState.errors.department_id.message}
                  </p>
                )}
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setCreateOpen(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createMutation.isPending}
                  className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-60"
                >
                  {createMutation.isPending ? 'Assigning...' : 'Assign Provider'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ADMIN: Reassign Provider Department */}
      {isAdmin && reassignTarget && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="reassign-provider-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <h2 id="reassign-provider-title" className="text-lg font-semibold text-slate-900">
              Reassign Department — {reassignTarget.full_name}
            </h2>
            <div className="mt-4 space-y-3.5">
              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Target Facility
                </label>
                <select
                  value={reassignFacilityId}
                  onChange={(e) => {
                    setReassignFacilityId(e.target.value)
                    setReassignDeptId('')
                  }}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {facilitiesQuery.data?.items
                    .filter((f) => f.is_active)
                    .map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.facility_name}
                      </option>
                    ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Target Department
                </label>
                <select
                  value={reassignDeptId}
                  onChange={(e) => setReassignDeptId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Select department...</option>
                  {reassignDepartmentsQuery.data?.items.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.department_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setReassignTarget(null)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={!reassignDeptId || reassignMutation.isPending}
                  onClick={() =>
                    reassignMutation.mutate({
                      providerId: reassignTarget.id,
                      departmentId: reassignDeptId,
                    })
                  }
                  className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-60"
                >
                  {reassignMutation.isPending ? 'Saving...' : 'Save Department'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ADMIN: Confirm Provider Status Toggle */}
      <ConfirmDialog
        open={Boolean(statusTarget)}
        title={`${statusTarget?.is_active ? 'Deactivate' : 'Activate'} ${statusTarget?.full_name ?? ''}?`}
        description="Providers cannot accept new appointments while inactive. Soft deactivation preserves historical records."
        confirmTone={statusTarget?.is_active ? 'danger' : 'primary'}
        reasonLabel=""
        isSubmitting={statusMutation.isPending}
        onCancel={() => setStatusTarget(null)}
        onConfirm={() => {
          if (!statusTarget) return
          statusMutation.mutate({
            providerId: statusTarget.id,
            isActive: !statusTarget.is_active,
          })
        }}
      />
    </div>
  )
}
