<script setup lang="ts">
import { computed } from 'vue'
import { API_BASE_URL } from '@/api/http'
import boltUrl from '@/assets/products/bolt.webp'
import nutUrl from '@/assets/products/nut.webp'
import washerUrl from '@/assets/products/washer.webp'
import anchorUrl from '@/assets/products/anchor.webp'
import hingeUrl from '@/assets/products/hinge.webp'
import bearingUrl from '@/assets/products/bearing.webp'
import drillUrl from '@/assets/products/drill.webp'
import wrenchUrl from '@/assets/products/wrench.webp'
import placeholderUrl from '@/assets/products/placeholder.svg'

const props = withDefaults(defineProps<{ slug?: string | null; alt?: string }>(), { slug: null, alt: '' })
const artwork: Record<string, string> = {
  bolt: boltUrl,
  nut: nutUrl,
  washer: washerUrl,
  anchor: anchorUrl,
  hinge: hingeUrl,
  bearing: bearingUrl,
  drill: drillUrl,
  wrench: wrenchUrl,
}
const source = computed(() => {
  const raw = props.slug?.trim()
  if (!raw) return placeholderUrl
  if (raw.startsWith('//')) return placeholderUrl
  if (raw.startsWith('http://') || raw.startsWith('https://')) {
    return raw
  }
  if (raw.startsWith('/')) {
    if (raw.startsWith('/uploads/') && /^https?:\/\//i.test(API_BASE_URL)) {
      return `${API_BASE_URL.replace(/\/$/, '')}${raw}`
    }
    return raw
  }
  return artwork[raw.toLowerCase()] || placeholderUrl
})

function handleError(event: Event) {
  const img = event.target as HTMLImageElement
  if (img.src !== placeholderUrl) {
    img.src = placeholderUrl
  }
}
</script>

<template>
  <img
    class="product-artwork"
    :src="source"
    :alt="alt"
    width="720"
    height="540"
    loading="lazy"
    decoding="async"
    @error="handleError"
  />
</template>

<style scoped>
.product-artwork {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
</style>
