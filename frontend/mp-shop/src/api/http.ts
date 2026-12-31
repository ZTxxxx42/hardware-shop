import { getToken, removeToken } from '@/utils/storage'

export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'DELETE'

export interface RequestOptions {
  url: string
  method?: HttpMethod
  data?: Record<string, unknown>
  header?: Record<string, string>
}

interface ValidationErrorItem {
  msg?: string
}

interface ApiErrorBody {
  code?: string
  message?: string
  detail?: string | ValidationErrorItem[] | unknown
}

export class ApiRequestError extends Error {
  readonly status: number
  readonly code: string

  constructor(message: string, status: number, code = '') {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
    this.code = code
  }
}

export function getApiBaseUrl(): string {
  const envBase = import.meta.env.VITE_API_BASE_URL
  if (typeof envBase === 'string' && envBase.trim() !== '') {
    return envBase.trim().replace(/\/$/, '')
  }
  return import.meta.env.DEV ? 'http://127.0.0.1:8000' : 'https://api.example.com'
}

function buildUrl(path: string): string {
  return `${getApiBaseUrl()}${path}`
}

function extractErrorMessage(body: ApiErrorBody | undefined, status: number): string {
  if (typeof body?.message === 'string' && body.message.trim()) {
    return body.message.trim()
  }
  if (typeof body?.detail === 'string' && body.detail.trim()) {
    return body.detail.trim()
  }
  if (Array.isArray(body?.detail)) {
    const messages = body.detail
      .map((item) => (item && typeof item === 'object' ? (item as ValidationErrorItem).msg : undefined))
      .filter((msg): msg is string => typeof msg === 'string' && msg.trim().length > 0)
    if (messages.length > 0) return messages.join('；')
  }
  return `请求失败(${status})`
}

const SKIP_AUTH_EVENT_URLS = new Set(['/api/auth/login', '/api/auth/wechat/login', '/api/auth/logout'])

export function request<T>(options: RequestOptions): Promise<T> {
  const token = getToken()
  const data = options.data
    ? (Object.fromEntries(
        Object.entries(options.data).filter(([, value]) => value !== undefined && value !== null),
      ) as Record<string, unknown>)
    : undefined
  const method: HttpMethod = options.method ?? 'GET'
  return new Promise<T>((resolve, reject) => {
    uni.request({
      url: buildUrl(options.url),
      method,
      data,
      header: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(options.header ?? {}),
      },
      timeout: 10_000,
      success: (res) => {
        const status = res.statusCode
        if (status >= 200 && status < 300) {
          resolve(res.data as T)
          return
        }
        if (status === 401 && !SKIP_AUTH_EVENT_URLS.has(options.url)) {
          removeToken()
          uni.$emit('auth:unauthorized')
        }
        const body = res.data as ApiErrorBody | undefined
        reject(new ApiRequestError(extractErrorMessage(body, status), status, body?.code))
      },
      fail: (error) => {
        reject(new Error(error.errMsg || '网络异常，请检查网络后重试'))
      },
    })
  })
}

export function getErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message) return error.message
  return fallback
}
