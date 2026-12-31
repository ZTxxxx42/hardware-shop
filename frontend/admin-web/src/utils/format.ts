import type { CustomerLevel, OrderStatus, Payment } from '@/types/business'
import { formatYuan } from '@/utils/money'

type TagType = 'primary' | 'success' | 'warning' | 'info' | 'danger'

export function formatMoney(value: string | number) {
  return formatYuan(value)
}

export function formatDateTime(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  const pad = (part: number) => String(part).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export const levelMeta: Record<CustomerLevel, { label: string; type: TagType }> = {
  retail: { label: '零售', type: 'info' },
  wholesale: { label: '批发', type: 'primary' },
  vip: { label: 'VIP', type: 'warning' },
}

export const orderStatusMeta: Record<OrderStatus, { label: string; type: TagType }> = {
  PENDING_PAYMENT: { label: '待支付', type: 'warning' },
  PAID: { label: '已支付', type: 'primary' },
  SHIPPED: { label: '已发货', type: 'primary' },
  COMPLETED: { label: '已完成', type: 'success' },
  CANCELLED: { label: '已取消', type: 'info' },
}

export const paymentStatusMeta: Record<Payment['status'], { label: string; type: TagType }> = {
  SUCCESS: { label: '支付成功', type: 'success' },
  PENDING: { label: '等待支付', type: 'warning' },
  FAILED: { label: '支付失败', type: 'danger' },
  CLOSED: { label: '已关闭', type: 'info' },
}

export function getLevelMeta(level: string | null | undefined): { label: string; type: TagType } {
  if (level && level in levelMeta) return levelMeta[level as CustomerLevel]
  return { label: level || '未指定', type: 'info' }
}

export function getOrderStatusMeta(status: string | null | undefined): { label: string; type: TagType } {
  if (status && status in orderStatusMeta) return orderStatusMeta[status as OrderStatus]
  return { label: status || '未知状态', type: 'info' }
}

export function getPaymentStatusMeta(status: string | null | undefined): { label: string; type: TagType } {
  if (status && status in paymentStatusMeta) return paymentStatusMeta[status as Payment['status']]
  return { label: status || '未知状态', type: 'info' }
}
