<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowRight, Grid } from '@element-plus/icons-vue'
import { catalogApi } from '@/api/catalog'
import { getErrorMessage } from '@/api/http'
import type { Category } from '@/types/catalog'
import { getCategoryDescription, getCategoryIcon } from '@/utils/catalog'
import CategoryIcon from '@/components/CategoryIcon.vue'
import RequestState from '@/components/RequestState.vue'

const categories = ref<Category[]>([])
const loading = ref(true)
const error = ref('')
const desktopCategories = computed(() => categories.value.slice(0, 6))
const mobileCategories = computed(() => categories.value.slice(0, 5))

async function loadCategories() {
  loading.value = true
  error.value = ''
  try {
    const data = await catalogApi.categories()
    categories.value = [...data].sort((a, b) => a.sort - b.sort || a.id - b.id)
  } catch (requestError) {
    categories.value = []
    error.value = getErrorMessage(requestError, '分类加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

onMounted(loadCategories)
</script>

<template>
  <section class="category-section" aria-labelledby="category-title">
    <div class="category-panel container">
      <div class="category-intro">
        <el-icon :size="29"><Grid /></el-icon>
        <h2 id="category-title">产品分类</h2>
        <p>多品类 · 全覆盖</p>
        <RouterLink to="/categories" aria-label="查看全部分类"><el-icon><ArrowRight /></el-icon></RouterLink>
      </div>
      <RequestState
        v-if="loading || error || categories.length === 0"
        class="category-state"
        :loading="loading"
        :error="error"
        :empty="!loading && !error"
        loading-text="正在加载产品分类..."
        empty-text="暂无产品分类"
        @retry="loadCategories"
      />
      <template v-else>
        <div class="desktop-categories">
          <RouterLink v-for="category in desktopCategories" :key="category.id" class="category-item" :to="{ path: '/products', query: { category: category.id } }">
            <div class="category-image"><CategoryIcon :name="getCategoryIcon(category)" /></div>
            <h3>{{ category.name }}</h3>
            <p>{{ getCategoryDescription(category) }}</p>
          </RouterLink>
        </div>
        <div class="mobile-categories">
          <RouterLink v-for="category in mobileCategories" :key="category.id" class="category-item" :to="{ path: '/products', query: { category: category.id } }">
            <div class="category-image"><CategoryIcon :name="getCategoryIcon(category)" /></div>
            <h3>{{ category.name }}</h3>
          </RouterLink>
          <RouterLink class="category-item" to="/categories">
            <div class="category-image"><CategoryIcon name="grid" /></div>
            <h3>全部分类</h3>
          </RouterLink>
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.category-section { position: relative; z-index: 4; margin-top: -32px; padding: 0 0 28px; background: transparent; }
.category-panel { display: flex; min-height: 158px; overflow: hidden; border: 1px solid var(--line); border-radius: 14px; background: #fff; box-shadow: 0 14px 36px rgb(11 27 46 / 9%); }
.category-intro { display: flex; width: 172px; flex: 0 0 172px; flex-direction: column; align-items: center; justify-content: center; color: #fff; background: linear-gradient(150deg, var(--brand-deep) 0%, #153c6e 55%, var(--brand) 100%); clip-path: polygon(0 0, 91% 0, 100% 50%, 91% 100%, 0 100%); }
.category-intro h2 { margin-top: 6px; font-size: 21px; font-weight: 700; letter-spacing: .04em; }
.category-intro p { color: #bfdbfe; font-size: 11px; letter-spacing: .08em; }
.category-intro a { display: grid; width: 26px; height: 26px; margin-top: 10px; place-items: center; border: 1px solid rgb(255 255 255 / 45%); border-radius: 50%; transition: background .2s, border-color .2s; }
.category-intro a:hover { border-color: #fff; background: rgb(255 255 255 / 16%); }
.category-state { min-width: 0; flex: 1; }
.desktop-categories { display: grid; min-width: 0; flex: 1; grid-template-columns: repeat(6, 1fr); }
.category-item { position: relative; display: flex; min-width: 0; flex-direction: column; align-items: center; justify-content: center; padding: 16px 8px; text-align: center; transition: background .2s ease; }
.category-item:hover { background: #f8fafd; }
.desktop-categories .category-item:not(:last-child)::after { content: ""; position: absolute; top: 26px; right: 0; bottom: 26px; width: 1px; background: #edf0f5; }
.category-image { width: 74px; height: 74px; transition: transform .25s ease; }
.category-item:hover .category-image { transform: translateY(-4px) scale(1.06); }
.category-item h3 { margin-top: 4px; color: var(--ink); font-size: 14px; font-weight: 650; }
.category-item:hover h3 { color: var(--brand); }
.category-item p { margin-top: 2px; color: var(--muted); font-size: 11px; white-space: nowrap; }
.mobile-categories { display: none; }
@media (max-width: 1000px) { .category-intro { width: 135px; flex-basis: 135px; } .category-item p { display: none; } }
@media (max-width: 767px) {
  .category-section { margin-top: 0; padding: 18px 0 0; background: transparent; }
  .category-panel { display: block; min-height: 0; overflow: visible; border: 0; border-radius: 12px; box-shadow: 0 7px 24px rgb(38 77 115 / 6%); }
  .category-intro, .desktop-categories { display: none; }
  .category-state { min-height: 130px; }
  .mobile-categories { display: grid; grid-template-columns: repeat(6, 1fr); padding: 15px 5px 12px; }
  .category-item { padding: 0 1px; }
  .category-image { width: clamp(38px, 12vw, 54px); height: clamp(38px, 12vw, 54px); }
  .category-item h3 { margin-top: 7px; font-size: clamp(10px, 2.8vw, 12px); font-weight: 500; white-space: nowrap; }
}
</style>
