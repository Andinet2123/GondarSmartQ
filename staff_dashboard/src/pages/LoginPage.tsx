import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { AlertCircle, Lock, ShieldCheck } from 'lucide-react'
import { useAuth } from '../features/auth/authContextStore'
import { normalizeApiError } from '../utils/error'

const loginSchema = z.object({
  identifier: z
    .string()
    .trim()
    .min(3, 'Enter your registered phone number or email address.')
    .max(255),
  password: z.string().min(1, 'Password is required.').max(128),
})

type LoginFormValues = z.infer<typeof loginSchema>

export function LoginPage() {
  const {
    login,
    logout,
    isAuthenticated,
    isStaffAuthorized,
    sessionExpired,
    clearSessionExpiredFlag,
  } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [submitError, setSubmitError] = useState<string | null>(null)

  const fromPath =
    (location.state as { from?: { pathname?: string } } | null)?.from?.pathname ||
    '/dashboard'

  useEffect(() => {
    if (isAuthenticated && isStaffAuthorized) {
      navigate(fromPath, { replace: true })
    }
  }, [isAuthenticated, isStaffAuthorized, fromPath, navigate])

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      identifier: '',
      password: '',
    },
  })

  const onSubmit = async (values: LoginFormValues) => {
    setSubmitError(null)
    clearSessionExpiredFlag()
    try {
      const user = await login(values)
      if (user.role === 'PATIENT') {
        await logout()
        setSubmitError(
          'Access restricted: PATIENT accounts must use the GondarSmartQ patient application.',
        )
        return
      }
      navigate(fromPath, { replace: true })
    } catch (err) {
      const normalized = normalizeApiError(err)
      if (normalized.isRateLimited) {
        const retryHint = normalized.retryAfterSeconds
          ? ` Retry in ~${normalized.retryAfterSeconds}s.`
          : ''
        setSubmitError(`Too many login attempts.${retryHint}`)
      } else {
        setSubmitError(normalized.message)
      }
    }
  }

  return (
    <div className="flex min-h-screen flex-col justify-center bg-slate-100 px-4 py-10 sm:px-6 lg:px-8">
      <div className="mx-auto w-full max-w-md">
        <div className="mb-6 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-slate-900 text-lg font-bold text-white shadow-xs">
            GQ
          </div>
          <h1 className="mt-4 text-2xl font-bold tracking-tight text-slate-900">
            GondarSmartQ Staff Portal
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Sign in with your clinic staff, provider, or administrator account
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          {sessionExpired && (
            <div
              role="status"
              className="mb-4 flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <span>Your session expired. Please sign in again to continue.</span>
            </div>
          )}

          {submitError && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <span>{submitError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
            <div>
              <label
                htmlFor="login-identifier"
                className="block text-sm font-medium text-slate-700"
              >
                Phone Number or Email
              </label>
              <input
                id="login-identifier"
                type="text"
                autoComplete="username"
                placeholder="e.g. +251911000000 or staff@facility.org"
                {...register('identifier')}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-emerald-800 focus:ring-2 focus:ring-emerald-800/15 focus:outline-none"
              />
              {errors.identifier && (
                <p className="mt-1 text-xs text-red-600">{errors.identifier.message}</p>
              )}
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="block text-sm font-medium text-slate-700"
              >
                Password
              </label>
              <div className="relative mt-1.5">
                <input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  {...register('password')}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 pr-10 text-sm text-slate-900 focus:border-emerald-800 focus:ring-2 focus:ring-emerald-800/15 focus:outline-none"
                />
                <Lock
                  className="pointer-events-none absolute top-3 right-3 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
              </div>
              {errors.password && (
                <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>
              )}
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="mt-2 flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-60"
            >
              {isSubmitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-6 flex items-start gap-2.5 border-t border-slate-100 pt-4 text-xs text-slate-500">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
            <span>
              Staff and provider accounts are provisioned by your facility administrator.
              Password changes are available inside Settings after sign-in.
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
