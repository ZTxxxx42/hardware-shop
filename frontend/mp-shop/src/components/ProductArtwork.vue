<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { getApiBaseUrl } from '@/api/http'

const props = withDefaults(defineProps<{ slug?: string | null; alt?: string }>(), { slug: null, alt: '' })

const PLACEHOLDER = '/static/products/placeholder.png'

const artwork: Record<string, string> = {
  bolt: '/static/products/bolt.png',
  nut: '/static/products/nut.png',
  washer: '/static/products/washer.png',
  anchor: '/static/products/anchor.png',
  hinge: '/static/products/hinge.png',
  bearing: '/static/products/bearing.png',
  drill: '/static/products/drill.png',
  wrench: '/static/products/wrench.png',
}

const loadFailed = ref(false)

watch(
  () => props.slug,
  () => {
    loadFailed.value = false
  },
)

function resolveArtwork(rawInput?: string | null): string {
  const raw = rawInput?.trim()
  if (!raw) return PLACEHOLDER
  if (raw.startsWith('//')) return PLACEHOLDER
  if (/^https?:\/\//i.test(raw)) return raw
  if (raw.startsWith('/uploads/')) {
    return `${getApiBaseUrl()}${raw}`
  }
  if (raw.startsWith('/static/') && !raw.includes('..')) {
    return raw
  }
  return artwork[raw.toLowerCase()] || PLACEHOLDER
}

const source = computed(() => (loadFailed.value ? PLACEHOLDER : resolveArtwork(props.slug)))

function handleError() {
  if (!loadFailed.value) {
    loadFailed.value = true
  }
}
</script>

<template>
  <image class="product-artwork" :src="source" :alt="alt" mode="aspectFit" @error="handleError" />
</template>

<style scoped>
.product-artwork {
  width: 100%;
  height: 100%;
}
</style>
