<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Product } from '@/types/catalog'
import { formatPrice } from '@/utils/catalog'
import { getErrorMessage } from '@/api/http'
import { ensureLogin, goLogin } from '@/utils/auth'
import { useCartStore } from '@/store/cart'
import ProductArtwork from './ProductArtwork.vue'

const props = defineProps<{ product: Product }>()

const cartStore = useCartStore()
const adding = ref(false)
const purchasable = computed(() => props.product.status === 'ON_SALE' && props.product.stock > 0)

function goDetail() {
  uni.navigateTo({ url: `/pages/product-detail/index?id=${props.product.id}` })
}

function askLogin(): Promise<boolean> {
  return new Promise((resolve) => {
    uni.showModal({
      title: '请先登录',
      content: '登录后才能加入购物车',
      confirmText: '去登录',
      cancelText: '取消',
      success: (res) => resolve(res.confirm),
      fail: () => resolve(false),
    })
  })
}

async function addToCart() {
  if (adding.value) return
  if (props.product.status !== 'ON_SALE') {
    uni.showToast({ title: '该商品暂不可售', icon: 'none' })
    return
  }
  if (props.product.stock <= 0) {
    uni.showToast({ title: '该商品暂时缺货', icon: 'none' })
    return
  }
  if (!ensureLogin()) {
    const ok = await askLogin()
    if (!ok) return
    goLogin(`/pages/product-detail/index?id=${props.product.id}`)
    return
  }
  adding.value = true
  try {
    await cartStore.add(props.product.id, 1)
    uni.showToast({ title: '已加入购物车', icon: 'success' })
  } catch (error) {
    uni.showToast({ title: getErrorMessage(error, '加入购物车失败'), icon: 'none' })
  } finally {
    adding.value = false
  }
}
</script>

<template>
  <view class="product-card">
    <view class="product-card__art" @tap="goDetail">
      <ProductArtwork :slug="product.main_image" :alt="product.name" />
      <view v-if="product.status !== 'ON_SALE'" class="product-card__tag">暂不可售</view>
      <view v-else-if="product.stock <= 0" class="product-card__tag">暂时缺货</view>
    </view>
    <view class="product-card__info">
      <view class="product-card__name" @tap="goDetail">{{ product.name }}</view>
      <view class="product-card__model">规格：{{ product.model || '详询客服' }}</view>
      <view class="product-card__foot">
        <view class="product-card__price">
          <text class="price-mark">¥</text>{{ formatPrice(product.price) }}
        </view>
        <view
          class="product-card__cart"
          :class="{ 'is-disabled': !purchasable || adding }"
          @tap="addToCart"
        >＋</view>
      </view>
    </view>
  </view>
</template>

<style scoped>
.product-card {
  display: flex;
  min-width: 0;
  flex-direction: column;
  overflow: hidden;
  border: 1rpx solid var(--line);
  border-radius: var(--radius-md);
  background: var(--white);
  box-shadow: 0 8rpx 26rpx rgb(27 62 96 / 5%);
}

.product-card__art {
  position: relative;
  height: 300rpx;
  padding: 28rpx 20rpx 8rpx;
  background: radial-gradient(circle at 50% 44%, #ffffff 20%, #eef3f8 78%);
}

.product-card__tag {
  position: absolute;
  top: 20rpx;
  left: 0;
  padding: 6rpx 18rpx 6rpx 14rpx;
  border-radius: 0 10rpx 10rpx 0;
  color: #ffffff;
  background: var(--brand);
  font-size: 20rpx;
  letter-spacing: 0.06em;
}

.product-card__info {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  padding: 20rpx 24rpx 24rpx;
}

.product-card__name {
  overflow: hidden;
  color: var(--ink-soft);
  font-size: 27rpx;
  font-weight: 650;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.product-card__model {
  margin-top: 6rpx;
  overflow: hidden;
  color: var(--muted);
  font-size: 21rpx;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.product-card__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12rpx;
  margin-top: 18rpx;
}

.product-card__price {
  min-width: 0;
  color: var(--price);
  font-family: Arial, sans-serif;
  font-size: 32rpx;
  font-weight: 700;
  line-height: 1;
}

.product-card__price .price-mark {
  margin-right: 4rpx;
  font-size: 22rpx;
}

.product-card__cart {
  display: flex;
  width: 56rpx;
  height: 56rpx;
  flex: 0 0 auto;
  align-items: center; justify-content: center;
  border-radius: 50%;
  color: var(--white);
  background: var(--brand);
  font-size: 34rpx;
  line-height: 1;
  box-shadow: 0 8rpx 18rpx rgb(12 86 173 / 22%);
}

.product-card__cart:active {
  filter: brightness(1.08);
}

.product-card__cart.is-disabled {
  color: #aab6c4;
  background: var(--surface-deep);
  box-shadow: none;
}
</style>
