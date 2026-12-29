<script setup lang="ts">
import { onMounted } from 'vue'
import { ElConfigProvider } from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import SiteHeader from '@/components/layout/SiteHeader.vue'
import SiteFooter from '@/components/layout/SiteFooter.vue'
import MobileTabbar from '@/components/layout/MobileTabbar.vue'
import { useUserStore } from '@/stores/user'
import { useCartStore } from '@/stores/cart'

const userStore = useUserStore()
const cartStore = useCartStore()

onMounted(() => {
  if (userStore.isLoggedIn) void cartStore.load().catch(() => {})
})
</script>

<template>
  <ElConfigProvider :locale="zhCn">
    <div class="app-shell">
      <a class="skip-link" href="#main-content">跳到主要内容</a>
      <SiteHeader />
      <main id="main-content" class="page-main">
        <RouterView />
      </main>
      <SiteFooter />
      <MobileTabbar />
    </div>
  </ElConfigProvider>
</template>

<style scoped>
.skip-link { position: fixed; z-index: 100; top: 8px; left: 8px; padding: 8px 14px; border-radius: 4px; color: #fff; background: var(--brand); transform: translateY(-160%); }
.skip-link:focus { transform: translateY(0); }
@media (max-width: 767px) { .app-shell { padding-bottom: calc(66px + env(safe-area-inset-bottom)); } }
</style>
