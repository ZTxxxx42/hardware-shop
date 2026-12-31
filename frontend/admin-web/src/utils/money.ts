/**
 * Exact integer-cents money helpers (no IEEE-754 float arithmetic on currency).
 */

const DECIMAL_RE = /^([+-]?)(\d+)(?:\.(\d*))?$/

/**
 * Parse a decimal string or number into exact integer cents (half-up rounded if >2 fractional digits).
 */
export function toCents(value: string | number | null | undefined): number {
  if (value === null || value === undefined) return 0
  const raw = typeof value === 'number'
    ? (Number.isFinite(value) ? value.toFixed(6) : '0')
    : String(value).trim()
  if (!raw) return 0

  const match = DECIMAL_RE.exec(raw)
  if (!match) return 0

  const sign = match[1] === '-' ? -1 : 1
  const intPart = Number.parseInt(match[2], 10)
  const fracRaw = match[3] ?? ''
  const fracTwo = fracRaw.slice(0, 2).padEnd(2, '0')
  const roundDigit = fracRaw.length > 2 ? Number.parseInt(fracRaw[2], 10) : 0

  let cents = intPart * 100 + Number.parseInt(fracTwo, 10)
  if (roundDigit >= 5) cents += 1
  return sign * cents
}

/**
 * Format integer cents into an exact 2-decimal string (e.g. 3227 -> "32.27").
 */
export function fromCents(cents: number): string {
  const safe = Number.isFinite(cents) ? Math.trunc(cents) : 0
  const sign = safe < 0 ? '-' : ''
  const abs = Math.abs(safe)
  const yuan = Math.floor(abs / 100)
  const fen = abs % 100
  return `${sign}${yuan}.${String(fen).padStart(2, '0')}`
}

/**
 * Normalize a decimal string or number into a canonical 2-decimal string.
 */
export function normalizeDecimalString(value: string | number | null | undefined): string {
  return fromCents(toCents(value))
}

/**
 * Exact half-up percentage discount on non-negative integer cents.
 * Example: applyPercentDiscountHalfUp(3585, 90) === 3227 ("32.27", avoiding float 32.265 -> 32.26).
 */
export function applyPercentDiscountHalfUp(retailCents: number, discountPercent: number): number {
  const safeCents = Math.max(0, Math.trunc(retailCents))
  const safePercent = Math.max(0, Math.trunc(discountPercent))
  return Math.floor((safeCents * safePercent + 50) / 100)
}

/**
 * Sum multiple monetary values in exact integer cents.
 */
export function sumCents(values: Array<string | number | null | undefined>): number {
  return values.reduce<number>((sum, item) => sum + toCents(item), 0)
}

/**
 * Format a decimal string, number, or integer-cents amount with ¥ and Chinese thousands grouping.
 */
export function formatYuan(value: string | number | null | undefined, options?: { fromCents?: boolean }): string {
  const cents = options?.fromCents ? Math.trunc(Number(value) || 0) : toCents(value)
  const sign = cents < 0 ? '-' : ''
  const abs = Math.abs(cents)
  const yuan = Math.floor(abs / 100)
  const fen = String(abs % 100).padStart(2, '0')
  const groupedYuan = yuan.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',')
  return `${sign}¥${groupedYuan}.${fen}`
}
