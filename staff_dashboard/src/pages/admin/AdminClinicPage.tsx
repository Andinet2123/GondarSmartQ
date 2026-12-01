import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Edit3, Plus, Stethoscope, X } from 'lucide-react'
import { useToast } from '../../features/auth/toastContextStore'
import { clinicService } from '../../services/clinicService'
import { adminService } from '../../services/adminService'
import { PageHeader } from '../../components/PageHeader'
import { DataTable, type TableColumn } from '../../components/DataTable'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ServiceTypeBadge } from '../../components/StatusBadge'
import { getErrorMessage } from '../../utils/error'
import type {
  DepartmentResponse,
  FacilityResponse,
  ServiceResponse,
  ServiceType,
} from '../../types/api'

type AdminClinicTab = 'facilities' | 'departments' | 'services'

const facilitySchema = z.object({
  facility_name: z.string().trim().min(2, 'Facility name min 2 chars').max(200),
  address: z.string().trim().min(2, 'Address min 2 chars').max(255),
  contact_phone: z.string().trim().min(9, 'Valid phone required').max(25),
})

const departmentSchema = z.object({
  facility_id: z.string().min(1, 'Select a facility'),
  department_name: z.string().trim().min(2, 'Department name min 2 chars').max(150),
  description: z.string().max(1000).optional(),
})

const serviceSchema = z.object({
  department_id: z.string().min(1, 'Select a department'),
  service_name: z.string().trim().min(2, 'Service name min 2 chars').max(150),
  service_type: z.enum(['GENERAL', 'PEDIATRIC', 'MATERNITY', 'EMERGENCY']),
  average_consultation_minutes: z.coerce
    .number()
    .gt(0, 'Must be > 0')
    .max(240, 'Maximum 240 minutes'),
})

type FacilityFormValues = z.infer<typeof facilitySchema>
type DepartmentFormValues = z.infer<typeof departmentSchema>
type ServiceFormInput = z.input<typeof serviceSchema>
type ServiceFormOutput = z.output<typeof serviceSchema>

export function AdminClinicPage() {
  const { showToast } = useToast()
  const queryClient = useQueryClient()

  const [tab, setTab] = useState<AdminClinicTab>('facilities')
  const [search, setSearch] = useState('')
  const [facilityFilter, setFacilityFilter] = useState('')
  const [serviceTypeFilter, setServiceTypeFilter] = useState<'' | ServiceType>('')

  const [facilityModal, setFacilityModal] = useState<{
    open: boolean
    editing: FacilityResponse | null
  }>({ open: false, editing: null })
  const [deptModal, setDeptModal] = useState<{
    open: boolean
    editing: DepartmentResponse | null
  }>({ open: false, editing: null })
  const [svcModal, setSvcModal] = useState<{
    open: boolean
    editing: ServiceResponse | null
  }>({ open: false, editing: null })

  const [statusTarget, setStatusTarget] = useState<{
    kind: 'facility' | 'department' | 'service'
    id: string
    label: string
    currentlyActive: boolean
  } | null>(null)

  const facilitiesQuery = useQuery({
    queryKey: ['admin-facilities', search],
    queryFn: () =>
      clinicService.listFacilities({
        limit: 100,
        search: tab === 'facilities' && search.trim() ? search.trim() : undefined,
      }),
  })

  const departmentsQuery = useQuery({
    queryKey: ['admin-departments', facilityFilter, search, tab],
    queryFn: () =>
      clinicService.listDepartments({
        limit: 100,
        facility_id: facilityFilter || undefined,
        search: tab === 'departments' && search.trim() ? search.trim() : undefined,
      }),
  })

  const servicesQuery = useQuery({
    queryKey: ['admin-services', facilityFilter, serviceTypeFilter, search, tab],
    queryFn: () =>
      clinicService.listServices({
        limit: 100,
        facility_id: facilityFilter || undefined,
        service_type: serviceTypeFilter || undefined,
        search: tab === 'services' && search.trim() ? search.trim() : undefined,
      }),
    enabled: tab === 'services',
  })

  const facilityForm = useForm<FacilityFormValues>({
    resolver: zodResolver(facilitySchema),
    defaultValues: { facility_name: '', address: '', contact_phone: '' },
  })
  const deptForm = useForm<DepartmentFormValues>({
    resolver: zodResolver(departmentSchema),
    defaultValues: { facility_id: '', department_name: '', description: '' },
  })
  const svcForm = useForm<ServiceFormInput, unknown, ServiceFormOutput>({
    resolver: zodResolver(serviceSchema),
    defaultValues: {
      department_id: '',
      service_name: '',
      service_type: 'GENERAL',
      average_consultation_minutes: 15,
    },
  })

  const invalidateAll = () => {
    void queryClient.invalidateQueries({ queryKey: ['admin-facilities'] })
    void queryClient.invalidateQueries({ queryKey: ['admin-departments'] })
    void queryClient.invalidateQueries({ queryKey: ['admin-services'] })
    void queryClient.invalidateQueries({ queryKey: ['dashboard-facilities'] })
  }

  const facilityMutation = useMutation({
    mutationFn: (vals: FacilityFormValues) =>
      facilityModal.editing
        ? adminService.updateFacility(facilityModal.editing.id, vals)
        : adminService.createFacility(vals),
    onSuccess: (res) => {
      setFacilityModal({ open: false, editing: null })
      invalidateAll()
      showToast({ variant: 'success', title: `Saved facility: ${res.facility_name}` })
    },
    onError: (err) =>
      showToast({
        variant: 'error',
        title: 'Facility save failed',
        description: getErrorMessage(err),
      }),
  })

  const deptMutation = useMutation({
    mutationFn: (vals: DepartmentFormValues) =>
      deptModal.editing
        ? adminService.updateDepartment(deptModal.editing.id, {
            department_name: vals.department_name,
            description: vals.description || null,
          })
        : adminService.createDepartment({
            facility_id: vals.facility_id,
            department_name: vals.department_name,
            description: vals.description || null,
          }),
    onSuccess: (res) => {
      setDeptModal({ open: false, editing: null })
      invalidateAll()
      showToast({ variant: 'success', title: `Saved department: ${res.department_name}` })
    },
    onError: (err) =>
      showToast({
        variant: 'error',
        title: 'Department save failed',
        description: getErrorMessage(err),
      }),
  })

  const svcMutation = useMutation({
    mutationFn: (vals: ServiceFormOutput) =>
      svcModal.editing
        ? adminService.updateService(svcModal.editing.id, {
            service_name: vals.service_name,
            service_type: vals.service_type,
            average_consultation_minutes: vals.average_consultation_minutes,
          })
        : adminService.createService(vals),
    onSuccess: (res) => {
      setSvcModal({ open: false, editing: null })
      invalidateAll()
      showToast({ variant: 'success', title: `Saved service: ${res.service_name}` })
    },
    onError: (err) =>
      showToast({
        variant: 'error',
        title: 'Service save failed',
        description: getErrorMessage(err),
      }),
  })

  const statusMutation = useMutation({
    mutationFn: async () => {
      if (!statusTarget) return
      const payload = { is_active: !statusTarget.currentlyActive }
      if (statusTarget.kind === 'facility') {
        return adminService.setFacilityStatus(statusTarget.id, payload)
      }
      if (statusTarget.kind === 'department') {
        return adminService.setDepartmentStatus(statusTarget.id, payload)
      }
      return adminService.setServiceStatus(statusTarget.id, payload)
    },
    onSuccess: () => {
      setStatusTarget(null)
      invalidateAll()
      showToast({ variant: 'success', title: 'Status updated' })
    },
    onError: (err) =>
      showToast({
        variant: 'error',
        title: 'Status change failed',
        description: getErrorMessage(err),
      }),
  })

  const facilityNameMap = new Map(
    (facilitiesQuery.data?.items ?? []).map((f) => [f.id, f.facility_name]),
  )
  const deptNameMap = new Map(
    (departmentsQuery.data?.items ?? []).map((d) => [d.id, d.department_name]),
  )

  const facilityColumns: TableColumn<FacilityResponse>[] = [
    {
      key: 'name',
      header: 'Facility',
      render: (f) => <span className="font-semibold text-slate-900">{f.facility_name}</span>,
    },
    { key: 'address', header: 'Address', render: (f) => f.address },
    { key: 'phone', header: 'Contact Phone', render: (f) => f.contact_phone },
    {
      key: 'status',
      header: 'Status',
      render: (f) => (
        <span
          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
            f.is_active ? 'bg-emerald-50 text-emerald-800' : 'bg-slate-100 text-slate-600'
          }`}
        >
          {f.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (f) => (
        <div className="flex gap-1.5">
          <button
            type="button"
            onClick={() => {
              facilityForm.reset({
                facility_name: f.facility_name,
                address: f.address,
                contact_phone: f.contact_phone,
              })
              setFacilityModal({ open: true, editing: f })
            }}
            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Edit3 className="h-3.5 w-3.5" />
            Edit
          </button>
          <button
            type="button"
            onClick={() =>
              setStatusTarget({
                kind: 'facility',
                id: f.id,
                label: f.facility_name,
                currentlyActive: f.is_active,
              })
            }
            className={`rounded-md border px-2.5 py-1 text-xs font-medium ${
              f.is_active
                ? 'border-red-200 bg-red-50 text-red-700'
                : 'border-emerald-200 bg-emerald-50 text-emerald-800'
            }`}
          >
            {f.is_active ? 'Deactivate' : 'Activate'}
          </button>
        </div>
      ),
    },
  ]

  const deptColumns: TableColumn<DepartmentResponse>[] = [
    {
      key: 'name',
      header: 'Department',
      render: (d) => (
        <div>
          <p className="font-semibold text-slate-900">{d.department_name}</p>
          {d.description && <p className="text-xs text-slate-500">{d.description}</p>}
        </div>
      ),
    },
    {
      key: 'facility',
      header: 'Facility',
      render: (d) => facilityNameMap.get(d.facility_id) ?? d.facility_id,
    },
    {
      key: 'status',
      header: 'Status',
      render: (d) => (
        <span
          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
            d.is_active ? 'bg-emerald-50 text-emerald-800' : 'bg-slate-100 text-slate-600'
          }`}
        >
          {d.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (d) => (
        <div className="flex gap-1.5">
          <button
            type="button"
            onClick={() => {
              deptForm.reset({
                facility_id: d.facility_id,
                department_name: d.department_name,
                description: d.description ?? '',
              })
              setDeptModal({ open: true, editing: d })
            }}
            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Edit3 className="h-3.5 w-3.5" />
            Edit
          </button>
          <button
            type="button"
            onClick={() =>
              setStatusTarget({
                kind: 'department',
                id: d.id,
                label: d.department_name,
                currentlyActive: d.is_active,
              })
            }
            className={`rounded-md border px-2.5 py-1 text-xs font-medium ${
              d.is_active
                ? 'border-red-200 bg-red-50 text-red-700'
                : 'border-emerald-200 bg-emerald-50 text-emerald-800'
            }`}
          >
            {d.is_active ? 'Deactivate' : 'Activate'}
          </button>
        </div>
      ),
    },
  ]

  const serviceColumns: TableColumn<ServiceResponse>[] = [
    {
      key: 'name',
      header: 'Service',
      render: (s) => <span className="font-semibold text-slate-900">{s.service_name}</span>,
    },
    {
      key: 'type',
      header: 'Type',
      render: (s) => <ServiceTypeBadge serviceType={s.service_type} />,
    },
    {
      key: 'dept',
      header: 'Department',
      render: (s) => deptNameMap.get(s.department_id) ?? s.department_id,
    },
    {
      key: 'duration',
      header: 'Avg Consult',
      render: (s) => `${s.average_consultation_minutes} min`,
    },
    {
      key: 'status',
      header: 'Status',
      render: (s) => (
        <span
          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
            s.is_active ? 'bg-emerald-50 text-emerald-800' : 'bg-slate-100 text-slate-600'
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
        <div className="flex gap-1.5">
          <button
            type="button"
            onClick={() => {
              svcForm.reset({
                department_id: s.department_id,
                service_name: s.service_name,
                service_type: s.service_type,
                average_consultation_minutes: s.average_consultation_minutes,
              })
              setSvcModal({ open: true, editing: s })
            }}
            className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Edit3 className="h-3.5 w-3.5" />
            Edit
          </button>
          <button
            type="button"
            onClick={() =>
              setStatusTarget({
                kind: 'service',
                id: s.id,
                label: s.service_name,
                currentlyActive: s.is_active,
              })
            }
            className={`rounded-md border px-2.5 py-1 text-xs font-medium ${
              s.is_active
                ? 'border-red-200 bg-red-50 text-red-700'
                : 'border-emerald-200 bg-emerald-50 text-emerald-800'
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
        title="Clinic Administration"
        description="ADMIN-only management for facilities, departments, and medical services (soft deactivation only; hard deletes not implemented)"
        breadcrumbs={[
          { label: 'Dashboard', to: '/dashboard' },
          { label: 'Clinic Administration' },
        ]}
        actions={
          <>
            <Link
              to="/providers"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <Stethoscope className="h-4 w-4" />
              Manage Providers
            </Link>
            <button
              type="button"
              onClick={() => {
                if (tab === 'facilities') {
                  facilityForm.reset({ facility_name: '', address: '', contact_phone: '' })
                  setFacilityModal({ open: true, editing: null })
                } else if (tab === 'departments') {
                  deptForm.reset({ facility_id: '', department_name: '', description: '' })
                  setDeptModal({ open: true, editing: null })
                } else {
                  svcForm.reset({
                    department_id: '',
                    service_name: '',
                    service_type: 'GENERAL',
                    average_consultation_minutes: 15,
                  })
                  setSvcModal({ open: true, editing: null })
                }
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-800 px-3.5 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
            >
              <Plus className="h-4 w-4" />
              New{' '}
              {tab === 'facilities'
                ? 'Facility'
                : tab === 'departments'
                  ? 'Department'
                  : 'Service'}
            </button>
          </>
        }
      />

      {/* Tabs */}
      <div className="mb-5 flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {(['facilities', 'departments', 'services'] as AdminClinicTab[]).map((key) => (
          <button
            key={key}
            type="button"
            onClick={() => {
              setTab(key)
              setSearch('')
            }}
            className={`rounded-lg px-4 py-2 text-sm font-semibold capitalize transition-colors ${
              tab === key
                ? 'bg-slate-900 text-white'
                : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            {key}
          </button>
        ))}
      </div>

      {/* Filters */}
      <div className="mb-5 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-3">
        <div>
          <label className="block text-xs font-medium text-slate-600">Search</label>
          <input
            type="text"
            placeholder={`Search ${tab}...`}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        {tab !== 'facilities' && (
          <div>
            <label className="block text-xs font-medium text-slate-600">Facility Filter</label>
            <select
              value={facilityFilter}
              onChange={(e) => setFacilityFilter(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Facilities</option>
              {facilitiesQuery.data?.items.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.facility_name}
                </option>
              ))}
            </select>
          </div>
        )}
        {tab === 'services' && (
          <div>
            <label className="block text-xs font-medium text-slate-600">Service Type</label>
            <select
              value={serviceTypeFilter}
              onChange={(e) => setServiceTypeFilter(e.target.value as '' | ServiceType)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Types</option>
              <option value="GENERAL">GENERAL</option>
              <option value="PEDIATRIC">PEDIATRIC</option>
              <option value="MATERNITY">MATERNITY</option>
              <option value="EMERGENCY">EMERGENCY</option>
            </select>
          </div>
        )}
      </div>

      {tab === 'facilities' && (
        <DataTable
          columns={facilityColumns}
          data={facilitiesQuery.data?.items ?? []}
          getRowKey={(f) => f.id}
          isLoading={facilitiesQuery.isLoading}
          errorMessage={
            facilitiesQuery.isError ? getErrorMessage(facilitiesQuery.error) : null
          }
          onRetry={() => void facilitiesQuery.refetch()}
        />
      )}

      {tab === 'departments' && (
        <DataTable
          columns={deptColumns}
          data={departmentsQuery.data?.items ?? []}
          getRowKey={(d) => d.id}
          isLoading={departmentsQuery.isLoading}
          errorMessage={
            departmentsQuery.isError ? getErrorMessage(departmentsQuery.error) : null
          }
          onRetry={() => void departmentsQuery.refetch()}
        />
      )}

      {tab === 'services' && (
        <DataTable
          columns={serviceColumns}
          data={servicesQuery.data?.items ?? []}
          getRowKey={(s) => s.id}
          isLoading={servicesQuery.isLoading}
          errorMessage={
            servicesQuery.isError ? getErrorMessage(servicesQuery.error) : null
          }
          onRetry={() => void servicesQuery.refetch()}
        />
      )}

      {/* Facility Modal */}
      {facilityModal.open && (
        <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900">
                {facilityModal.editing ? 'Edit Facility' : 'Create Facility'}
              </h2>
              <button type="button" onClick={() => setFacilityModal({ open: false, editing: null })}>
                <X className="h-4 w-4 text-slate-400" />
              </button>
            </div>
            <form
              onSubmit={facilityForm.handleSubmit((v) => facilityMutation.mutate(v))}
              className="mt-4 space-y-3"
            >
              <div>
                <label className="block text-xs font-medium text-slate-700">Facility Name *</label>
                <input {...facilityForm.register('facility_name')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Address *</label>
                <input {...facilityForm.register('address')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Contact Phone *</label>
                <input {...facilityForm.register('contact_phone')} placeholder="+251581110000" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setFacilityModal({ open: false, editing: null })} className="rounded-lg border border-slate-300 px-4 py-2 text-sm">
                  Cancel
                </button>
                <button type="submit" disabled={facilityMutation.isPending} className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white">
                  {facilityMutation.isPending ? 'Saving...' : 'Save Facility'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Department Modal */}
      {deptModal.open && (
        <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900">
                {deptModal.editing ? 'Edit Department' : 'Create Department'}
              </h2>
              <button type="button" onClick={() => setDeptModal({ open: false, editing: null })}>
                <X className="h-4 w-4 text-slate-400" />
              </button>
            </div>
            <form
              onSubmit={deptForm.handleSubmit((v) => deptMutation.mutate(v))}
              className="mt-4 space-y-3"
            >
              {!deptModal.editing && (
                <div>
                  <label className="block text-xs font-medium text-slate-700">Facility *</label>
                  <select {...deptForm.register('facility_id')} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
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
              )}
              <div>
                <label className="block text-xs font-medium text-slate-700">Department Name *</label>
                <input {...deptForm.register('department_name')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Description</label>
                <textarea rows={2} {...deptForm.register('description')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setDeptModal({ open: false, editing: null })} className="rounded-lg border border-slate-300 px-4 py-2 text-sm">
                  Cancel
                </button>
                <button type="submit" disabled={deptMutation.isPending} className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white">
                  {deptMutation.isPending ? 'Saving...' : 'Save Department'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Service Modal */}
      {svcModal.open && (
        <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900">
                {svcModal.editing ? 'Edit Service' : 'Create Service'}
              </h2>
              <button type="button" onClick={() => setSvcModal({ open: false, editing: null })}>
                <X className="h-4 w-4 text-slate-400" />
              </button>
            </div>
            <form
              onSubmit={svcForm.handleSubmit((v) => svcMutation.mutate(v))}
              className="mt-4 space-y-3"
            >
              {!svcModal.editing && (
                <div>
                  <label className="block text-xs font-medium text-slate-700">Department *</label>
                  <select {...svcForm.register('department_id')} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
                    <option value="">Select department...</option>
                    {departmentsQuery.data?.items
                      .filter((d) => d.is_active)
                      .map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.department_name} ({facilityNameMap.get(d.facility_id) ?? 'Facility'})
                        </option>
                      ))}
                  </select>
                </div>
              )}
              <div>
                <label className="block text-xs font-medium text-slate-700">Service Name *</label>
                <input {...svcForm.register('service_name')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Service Type *</label>
                <select {...svcForm.register('service_type')} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
                  <option value="GENERAL">GENERAL</option>
                  <option value="PEDIATRIC">PEDIATRIC</option>
                  <option value="MATERNITY">MATERNITY</option>
                  <option value="EMERGENCY">EMERGENCY</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Average Consultation (minutes) *
                </label>
                <input
                  type="number"
                  step="0.5"
                  {...svcForm.register('average_consultation_minutes')}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setSvcModal({ open: false, editing: null })} className="rounded-lg border border-slate-300 px-4 py-2 text-sm">
                  Cancel
                </button>
                <button type="submit" disabled={svcMutation.isPending} className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white">
                  {svcMutation.isPending ? 'Saving...' : 'Save Service'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(statusTarget)}
        title={`${statusTarget?.currentlyActive ? 'Deactivate' : 'Activate'} ${statusTarget?.label ?? ''}?`}
        description="Soft deactivation prevents new bookings/check-ins while preserving historical audit records."
        confirmTone={statusTarget?.currentlyActive ? 'danger' : 'primary'}
        reasonLabel=""
        isSubmitting={statusMutation.isPending}
        onCancel={() => setStatusTarget(null)}
        onConfirm={() => statusMutation.mutate()}
      />
    </div>
  )
}
