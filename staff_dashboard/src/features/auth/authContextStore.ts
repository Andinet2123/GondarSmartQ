import { createContext, useContext } from 'react'
import type { LoginRequest, UserResponse } from '../../types/api'

export interface AuthContextValue {
  user: UserResponse | null
  isAuthenticated: boolean
  isStaffAuthorized: boolean
  isInitializing: boolean
  sessionExpired: boolean
  login: (payload: LoginRequest) => Promise<UserResponse>
  logout: () => Promise<void>
  clearSessionExpiredFlag: () => void
}

export const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}
