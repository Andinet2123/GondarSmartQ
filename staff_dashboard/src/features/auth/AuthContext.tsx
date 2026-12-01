import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { authService } from '../../services/authService'
import {
  clearStoredSession,
  getStoredSession,
  setStoredSession,
  subscribeSession,
  type StoredSession,
} from '../../services/tokenStorage'
import type { LoginRequest, UserResponse } from '../../types/api'
import { AuthContext, type AuthContextValue } from './authContextStore'

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [session, setSession] = useState<StoredSession | null>(() =>
    getStoredSession(),
  )
  const [isInitializing, setIsInitializing] = useState<boolean>(() =>
    Boolean(getStoredSession()),
  )
  const [sessionExpired, setSessionExpired] = useState(false)

  useEffect(() => {
    return subscribeSession((nextSession, expired) => {
      setSession(nextSession)
      if (expired) {
        setSessionExpired(true)
        queryClient.clear()
      }
    })
  }, [queryClient])

  useEffect(() => {
    let active = true
    const current = getStoredSession()
    if (!current) {
      setIsInitializing(false)
      return undefined
    }

    authService
      .getMe()
      .then((freshUser) => {
        if (!active) return
        setStoredSession({
          accessToken: current.accessToken,
          refreshToken: current.refreshToken,
          user: freshUser,
        })
      })
      .catch(() => {
        if (!active) return
        if (!getStoredSession()) {
          setSession(null)
        }
      })
      .finally(() => {
        if (active) setIsInitializing(false)
      })

    return () => {
      active = false
    }
  }, [])

  const login = useCallback(async (payload: LoginRequest): Promise<UserResponse> => {
    const pair = await authService.login(payload)
    setSessionExpired(false)
    setStoredSession({
      accessToken: pair.access_token,
      refreshToken: pair.refresh_token,
      user: pair.user,
    })
    return pair.user
  }, [])

  const logout = useCallback(async () => {
    const current = getStoredSession()
    try {
      if (current?.refreshToken) {
        await authService.logout(current.refreshToken)
      }
    } catch {
      // Clear local session regardless if refresh token was already revoked/expired
    } finally {
      clearStoredSession(false)
      setSessionExpired(false)
      queryClient.clear()
    }
  }, [queryClient])

  const clearSessionExpiredFlag = useCallback(() => {
    setSessionExpired(false)
  }, [])

  const user = session?.user ?? null
  const isAuthenticated = Boolean(session?.accessToken && user)
  const isStaffAuthorized = Boolean(
    user && (user.role === 'STAFF' || user.role === 'PROVIDER' || user.role === 'ADMIN'),
  )

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated,
      isStaffAuthorized,
      isInitializing,
      sessionExpired,
      login,
      logout,
      clearSessionExpiredFlag,
    }),
    [
      user,
      isAuthenticated,
      isStaffAuthorized,
      isInitializing,
      sessionExpired,
      login,
      logout,
      clearSessionExpiredFlag,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
