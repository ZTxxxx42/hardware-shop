<script setup lang="ts">
import { ArrowRight, Location, Medal, User } from '@element-plus/icons-vue'
import factoryUrl from '@/assets/scenes/factory-building.webp'

const stats = [
  { value: '10+', label: '年工业五金供应经验', icon: Medal },
  { value: '1,000+', label: '稳定合作制造与工程客户', icon: User },
  { value: '全国直发', label: '多仓协同高效履约', icon: Location },
]
</script>

<template>
  <section class="about-section section" aria-labelledby="about-title">
    <div class="about-grid container">
      <div class="about-visual">
        <img :src="factoryUrl" alt="恒泰五金现代化智能仓储与物流配送中心" width="1200" height="675" loading="lazy" decoding="async" />
        <span>HENGTAI SMART WAREHOUSE</span>
      </div>
      <div class="about-copy">
        <div class="about-title"><h2 id="about-title">关于恒泰五金</h2><span>ABOUT HENGTAI</span></div>
        <p>恒泰五金商贸有限公司是一家专注于工业级五金产品批发与零售的供应链企业，主营紧固件、手动与电动工具、建筑五金及精密机械配件。</p>
        <p>依托标准化高架仓储与透明的分级价格体系，我们为制造工厂、工程承包商与维修团队提供稳定现货与可追踪的采购履约体验。</p>
        <RouterLink class="primary-link" to="/about">了解企业实力<el-icon><ArrowRight /></el-icon></RouterLink>
      </div>
      <div class="about-stats">
        <div v-for="stat in stats" :key="stat.label" class="stat-item">
          <div class="stat-icon"><el-icon :size="22"><component :is="stat.icon" /></el-icon></div>
          <div><strong>{{ stat.value }}</strong><span>{{ stat.label }}</span></div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.about-section { background: #fff; }
.about-grid { display: grid; grid-template-columns: 1.15fr 1fr .58fr; align-items: center; gap: 36px; }
.about-visual { position: relative; overflow: hidden; border: 1px solid var(--line); border-radius: 12px; box-shadow: var(--shadow-sm); }
.about-visual img { width: 100%; aspect-ratio: 16 / 10; object-fit: cover; transition: transform .4s ease; }
.about-visual:hover img { transform: scale(1.03); }
.about-visual > span { position: absolute; bottom: 12px; left: 12px; padding: 6px 12px; border-radius: 6px; color: #f8fafc; background: rgb(11 27 46 / 82%); font-family: Arial, sans-serif; font-size: 10px; font-weight: 600; letter-spacing: .14em; backdrop-filter: blur(6px); }
.about-title { display: flex; flex-direction: column; margin-bottom: 16px; }
.about-title h2 { font-size: 28px; font-weight: 750; color: var(--ink); }
.about-title span { margin-top: 2px; color: var(--brand); font-family: Arial, sans-serif; font-size: 11px; font-weight: 600; letter-spacing: .16em; }
.about-copy > p { margin-bottom: 12px; color: var(--muted); font-size: 14px; line-height: 1.85; text-align: justify; }
.about-copy .primary-link { min-height: 40px; margin-top: 10px; border-radius: 8px; font-size: 13px; }
.about-stats { display: flex; flex-direction: column; gap: 14px; }
.stat-item { display: flex; align-items: center; gap: 14px; padding: 16px 18px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); }
.stat-icon { display: grid; width: 42px; height: 42px; flex: 0 0 auto; place-items: center; border-radius: 9px; color: var(--brand); background: var(--brand-light); }
.stat-item > div:last-child { display: flex; flex-direction: column; }
.stat-item strong { color: var(--ink); font-size: 19px; font-weight: 750; font-variant-numeric: tabular-nums; line-height: 1.25; }
.stat-item span { margin-top: 2px; color: var(--muted); font-size: 12px; }
@media (max-width: 1040px) { .about-grid { grid-template-columns: 1fr 1fr; } .about-stats { display: none; } }
@media (max-width: 767px) { .about-section { display: none; } }
</style>
