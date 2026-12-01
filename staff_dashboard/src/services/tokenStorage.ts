import type { UserResponse } from '../types/api'

export interface StoredSession {
  accessToken: string
  refreshToken: string
  user: UserResponse
}

const SESSION_STORAGE_KEY = 'gondarsmartq_staff_session_v1'

type SessionListener = (session: StoredSession | null, expired?: boolean) => void
const listeners = new Set<SessionListener>()

export function subscribeSession(listener: SessionListener): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

export function getStoredSession(): StoredSession | null {
  try {
    const raw = window.localStorage.getItem(SESSION_STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as Partial<StoredSession>
    if (
      typeof parsed?.accessToken !== 'string' ||
      typeof parsed?.refreshToken !== 'string' ||
      !parsed?.user?.id ||
      !parsed?.user?.role
    ) {
      return null
    }
    return parsed as StoredSession
  } catch {
    return null
  }
}

export function setStoredSession(session: StoredSession): void {
  window.localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session))
  listeners.forEach((cb) => cb(session, false))
}

export function clearStoredSession(expired = false): void {
  window.localStorage.removeItem(SESSION_STORAGE_KEY)
  listeners.forEach((cb) => cb(null, expired))
}
