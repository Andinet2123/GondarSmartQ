import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'
import type { TokenPairResponse } from '../types/api'
import { getApiBaseUrl } from '../utils/env'
import {
  clearStoredSession,
  getStoredSession,
  setStoredSession,
} from './tokenStorage'

interface RetryableRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean
}

const PUBLIC_AUTH_PATHS = ['/auth/login', '/auth/refresh', '/auth/logout']

export const apiClient = axios.create({
  baseURL: getApiBaseUrl(),
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
})

let refreshPromise: Promise<string | null> | null = null

async function performSingleRefresh(): Promise<string | null> {
  const existing = getStoredSession()
  if (!existing?.refreshToken) {
    clearStoredSession(true)
    return null
  }

  try {
    const response = await axios.post<TokenPairResponse>(
      `${getApiBaseUrl()}/auth/refresh`,
      { refresh_token: existing.refreshToken },
      {
        timeout: 10000,
        headers: { 'Content-Type': 'application/json' },
      },
    )
    const pair = response.data
    setStoredSession({
      accessToken: pair.access_token,
      refreshToken: pair.refresh_token,
      user: pair.user,
    })
    return pair.access_token
  } catch {
    clearStoredSession(true)
    return null
  }
}

apiClient.interceptors.request.use((config) => {
  const url = config.url ?? ''
  const isPublicAuth = PUBLIC_AUTH_PATHS.some((path) => url.endsWith(path))
  if (!isPublicAuth) {
    const session = getStoredSession()
    if (session?.accessToken) {
      config.headers.Authorization = `Bearer ${session.accessToken}`
    }
  }
  return config
})

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as RetryableRequestConfig | undefined
    const status = error.response?.status
    const url = originalRequest?.url ?? ''
    const isAuthCall = PUBLIC_AUTH_PATHS.some((path) => url.endsWith(path))

    if (
      status !== 401 ||
      !originalRequest ||
      originalRequest._retry ||
      isAuthCall
    ) {
      return Promise.reject(error)
    }

    originalRequest._retry = true
    if (!refreshPromise) {
      refreshPromise = performSingleRefresh().finally(() => {
        refreshPromise = null
      })
    }

    const newAccessToken = await refreshPromise
    if (!newAccessToken) {
      return Promise.reject(error)
    }

    originalRequest.headers.Authorization = `Bearer ${newAccessToken}`
    return apiClient(originalRequest)
  },
)
