import { useUserStore } from '@/store/user'

export const LOGIN_PAGE = '/packages/login/index'
export const TAB_PAGES = [
  '/pages/index/index',
  '/pages/category/index',
  '/pages/cart/index',
  '/pages/user/index',
] as const

export function ensureLogin(): boolean {
  const userStore = useUserStore()
  return userStore.isLoggedIn
}

export function normalizeRedirect(raw?: unknown): string {
  if (typeof raw !== 'string' || !raw.trim()) return ''
  let decoded = ''
  try {
    decoded = decodeURIComponent(raw).trim()
  } catch {
    return ''
  }
  if (!decoded.startsWith('/pages/') && !decoded.startsWith('/packages/')) return ''
  if (decoded.includes('//') || decoded.includes('..') || decoded.includes('\\')) return ''
  const [pathname] = decoded.split('?')
  if (pathname === LOGIN_PAGE) return ''
  return decoded
}

export function isTabPage(url: string): boolean {
  const [pathname] = url.split('?')
  return (TAB_PAGES as readonly string[]).includes(pathname)
}

export function getCurrentPageUrl(): string {
  const pages = getCurrentPages()
  const current = pages[pages.length - 1] as
    | { route?: string; options?: Record<string, string | undefined> }
    | undefined
  if (!current?.route) return ''
  const basePath = current.route.startsWith('/') ? current.route : `/${current.route}`
  const entries = Object.entries(current.options ?? {}).filter(
    ([, val]) => typeof val === 'string' && val.length > 0,
  )
  if (entries.length === 0) return basePath
  const query = entries.map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v!)}`).join('&')
  return `${basePath}?${query}`
}

export function goLogin(redirect?: string, onComplete?: () => void): void {
  const safeRedirect = normalizeRedirect(redirect)
  const url = safeRedirect
    ? `${LOGIN_PAGE}?redirect=${encodeURIComponent(safeRedirect)}`
    : LOGIN_PAGE
  uni.navigateTo({
    url,
    complete: () => onComplete?.(),
  })
}
