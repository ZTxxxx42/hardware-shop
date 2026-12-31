import boltImage from '@/assets/products/bolt.webp'
import nutImage from '@/assets/products/nut.webp'
import washerImage from '@/assets/products/washer.webp'
import anchorImage from '@/assets/products/anchor.webp'
import wrenchImage from '@/assets/products/wrench.webp'
import bearingImage from '@/assets/products/bearing.webp'
import drillImage from '@/assets/products/drill.webp'
import hingeImage from '@/assets/products/hinge.webp'
import { API_BASE_URL } from '@/api/http'

const localImages: Record<string, string> = {
  bolt: boltImage,
  nut: nutImage,
  washer: washerImage,
  anchor: anchorImage,
  wrench: wrenchImage,
  bearing: bearingImage,
  drill: drillImage,
  hinge: hingeImage,
}

export function resolveProductImage(source: string) {
  const raw = source?.trim()
  if (!raw) return boltImage
  const key = raw.toLowerCase()
  if (localImages[key]) return localImages[key]
  // Reject protocol-relative URLs (//evil.com) and unsafe schemes
  if (raw.startsWith('//')) return boltImage
  if (/^(https?:\/\/|data:image\/|blob:)/.test(raw)) return raw
  if (raw.startsWith('/')) {
    if (raw.startsWith('/uploads/') && /^https?:\/\//i.test(API_BASE_URL)) {
      return `${API_BASE_URL.replace(/\/$/, '')}${raw}`
    }
    return raw
  }
  return boltImage
}

export function useFallbackImage(event: Event) {
  const image = event.target as HTMLImageElement
  image.onerror = null
  image.src = boltImage
}
