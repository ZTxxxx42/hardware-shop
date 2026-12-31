<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'
import heroUrl from '@/assets/scenes/hero-industrial.webp'

const media = typeof window !== 'undefined' ? window.matchMedia('(max-width: 767px)') : null
const isMobile = ref(media ? media.matches : false)

function handleViewport(event: MediaQueryListEvent) {
  isMobile.value = event.matches
}

onMounted(() => {
  if (!media) return
  isMobile.value = media.matches
  media.addEventListener('change', handleViewport)
})

onBeforeUnmount(() => {
  media?.removeEventListener('change', handleViewport)
})

const slides = [
  { title: '精工五金', accent: '助力高效生产', subtitle: '一站式工业五金采购平台', action: '立即选购', to: '/products' },
  { title: '现货充足', accent: '交付快人一步', subtitle: '多仓备货 · 极速响应', action: '查看产品', to: '/products' },
  { title: '分级定价', accent: '采购省心无忧', subtitle: '选型支持 · 批发专享', action: '咨询客服', to: '/contact' },
]

const metrics = [
  { value: '10,000+', label: '常备标准件现货' },
  { value: '24h', label: '常规订单快速发货' },
  { value: '分级报价', label: '零售 / 批发 / VIP' },
]
</script>

<template>
  <section class="hero-section" aria-label="恒泰五金一站式采购平台">
    <div v-if="!isMobile" class="desktop-hero">
      <img
        class="hero-backdrop"
        :src="heroUrl"
        alt="恒泰五金精工电动工具、深沟球轴承与不锈钢紧固件展示"
        width="1344"
        height="756"
        fetchpriority="high"
        decoding="async"
      />
      <div class="hero-shade" aria-hidden="true"></div>
      <div class="hero-content container">
        <div class="hero-eyebrow"><span class="eyebrow-dot"></span>专业 · 精工 · 现货直供</div>
        <h1>一站式<em>工业五金</em>商贸平台</h1>
        <p>紧固件、精密轴承与工业级电动工具全系现货，按客户等级实时核价，助力工程与产线高效交付。</p>
        <div class="hero-actions">
          <RouterLink class="primary-link" to="/products">浏览产品中心<el-icon><ArrowRight /></el-icon></RouterLink>
          <RouterLink class="ghost-link" to="/contact">企业批量询价</RouterLink>
        </div>
        <div class="hero-metrics" aria-label="平台服务保障">
          <div v-for="item in metrics" :key="item.label" class="hero-metric">
            <strong>{{ item.value }}</strong>
            <span>{{ item.label }}</span>
          </div>
        </div>
      </div>
    </div>

    <div v-else class="mobile-hero container">
      <el-carousel height="100%" :interval="5000" arrow="never" pause-on-hover>
        <el-carousel-item v-for="(slide, index) in slides" :key="slide.title">
          <div class="mobile-slide">
            <img class="mobile-slide__bg" :src="heroUrl" alt="" width="1344" height="756" :fetchpriority="index === 0 ? 'high' : 'auto'" />
            <div class="mobile-slide__shade" aria-hidden="true"></div>
            <div class="mobile-slide__content">
              <component :is="index === 0 ? 'h1' : 'h2'" class="mobile-slide__heading">{{ slide.title }}<br /><em>{{ slide.accent }}</em></component>
              <p><span></span>{{ slide.subtitle }}<span></span></p>
              <RouterLink :to="slide.to">{{ slide.action }}<el-icon><ArrowRight /></el-icon></RouterLink>
            </div>
          </div>
        </el-carousel-item>
      </el-carousel>
    </div>
  </section>
</template>

<style scoped>
.desktop-hero { position: relative; min-height: clamp(430px, 38vw, 540px); overflow: hidden; background: var(--brand-deep); }
.hero-backdrop { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: right center; }
.hero-shade { position: absolute; inset: 0; background: linear-gradient(95deg, rgb(9 21 36 / 94%) 0%, rgb(11 27 46 / 84%) 40%, rgb(11 27 46 / 34%) 66%, rgb(11 27 46 / 8%) 100%); }
.hero-content { position: relative; z-index: 1; display: flex; min-height: clamp(430px, 38vw, 540px); flex-direction: column; align-items: flex-start; justify-content: center; padding: 48px 0 64px; color: #fff; }
.hero-eyebrow { display: inline-flex; align-items: center; gap: 10px; margin-bottom: 18px; padding: 6px 14px; border: 1px solid rgb(255 255 255 / 14%); border-radius: 999px; background: rgb(255 255 255 / 7%); color: #dbeafe; font-size: 13px; font-weight: 500; letter-spacing: .08em; backdrop-filter: blur(8px); }
.eyebrow-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 0 4px rgb(217 107 22 / 24%); }
.hero-content h1 { max-width: 620px; font-size: clamp(36px, 4vw, 54px); font-weight: 800; line-height: 1.18; letter-spacing: .015em; text-shadow: 0 4px 18px rgb(0 0 0 / 22%); }
.hero-content h1 em { color: #60a5fa; font-style: normal; }
.hero-content p { max-width: 520px; margin: 16px 0 28px; color: #cbd5e1; font-size: clamp(14px, 1.35vw, 17px); line-height: 1.75; }
.hero-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 14px; }
.ghost-link { display: inline-flex; align-items: center; justify-content: center; min-height: 44px; padding: 0 24px; border: 1px solid rgb(255 255 255 / 26%); border-radius: 8px; color: #f8fafc; background: rgb(255 255 255 / 8%); font-size: 14px; font-weight: 600; backdrop-filter: blur(8px); transition: background .2s ease, border-color .2s ease, transform .2s ease; }
.ghost-link:hover { border-color: rgb(255 255 255 / 50%); background: rgb(255 255 255 / 15%); transform: translateY(-2px); }
.hero-metrics { display: flex; gap: 32px; margin-top: 34px; padding-top: 22px; border-top: 1px solid rgb(255 255 255 / 14%); }
.hero-metric { display: flex; flex-direction: column; gap: 2px; }
.hero-metric strong { color: #fff; font-size: 20px; font-weight: 700; font-variant-numeric: tabular-nums; letter-spacing: .01em; }
.hero-metric span { color: #94a3b8; font-size: 12px; }
.mobile-hero { display: none; }
@media (max-width: 767px) {
  .desktop-hero { display: none; }
  .mobile-hero { display: block; height: 256px; margin-top: 6px; }
  .mobile-slide { position: relative; height: 100%; overflow: hidden; border-radius: 14px; background: var(--brand-deep); box-shadow: 0 12px 28px rgb(11 27 46 / 18%); }
  .mobile-slide__bg { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: 75% center; }
  .mobile-slide__shade { position: absolute; inset: 0; background: linear-gradient(95deg, rgb(11 27 46 / 95%) 0%, rgb(15 44 82 / 78%) 52%, rgb(11 27 46 / 16%) 100%); }
  .mobile-slide__content { position: relative; z-index: 1; display: flex; height: 100%; flex-direction: column; align-items: flex-start; justify-content: center; padding: 22px; color: #fff; }
  .mobile-slide__heading { font-size: clamp(24px, 6.8vw, 30px); font-weight: 800; line-height: 1.32; letter-spacing: .02em; }
  .mobile-slide__heading em { color: #60a5fa; font-style: normal; }
  .mobile-slide p { display: flex; align-items: center; gap: 7px; margin: 10px 0 18px; color: #dbeafe; font-size: 12px; white-space: nowrap; }
  .mobile-slide p span { width: 10px; height: 1px; background: rgb(255 255 255 / 45%); }
  .mobile-slide a { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 18px; border: 1px solid rgb(255 255 255 / 22%); border-radius: 999px; color: #fff; background: linear-gradient(120deg, var(--brand), #2970ff); box-shadow: 0 6px 16px rgb(21 94 239 / 32%); font-size: 13px; font-weight: 600; }
  .mobile-hero :deep(.el-carousel) { height: 100%; }
  .mobile-hero :deep(.el-carousel__indicators--horizontal) { bottom: 4px; }
  .mobile-hero :deep(.el-carousel__indicator--horizontal) { padding: 8px 3px; }
  .mobile-hero :deep(.el-carousel__button) { background: #fff; }
}
@media (max-width: 360px) { .mobile-hero { height: 232px; } .mobile-slide__content { padding: 17px; } .mobile-slide__heading { font-size: 23px; } }
</style>
