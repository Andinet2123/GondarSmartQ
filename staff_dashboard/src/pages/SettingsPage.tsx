import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Lock } from 'lucide-react'
import { useAuth } from '../features/auth/authContextStore'
import { useToast } from '../features/auth/toastContextStore'
import { authService } from '../services/authService'
import { PageHeader } from '../components/PageHeader'
import { getErrorMessage } from '../utils/error'

const changePwSchema = z
  .object({
    current_password: z.string().min(1, 'Current password is required.'),
    new_password: z
      .string()
      .min(8, 'Must be at least 8 characters with letters and digits.')
      .max(128),
    new_password_confirm: z.string().min(8, 'Confirm your new password.'),
  })
  .refine((data) => data.new_password === data.new_password_confirm, {
    path: ['new_password_confirm'],
    message: 'New password confirmation does not match.',
  })

type ChangePwValues = z.infer<typeof changePwSchema>

export function SettingsPage() {
  const { user, logout } = useAuth()
  const { showToast } = useToast()
  const [formError, setFormError] = useState<string | null>(null)

  const form = useForm<ChangePwValues>({
    resolver: zodResolver(changePwSchema),
    defaultValues: {
      current_password: '',
      new_password: '',
      new_password_confirm: '',
    },
  })

  const mutation = useMutation({
    mutationFn: (vals: ChangePwValues) => authService.changePassword(vals),
    onSuccess: async () => {
      form.reset()
      setFormError(null)
      showToast({
        variant: 'success',
        title: 'Password updated',
        description: 'Active refresh tokens revoked. Please sign in with your new password.',
      })
      await logout()
    },
    onError: (err) => {
      setFormError(getErrorMessage(err))
    },
  })

  return (
    <div>
      <PageHeader
        title="Account & Portal Settings"
        description="Manage your staff credentials and inspect session profile"
        breadcrumbs={[{ label: 'Dashboard', to: '/dashboard' }, { label: 'Settings' }]}
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-4 flex items-center gap-2">
            <Lock className="h-4 w-4 text-emerald-800" />
            <h2 className="text-base font-semibold text-slate-900">Change Password</h2>
          </div>

          {formError && (
            <div className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-800">
              {formError}
            </div>
          )}

          <form
            onSubmit={form.handleSubmit((vals) => mutation.mutate(vals))}
            className="space-y-3.5"
          >
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Current Password
              </label>
              <input
                type="password"
                autoComplete="current-password"
                {...form.register('current_password')}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              {form.formState.errors.current_password && (
                <p className="mt-1 text-xs text-red-600">
                  {form.formState.errors.current_password.message}
                </p>
              )}
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">
                New Password
              </label>
              <input
                type="password"
                autoComplete="new-password"
                {...form.register('new_password')}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              {form.formState.errors.new_password && (
                <p className="mt-1 text-xs text-red-600">
                  {form.formState.errors.new_password.message}
                </p>
              )}
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Confirm New Password
              </label>
              <input
                type="password"
                autoComplete="new-password"
                {...form.register('new_password_confirm')}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              {form.formState.errors.new_password_confirm && (
                <p className="mt-1 text-xs text-red-600">
                  {form.formState.errors.new_password_confirm.message}
                </p>
              )}
            </div>
            <button
              type="submit"
              disabled={mutation.isPending}
              className="rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-60"
            >
              {mutation.isPending ? 'Updating...' : 'Update Password'}
            </button>
          </form>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">Session Profile</h2>
          <dl className="mt-4 space-y-2.5 text-sm">
            <div className="flex justify-between border-b border-slate-100 pb-2">
              <dt className="text-slate-500">Full Name</dt>
              <dd className="font-medium text-slate-900">{user?.full_name}</dd>
            </div>
            <div className="flex justify-between border-b border-slate-100 pb-2">
              <dt className="text-slate-500">Phone</dt>
              <dd className="font-medium text-slate-900">{user?.phone_number}</dd>
            </div>
            <div className="flex justify-between border-b border-slate-100 pb-2">
              <dt className="text-slate-500">Role</dt>
              <dd className="font-semibold text-emerald-800">{user?.role}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Email</dt>
              <dd className="font-medium text-slate-900">{user?.email ?? '—'}</dd>
            </div>
          </dl>
        </section>
      </div>
    </div>
  )
}
