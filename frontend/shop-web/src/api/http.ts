import axios from 'axios'

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'

const http = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10_000,
  headers: { 'Content-Type': 'application/json' },
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('hengtai_access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

const SKIP_AUTH_EVENT_URLS = ['/api/auth/login', '/api/auth/logout']

http.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      const requestUrl = error.config?.url ?? ''
      const shouldSkip = SKIP_AUTH_EVENT_URLS.some((path) => requestUrl.endsWith(path))
      if (!shouldSkip) {
        localStorage.removeItem('hengtai_access_token')
        window.dispatchEvent(new Event('auth:unauthorized'))
      }
    }
    return Promise.reject(error)
  },
)

export default http

interface ApiErrorBody {
  message?: string
  detail?: string | Array<{ msg?: string }>
}

export function getErrorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as ApiErrorBody | undefined
    if (data?.message) return data.message
    if (typeof data?.detail === 'string' && data.detail.trim()) return data.detail
    if (Array.isArray(data?.detail)) {
      const messages = data.detail.map((item) => item.msg).filter(Boolean)
      if (messages.length) return messages.join('；')
    }
    if (error.code === 'ECONNABORTED') return '请求超时，请检查网络后重试'
    if (!error.response) return '网络连接异常，请稍后重试'
  }
  return fallback
}
