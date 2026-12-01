const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8001/api/v1'

export function getApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_BASE_URL
  if (typeof raw === 'string' && raw.trim().length > 0) {
    return raw.trim().replace(/\/+$/, '')
  }
  return DEFAULT_API_BASE_URL
}
