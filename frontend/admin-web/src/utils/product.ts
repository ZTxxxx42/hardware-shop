import boltImage from '@/assets/products/bolt.webp'
import nutImage from '@/assets/products/nut.webp'
import washerImage from '@/assets/products/washer.webp'
import anchorImage from '@/assets/products/anchor.webp'
import wrenchImage from '@/assets/products/wrench.webp'
import bearingImage from '@/assets/products/bearing.webp'
import drillImage from '@/assets/products/drill.webp'
import hingeImage from '@/assets/products/hinge.webp'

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
  const key = source?.trim().toLowerCase()
  if (key && localImages[key]) return localImages[key]
  if (/^(https?:\/\/|\/|data:image\/|blob:)/.test(source)) return source
  return boltImage
}

export function useFallbackImage(event: Event) {
  const image = event.target as HTMLImageElement
  image.onerror = null
  image.src = boltImage
}
