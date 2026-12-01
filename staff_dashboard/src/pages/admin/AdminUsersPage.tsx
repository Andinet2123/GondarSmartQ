import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Copy, KeyRound, Plus, ShieldCheck, UserPlus, X } from 'lucide-react'
import { useAuth } from '../../features/auth/authContextStore'
import { useToast } from '../../features/auth/toastContextStore'
import { adminService } from '../../services/adminService'
import { clinicService } from '../../services/clinicService'
import { PageHeader } from '../../components/PageHeader'
import { DataTable, type TableColumn } from '../../components/DataTable'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { RoleBadge } from '../../components/StatusBadge'
import { formatClinicDateTime } from '../../utils/datetime'
import { getErrorMessage } from '../../utils/error'
import type {
  StaffAssignmentResponse,
  UserResponse,
  UserRole,
} from '../../types/api'

const createUserSchema = z.object({
  full_name: z.string().trim().min(2, 'Full name min 2 chars').max(150),
  phone_number: z.string().trim().min(9, 'Valid Ethiopian/E.164 phone required').max(25),
  email: z.string().trim().email('Invalid email').optional().or(z.literal('')),
  role: z.enum(['STAFF', 'PROVIDER']),
  password: z
    .string()
    .min(8, 'Min 8 characters with letters & digits')
    .max(128)
    .optional()
    .or(z.literal('')),
})

const resetPasswordSchema = z
  .object({
    new_password: z.string().min(8, 'Min 8 chars with letters & digits').max(128),
    new_password_confirm: z.string().min(8),
  })
  .refine((v) => v.new_password === v.new_password_confirm, {
    path: ['new_password_confirm'],
    message: 'Passwords do not match.',
  })

type CreateUserValues = z.infer<typeof createUserSchema>
type ResetPwValues = z.infer<typeof resetPasswordSchema>

export function AdminUsersPage() {
  const { user: currentAdmin } = useAuth()
  const { showToast } = useToast()
  const queryClient = useQueryClient()

  const [tab, setTab] = useState<'users' | 'assignments'>('users')
  const [roleFilter, setRoleFilter] = useState<'' | UserRole>('')
  const [search, setSearch] = useState('')
  const [skip, setSkip] = useState(0)
  const limit = 20

  const [createUserOpen, setCreateUserOpen] = useState(false)
  const [tempPasswordInfo, setTempPasswordInfo] = useState<{
    fullName: string
    phone: string
    tempPassword: string
  } | null>(null)
  const [statusTarget, setStatusTarget] = useState<UserResponse | null>(null)
  const [resetTarget, setResetTarget] = useState<UserResponse | null>(null)

  const [assignModalOpen, setAssignModalOpen] = useState(false)
  const [assignStaffId, setAssignStaffId] = useState('')
  const [assignFacilityId, setAssignFacilityId] = useState('')
  const [assignStatusTarget, setAssignStatusTarget] =
    useState<StaffAssignmentResponse | null>(null)

  const usersQuery = useQuery({
    queryKey: ['admin-users', roleFilter, search, skip],
    queryFn: () =>
      adminService.listUsers({
        skip,
        limit,
        role: roleFilter || undefined,
        search: search.trim() || undefined,
      }),
  })

  const assignmentsQuery = useQuery({
    queryKey: ['admin-staff-assignments'],
    queryFn: () => adminService.listStaffAssignments({ limit: 100 }),
    enabled: tab === 'assignments',
  })

  const staffUsersQuery = useQuery({
    queryKey: ['admin-staff-users-list'],
    queryFn: () => adminService.listUsers({ role: 'STAFF', is_active: true, limit: 100 }),
    enabled: assignModalOpen,
  })

  const facilitiesQuery = useQuery({
    queryKey: ['admin-assign-facilities'],
    queryFn: () => clinicService.listFacilities({ is_active: true, limit: 100 }),
    enabled: assignModalOpen,
  })

  const createForm = useForm<CreateUserValues>({
    resolver: zodResolver(createUserSchema),
    defaultValues: {
      full_name: '',
      phone_number: '',
      email: '',
      role: 'STAFF',
      password: '',
    },
  })

  const resetForm = useForm<ResetPwValues>({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { new_password: '', new_password_confirm: '' },
  })

  const createUserMutation = useMutation({
    mutationFn: (vals: CreateUserValues) =>
      adminService.createUser({
        full_name: vals.full_name,
        phone_number: vals.phone_number,
        email: vals.email ? vals.email : null,
        role: vals.role,
        password: vals.password ? vals.password : null,
      }),
    onSuccess: (created) => {
      setCreateUserOpen(false)
      createForm.reset()
      void queryClient.invalidateQueries({ queryKey: ['admin-users'] })
      if (created.temporary_password) {
        setTempPasswordInfo({
          fullName: created.full_name,
          phone: created.phone_number,
          tempPassword: created.temporary_password,
        })
      } else {
        showToast({
          variant: 'success',
          title: `Created ${created.role} account`,
          description: created.full_name,
        })
      }
    },
    onError: (err) =>
      showToast({
        variant: 'error',
        title: 'User creation failed',
        description: getErrorMessage(err),
      }),
  })

  const toggleUserStatusMutation = useMutation({
    mutationFn: (u: UserResponse) =>
      adminService.setUserStatus(u.id, { is_active: !u.is_active }),
    onSuccess: (updated) => {
      setStatusTarget(null)
      void queryClient.invalidateQueries({ queryKey: ['admin-users'] })
      showToast({
        variant: 'success',
        title: `Account ${updated.is_active ? 'activated' : 'deactivated'}`,
        description: updated.is_active
          ? `${updated.full_name} is now active.`
          : `${updated.full_name} deactivated and active refresh tokens revoked.`,
      })
    },
    onError: (err) =>
      showToast({
        variant: 'error',
        title: 'Status update failed',
        description: getErrorMessage(err),
      }),
  })

  const resetPwMutation = useMutation({
    mutationFn: (vals: ResetPwValues) =>
      adminService.resetUserPassword(resetTarget!.id, vals),
    onSuccess: () => {
      const name = resetTarget?.full_name ?? 'User'
      setResetTarget(null)
      resetForm.reset()
      showToast({
        variant: 'success',
        title: `Password reset for ${name}`,
        description: 'Active refresh sessions revoked.',
      })
    },
    onError: (err) =>
      showToast({
        variant: 'error',
        title: 'Password reset failed',
        description: getErrorMessage(err),
      }),
  })

  const createAssignMutation = useMutation({
    mutationFn: () =>
      adminService.createStaffAssignment({
        user_id: assignStaffId,
        facility_id: assignFacilityId,
      }),
    onSuccess: (res) => {
      setAssignModalOpen(false)
      setAssignStaffId('')
      setAssignFacilityId('')
      void queryClient.invalidateQueries({ queryKey: ['admin-staff-assignments'] })
      showToast({
        variant: 'success',
        title: 'Staff facility assignment created',
        description: `${res.staff_name} assigned to ${res.facility_name}.`,
      })
    },
    onError: (err) =>
      showToast({
        variant: 'error',
        title: 'Assignment failed',
        description: getErrorMessage(err),
      }),
  })

  const toggleAssignStatusMutation = useMutation({
    mutationFn: (a: StaffAssignmentResponse) =>
      adminService.setStaffAssignmentStatus(a.id, { is_active: !a.is_active }),
    onSuccess: () => {
      setAssignStatusTarget(null)
      void queryClient.invalidateQueries({ queryKey: ['admin-staff-assignments'] })
      showToast({ variant: 'success', title: 'Assignment status updated' })
    },
    onError: (err) =>
      showToast({
        variant: 'error',
        title: 'Assignment update failed',
        description: getErrorMessage(err),
      }),
  })

  const userColumns: TableColumn<UserResponse>[] = [
    {
      key: 'name',
      header: 'User',
      render: (u) => (
        <div>
          <p className="font-semibold text-slate-900">{u.full_name}</p>
          <p className="text-xs text-slate-500">
            {u.phone_number} {u.email ? `· ${u.email}` : ''}
          </p>
        </div>
      ),
    },
    { key: 'role', header: 'Role', render: (u) => <RoleBadge role={u.role} /> },
    {
      key: 'status',
      header: 'Status',
      render: (u) => (
        <span
          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
            u.is_active ? 'bg-emerald-50 text-emerald-800' : 'bg-slate-100 text-slate-600'
          }`}
        >
          {u.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    {
      key: 'created',
      header: 'Created',
      render: (u) => (
        <span className="text-xs text-slate-500">{formatClinicDateTime(u.created_at)}</span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (u) => {
        const isSelf = u.id === currentAdmin?.id
        return (
          <div className="flex flex-wrap gap-1.5">
            {!isSelf && (
              <>
                <button
                  type="button"
                  onClick={() => setResetTarget(u)}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <KeyRound className="h-3.5 w-3.5" />
                  Reset Password
                </button>
                <button
                  type="button"
                  onClick={() => setStatusTarget(u)}
                  className={`rounded-md border px-2.5 py-1 text-xs font-medium ${
                    u.is_active
                      ? 'border-red-200 bg-red-50 text-red-700'
                      : 'border-emerald-200 bg-emerald-50 text-emerald-800'
                  }`}
                >
                  {u.is_active ? 'Deactivate' : 'Activate'}
                </button>
              </>
            )}
          </div>
        )
      },
    },
  ]

  const assignmentColumns: TableColumn<StaffAssignmentResponse>[] = [
    {
      key: 'staff',
      header: 'Staff Member',
      render: (a) => <span className="font-semibold text-slate-900">{a.staff_name}</span>,
    },
    { key: 'facility', header: 'Assigned Facility', render: (a) => a.facility_name },
    {
      key: 'status',
      header: 'Status',
      render: (a) => (
        <span
          className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
            a.is_active ? 'bg-emerald-50 text-emerald-800' : 'bg-slate-100 text-slate-600'
          }`}
        >
          {a.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (a) => (
        <button
          type="button"
          onClick={() => setAssignStatusTarget(a)}
          className={`rounded-md border px-2.5 py-1 text-xs font-medium ${
            a.is_active
              ? 'border-red-200 bg-red-50 text-red-700'
              : 'border-emerald-200 bg-emerald-50 text-emerald-800'
          }`}
        >
          {a.is_active ? 'Deactivate' : 'Activate'}
        </button>
      ),
    },
  ]

  const usersTotal = usersQuery.data?.total ?? 0

  return (
    <div>
      <PageHeader
        title="Users & Staff Assignments"
        description="ADMIN-only account provisioning, refresh-revoking deactivation, password resets, and facility staff assignments"
        breadcrumbs={[
          { label: 'Dashboard', to: '/dashboard' },
          { label: 'Users & Staff' },
        ]}
        actions={
          tab === 'users' ? (
            <button
              type="button"
              onClick={() => setCreateUserOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-800 px-3.5 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
            >
              <UserPlus className="h-4 w-4" />
              Provision Staff / Provider
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setAssignModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-800 px-3.5 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
            >
              <Plus className="h-4 w-4" />
              Assign Staff to Facility
            </button>
          )
        }
      />

      <div className="mb-5 flex gap-2 border-b border-slate-200 pb-3">
        <button
          type="button"
          onClick={() => setTab('users')}
          className={`rounded-lg px-4 py-2 text-sm font-semibold ${
            tab === 'users'
              ? 'bg-slate-900 text-white'
              : 'border border-slate-200 bg-white text-slate-700'
          }`}
        >
          System Users
        </button>
        <button
          type="button"
          onClick={() => setTab('assignments')}
          className={`rounded-lg px-4 py-2 text-sm font-semibold ${
            tab === 'assignments'
              ? 'bg-slate-900 text-white'
              : 'border border-slate-200 bg-white text-slate-700'
          }`}
        >
          Staff Facility Assignments
        </button>
      </div>

      {tab === 'users' ? (
        <>
          <div className="mb-5 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-600">Search Users</label>
              <input
                type="text"
                placeholder="Name, phone, or email..."
                value={search}
                onChange={(e) => {
                  setSkip(0)
                  setSearch(e.target.value)
                }}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600">Role Filter</label>
              <select
                value={roleFilter}
                onChange={(e) => {
                  setSkip(0)
                  setRoleFilter(e.target.value as '' | UserRole)
                }}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">All Roles</option>
                <option value="STAFF">STAFF</option>
                <option value="PROVIDER">PROVIDER</option>
                <option value="PATIENT">PATIENT</option>
                <option value="ADMIN">ADMIN</option>
              </select>
            </div>
          </div>

          <DataTable
            columns={userColumns}
            data={usersQuery.data?.items ?? []}
            getRowKey={(u) => u.id}
            isLoading={usersQuery.isLoading}
            errorMessage={usersQuery.isError ? getErrorMessage(usersQuery.error) : null}
            onRetry={() => void usersQuery.refetch()}
          />

          {usersTotal > limit && (
            <div className="mt-4 flex items-center justify-between text-xs text-slate-600">
              <span>
                Showing {skip + 1}–{Math.min(skip + limit, usersTotal)} of {usersTotal} users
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
                  disabled={skip + limit >= usersTotal}
                  onClick={() => setSkip((s) => s + limit)}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-medium disabled:opacity-50"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      ) : (
        <DataTable
          columns={assignmentColumns}
          data={assignmentsQuery.data?.items ?? []}
          getRowKey={(a) => a.id}
          isLoading={assignmentsQuery.isLoading}
          errorMessage={
            assignmentsQuery.isError ? getErrorMessage(assignmentsQuery.error) : null
          }
          onRetry={() => void assignmentsQuery.refetch()}
        />
      )}

      {/* Provision STAFF / PROVIDER User Modal */}
      {createUserOpen && (
        <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-900">
                Provision Staff / Provider User
              </h2>
              <button type="button" onClick={() => setCreateUserOpen(false)}>
                <X className="h-4 w-4 text-slate-400" />
              </button>
            </div>
            <form
              onSubmit={createForm.handleSubmit((v) => createUserMutation.mutate(v))}
              className="mt-4 space-y-3"
            >
              <div>
                <label className="block text-xs font-medium text-slate-700">Full Name *</label>
                <input {...createForm.register('full_name')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Phone Number *</label>
                <input {...createForm.register('phone_number')} placeholder="0912345678" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Email (optional)</label>
                <input {...createForm.register('email')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Role *</label>
                <select {...createForm.register('role')} className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
                  <option value="STAFF">STAFF</option>
                  <option value="PROVIDER">PROVIDER</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">
                  Initial Password (leave blank to auto-generate one-time password)
                </label>
                <input type="password" {...createForm.register('password')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setCreateUserOpen(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm">
                  Cancel
                </button>
                <button type="submit" disabled={createUserMutation.isPending} className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white">
                  {createUserMutation.isPending ? 'Creating...' : 'Create Account'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* One-Time Temporary Password Handoff Modal */}
      {tempPasswordInfo && (
        <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-amber-300 bg-white p-6 shadow-xl">
            <div className="flex items-center gap-2 text-emerald-800">
              <ShieldCheck className="h-5 w-5" />
              <h2 className="text-lg font-semibold text-slate-900">
                One-Time Temporary Password
              </h2>
            </div>
            <p className="mt-2 text-xs text-slate-600">
              Share this generated password securely with <strong>{tempPasswordInfo.fullName}</strong> ({tempPasswordInfo.phone}). It is never stored in plaintext and cannot be viewed again. Ask the user to change it immediately in Settings.
            </p>
            <div className="mt-3 flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono text-sm text-slate-900">
              <span>{tempPasswordInfo.tempPassword}</span>
              <button
                type="button"
                onClick={() => {
                  void navigator.clipboard?.writeText(tempPasswordInfo.tempPassword)
                  showToast({ variant: 'info', title: 'Copied temporary password' })
                }}
                className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1 text-xs font-sans font-medium"
              >
                <Copy className="h-3.5 w-3.5" />
                Copy
              </button>
            </div>
            <div className="mt-4 flex justify-end">
              <button
                type="button"
                onClick={() => setTempPasswordInfo(null)}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Admin Password Reset Modal */}
      {resetTarget && (
        <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <h2 className="text-lg font-semibold text-slate-900">
              Reset Password — {resetTarget.full_name}
            </h2>
            <p className="mt-1 text-xs text-slate-600">
              Revokes all active refresh sessions for this user.
            </p>
            <form
              onSubmit={resetForm.handleSubmit((v) => resetPwMutation.mutate(v))}
              className="mt-4 space-y-3"
            >
              <div>
                <label className="block text-xs font-medium text-slate-700">New Password *</label>
                <input type="password" {...resetForm.register('new_password')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Confirm New Password *</label>
                <input type="password" {...resetForm.register('new_password_confirm')} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setResetTarget(null)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm">
                  Cancel
                </button>
                <button type="submit" disabled={resetPwMutation.isPending} className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white">
                  {resetPwMutation.isPending ? 'Resetting...' : 'Reset Password'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Assign Staff to Facility Modal */}
      {assignModalOpen && (
        <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <h2 className="text-lg font-semibold text-slate-900">Assign Staff to Facility</h2>
            <div className="mt-4 space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">STAFF Account *</label>
                <select
                  value={assignStaffId}
                  onChange={(e) => setAssignStaffId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">Select staff user...</option>
                  {staffUsersQuery.data?.items.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.full_name} ({u.phone_number})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Facility *</label>
                <select
                  value={assignFacilityId}
                  onChange={(e) => setAssignFacilityId(e.target.value)}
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
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setAssignModalOpen(false)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm">
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={!assignStaffId || !assignFacilityId || createAssignMutation.isPending}
                  onClick={() => createAssignMutation.mutate()}
                  className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
                >
                  Assign Staff
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(statusTarget)}
        title={`${statusTarget?.is_active ? 'Deactivate' : 'Activate'} ${statusTarget?.full_name ?? ''}?`}
        description="Deactivating a user account immediately revokes all active refresh tokens and blocks access."
        confirmTone={statusTarget?.is_active ? 'danger' : 'primary'}
        reasonLabel=""
        isSubmitting={toggleUserStatusMutation.isPending}
        onCancel={() => setStatusTarget(null)}
        onConfirm={() => {
          if (statusTarget) toggleUserStatusMutation.mutate(statusTarget)
        }}
      />

      <ConfirmDialog
        open={Boolean(assignStatusTarget)}
        title={`${assignStatusTarget?.is_active ? 'Deactivate' : 'Activate'} Staff Assignment?`}
        description={`Update facility access for ${assignStatusTarget?.staff_name ?? ''} at ${assignStatusTarget?.facility_name ?? ''}.`}
        confirmTone={assignStatusTarget?.is_active ? 'danger' : 'primary'}
        reasonLabel=""
        isSubmitting={toggleAssignStatusMutation.isPending}
        onCancel={() => setAssignStatusTarget(null)}
        onConfirm={() => {
          if (assignStatusTarget) toggleAssignStatusMutation.mutate(assignStatusTarget)
        }}
      />
    </div>
  )
}
