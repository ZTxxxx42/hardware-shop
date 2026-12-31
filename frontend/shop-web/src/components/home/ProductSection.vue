<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'
import { catalogApi } from '@/api/catalog'
import { getErrorMessage } from '@/api/http'
import type { Product } from '@/types/catalog'
import ProductCard from '@/components/ProductCard.vue'
import RequestState from '@/components/RequestState.vue'

const media = typeof window !== 'undefined' ? window.matchMedia('(max-width: 767px)') : null
const isMobile = ref(media ? media.matches : false)
const products = ref<Product[]>([])
const loading = ref(true)
const error = ref('')
const visibleProducts = computed(() => products.value.slice(0, isMobile.value ? 4 : 5))

function handleViewport(event: MediaQueryListEvent) {
  isMobile.value = event.matches
}

async function loadProducts() {
  loading.value = true
  error.value = ''
  try {
    const data = await catalogApi.products({ page: 1, page_size: 5 })
    products.value = data.items
  } catch (requestError) {
    products.value = []
    error.value = getErrorMessage(requestError, '热销商品加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  if (media) {
    isMobile.value = media.matches
    media.addEventListener('change', handleViewport)
  }
  void loadProducts()
})

onBeforeUnmount(() => {
  media?.removeEventListener('change', handleViewport)
})
</script>

<template>
  <section class="product-section section" aria-labelledby="hot-products-title">
    <div class="container">
      <div class="product-heading">
        <div class="section-heading section-heading--lines">
          <div>
            <h2 id="hot-products-title">{{ isMobile ? '热销推荐' : '热销产品' }}</h2>
            <p>品质之选 · 值得信赖</p>
          </div>
        </div>
        <RouterLink class="text-link more-link" to="/products">查看更多<el-icon><ArrowRight /></el-icon></RouterLink>
      </div>
      <RequestState
        v-if="loading || error || products.length === 0"
        :loading="loading"
        :error="error"
        :empty="!loading && !error"
        loading-text="正在加载热销商品..."
        empty-text="暂无热销商品"
        @retry="loadProducts"
      />
      <div v-else class="product-grid">
        <ProductCard v-for="product in visibleProducts" :key="product.id" :product="product" />
      </div>
    </div>
  </section>
</template>

<style scoped>
.product-section { padding-top: 22px; background: #fff; }
.product-heading { position: relative; }
.product-heading .section-heading { margin-bottom: 28px; }
.more-link { position: absolute; right: 0; bottom: 32px; }
.product-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 18px; }
@media (max-width: 1000px) and (min-width: 768px) { .product-grid { grid-template-columns: repeat(3, 1fr); } }
@media (max-width: 767px) {
  .product-section { padding-top: 28px; background: transparent; }
  .product-heading .section-heading { margin-bottom: 18px; }
  .product-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .more-link { right: 0; bottom: 20px; color: #69798b; font-size: 12px; font-weight: 400; }
}
@media (max-width: 360px) { .product-grid { gap: 9px; } }
</style>
