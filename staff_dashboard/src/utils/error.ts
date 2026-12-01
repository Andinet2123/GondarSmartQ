import axios from 'axios'

export interface NormalizedApiError {
  status: number | null
  message: string
  isUnauthorized: boolean
  isForbidden: boolean
  isRateLimited: boolean
  retryAfterSeconds: number | null
}

export function normalizeApiError(error: unknown): NormalizedApiError {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status ?? null
    const data = error.response?.data as { detail?: unknown } | undefined
    const retryHeader = error.response?.headers?.['retry-after']
    const parsedRetry = retryHeader ? Number.parseInt(String(retryHeader), 10) : NaN

    let message = 'Unable to reach the GondarSmartQ API server.'
    if (status !== null) {
      if (typeof data?.detail === 'string' && data.detail.trim()) {
        message = data.detail
      } else if (Array.isArray(data?.detail) && data.detail.length > 0) {
        const first = data.detail[0] as { msg?: string; loc?: unknown[] }
        message = first?.msg || `Validation error (HTTP ${status}).`
      } else {
        message = `Request failed with HTTP ${status}.`
      }
    } else if (error.code === 'ECONNABORTED') {
      message = 'Request timed out. Check backend availability and try again.'
    }

    return {
      status,
      message,
      isUnauthorized: status === 401,
      isForbidden: status === 403,
      isRateLimited: status === 429,
      retryAfterSeconds: Number.isFinite(parsedRetry) ? parsedRetry : null,
    }
  }

  if (error instanceof Error) {
    return {
      status: null,
      message: error.message,
      isUnauthorized: false,
      isForbidden: false,
      isRateLimited: false,
      retryAfterSeconds: null,
    }
  }

  return {
    status: null,
    message: 'An unexpected error occurred.',
    isUnauthorized: false,
    isForbidden: false,
    isRateLimited: false,
    retryAfterSeconds: null,
  }
}

export function getErrorMessage(error: unknown): string {
  return normalizeApiError(error).message
}
