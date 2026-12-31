<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowRight, ShoppingCart } from '@element-plus/icons-vue'
import type { Product } from '@/types/catalog'
import { formatPrice } from '@/utils/catalog'
import { getErrorMessage } from '@/api/http'
import { useUserStore } from '@/stores/user'
import { useCartStore } from '@/stores/cart'
import ProductArtwork from '@/components/ProductArtwork.vue'

defineProps<{ product: Product }>()

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const cartStore = useCartStore()
const adding = ref(false)

async function addToCart(product: Product) {
  if (product.status !== 'ON_SALE' || product.stock <= 0 || adding.value) return
  if (!userStore.isLoggedIn) {
    await router.push({ name: 'login', query: { redirect: route.fullPath } })
    return
  }
  adding.value = true
  try {
    await cartStore.add(product.id, 1)
    ElMessage.success('已加入购物车')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '加入购物车失败，请稍后重试'))
  } finally {
    adding.value = false
  }
}
</script>

<template>
  <article class="product-card">
    <RouterLink class="product-image" :to="`/products/${product.id}`" :aria-label="`查看${product.name}详情`">
      <span v-if="product.status !== 'ON_SALE'" class="product-tag product-tag--off">暂不可售</span>
      <span v-else-if="product.stock > 0" class="product-tag">现货直发</span>
      <ProductArtwork :slug="product.main_image" :alt="product.name" />
    </RouterLink>
    <div class="product-info">
      <RouterLink :to="`/products/${product.id}`"><h3>{{ product.name }}</h3></RouterLink>
      <p class="product-model">规格：{{ product.model || '详询客服' }}</p>
      <p class="product-price"><span>¥</span>{{ formatPrice(product.price) }}</p>
      <div class="card-actions">
        <RouterLink class="inquiry-link" :to="{ path: '/contact', query: { product: product.name } }">
          <span class="desktop-label">询价咨询</span><span class="mobile-label">立即询价</span><el-icon><ArrowRight /></el-icon>
        </RouterLink>
        <button
          class="cart-button"
          type="button"
          :disabled="product.status !== 'ON_SALE' || product.stock <= 0 || adding"
          :aria-label="`将${product.name}加入购物车`"
          @click="addToCart(product)"
        >
          <el-icon><ShoppingCart /></el-icon>
        </button>
      </div>
    </div>
  </article>
</template>

<style scoped>
.product-card { position: relative; min-width: 0; overflow: hidden; border: 1px solid var(--line); border-radius: 12px; background: #fff; box-shadow: 0 3px 12px rgb(11 27 46 / 4%); transition: transform .24s ease, box-shadow .24s ease, border-color .24s ease; }
.product-card:hover { border-color: #bfd4fa; box-shadow: 0 16px 32px rgb(11 27 46 / 10%); transform: translateY(-4px); }
.product-image { position: relative; display: block; aspect-ratio: 4 / 3; overflow: hidden; background: #f4f6fa; border-bottom: 1px solid #eef2f6; }
.product-image :deep(.product-artwork) { transition: transform .35s ease; }
.product-card:hover .product-image :deep(.product-artwork) { transform: scale(1.05); }
.product-tag { position: absolute; z-index: 1; top: 10px; left: 10px; padding: 3px 9px; border-radius: 5px; color: var(--brand-deep); background: rgb(255 255 255 / 88%); border: 1px solid rgb(11 27 46 / 8%); font-size: 11px; font-weight: 600; backdrop-filter: blur(6px); }
.product-tag--off { color: #fff; background: #64748b; border-color: transparent; }
.product-info { padding: 14px 16px 16px; }
.product-info h3 { overflow: hidden; color: var(--ink); font-size: 15px; font-weight: 650; line-height: 1.45; text-overflow: ellipsis; white-space: nowrap; }
.product-info a:hover h3 { color: var(--brand); }
.product-model { margin-top: 4px; color: var(--muted); font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.product-price { margin: 8px 0 14px; color: var(--accent); font-family: "DIN Alternate", "Segoe UI", Arial, sans-serif; font-size: 20px; font-weight: 700; font-variant-numeric: tabular-nums; line-height: 1.3; }
.product-price span { margin-right: 2px; font-size: 13px; font-weight: 600; }
.card-actions { display: flex; align-items: center; gap: 8px; }
.inquiry-link { display: flex; align-items: center; justify-content: center; gap: 8px; min-width: 0; flex: 1; height: 36px; border-radius: 7px; color: #fff; background: linear-gradient(120deg, var(--brand), #2970ff); font-size: 13px; font-weight: 600; transition: filter .2s, transform .2s; }
.inquiry-link:hover { filter: brightness(1.06); }
.cart-button { display: grid; width: 36px; height: 36px; flex: 0 0 auto; place-items: center; border: 1px solid #d5e2f7; border-radius: 7px; color: var(--brand); background: var(--brand-light); font-size: 16px; transition: background .2s, border-color .2s, color .2s; }
.cart-button:hover { border-color: var(--brand); color: #fff; background: var(--brand); }
.cart-button:disabled { cursor: not-allowed; color: #b7c2cd; border-color: #e5ebf2; background: #f5f7fa; }
.mobile-label { display: none; }
@media (max-width: 767px) {
  .product-card { display: grid; grid-template-columns: 45% 55%; min-height: 148px; border: 1px solid var(--line); border-radius: 12px; box-shadow: 0 4px 14px rgb(11 27 46 / 5%); }
  .product-card:hover { transform: none; }
  .product-image { height: 100%; aspect-ratio: auto; border-bottom: 0; border-right: 1px solid #eef2f6; }
  .product-tag { display: none; }
  .product-info { display: flex; min-width: 0; flex-direction: column; justify-content: center; padding: 12px 10px; }
  .product-info h3 { display: -webkit-box; font-size: 13px; line-height: 1.45; white-space: normal; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
  .product-model { margin-top: 4px; font-size: 11px; }
  .product-price { margin: 5px 0 8px; font-size: 16px; }
  .product-price span { font-size: 11px; }
  .card-actions { margin-top: 2px; }
  .inquiry-link { gap: 3px; height: 30px; border-radius: 999px; font-size: 11px; }
  .inquiry-link .el-icon { display: none; }
  .cart-button { width: 30px; height: 30px; border-radius: 50%; font-size: 14px; }
  .desktop-label { display: none; }
  .mobile-label { display: inline; }
}
</style>
