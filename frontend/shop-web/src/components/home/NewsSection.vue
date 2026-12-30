<script setup lang="ts">
import { ArrowRight } from '@element-plus/icons-vue'
import { newsItems } from '@/data/home'
import fastenersUrl from '@/assets/products/bolt.webp'
import drillUrl from '@/assets/products/drill.webp'
import bearingUrl from '@/assets/products/bearing.webp'
</script>

<template>
  <section class="news-section" aria-labelledby="news-title">
    <div class="news-grid container">
      <div class="news-intro">
        <h2 id="news-title">新闻资讯</h2><span>NEWS CENTER</span><p>了解行业动态，掌握选型与采购资讯</p>
        <RouterLink class="news-more" to="/news">查看更多<el-icon><ArrowRight /></el-icon></RouterLink>
      </div>
      <div class="news-list">
        <img :src="fastenersUrl" alt="304 不锈钢紧固件" width="720" height="540" loading="lazy" decoding="async" />
        <div>
          <RouterLink v-for="news in newsItems" :key="news.id" to="/news" class="news-item">
            <time><strong>{{ news.date }}</strong><span>{{ news.year }}</span></time>
            <div><h3>{{ news.title }}</h3><p>{{ news.summary }}</p></div>
          </RouterLink>
        </div>
      </div>
      <RouterLink class="news-promo" to="/products">
        <img class="promo-bearing" :src="bearingUrl" alt="" loading="lazy" decoding="async" />
        <img class="promo-drill" :src="drillUrl" alt="" loading="lazy" decoding="async" />
        <div class="promo-scrim" aria-hidden="true"></div>
        <div class="promo-copy">
          <h3>精工五金<br />成就稳定工程</h3>
          <p>标准现货 · 分级核价 · 准时履约</p>
          <span>立即选型<el-icon><ArrowRight /></el-icon></span>
        </div>
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.news-section { padding: 14px 0 54px; background: #fff; }
.news-grid { display: grid; grid-template-columns: .55fr 1.25fr .92fr; align-items: center; gap: 34px; padding-top: 34px; border-top: 1px solid var(--line); }
.news-intro h2 { font-size: 25px; font-weight: 750; color: var(--ink); }
.news-intro > span { color: var(--brand); font-family: Arial, sans-serif; font-size: 11px; font-weight: 600; letter-spacing: .12em; }
.news-intro p { margin-top: 12px; color: var(--muted); font-size: 13px; }
.news-more { display: inline-flex; align-items: center; gap: 10px; margin-top: 18px; padding: 6px 15px; border: 1px solid var(--line); border-radius: 999px; color: var(--ink); font-size: 12px; font-weight: 500; transition: border-color .2s, color .2s; }
.news-more:hover { border-color: var(--brand); color: var(--brand); }
.news-list { display: grid; grid-template-columns: 152px 1fr; align-items: center; gap: 18px; }
.news-list > img { width: 152px; height: 152px; border: 1px solid var(--line); border-radius: 10px; object-fit: cover; background: var(--surface); }
.news-item { display: grid; grid-template-columns: 54px 1fr; gap: 12px; }
.news-item + .news-item { margin-top: 18px; }
.news-item time { display: flex; flex-direction: column; padding-top: 2px; color: var(--brand); font-variant-numeric: tabular-nums; }
.news-item time strong { font-size: 17px; font-weight: 700; }
.news-item time span { color: #94a3b8; font-size: 11px; }
.news-item h3 { overflow: hidden; color: var(--ink); font-size: 14px; font-weight: 600; text-overflow: ellipsis; white-space: nowrap; }
.news-item p { display: -webkit-box; margin-top: 4px; overflow: hidden; color: var(--muted); font-size: 12px; line-height: 1.6; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
.news-item:hover h3 { color: var(--brand); }
.news-promo { position: relative; min-height: 156px; overflow: hidden; border-radius: 12px; color: #fff; background: linear-gradient(125deg, #0b1b2e 0%, #143663 100%); box-shadow: var(--shadow-sm); transition: transform .25s ease, box-shadow .25s ease; }
.news-promo:hover { transform: translateY(-3px); box-shadow: var(--shadow-md); }
.promo-scrim { position: absolute; inset: 0; z-index: 1; background: linear-gradient(95deg, rgb(11 27 46 / 92%) 0%, rgb(11 27 46 / 68%) 55%, rgb(11 27 46 / 18%) 100%); }
.promo-copy { position: relative; z-index: 2; padding: 22px 24px; }
.promo-copy h3 { font-size: 21px; font-weight: 750; line-height: 1.32; letter-spacing: .02em; }
.promo-copy p { margin-top: 6px; color: #cbd5e1; font-size: 11px; }
.promo-copy span { display: inline-flex; align-items: center; gap: 6px; margin-top: 14px; padding: 5px 14px; border-radius: 6px; color: #fff; background: var(--accent); font-size: 12px; font-weight: 600; }
.promo-bearing { position: absolute; right: -14px; bottom: -20px; width: 156px; height: 117px; border-radius: 10px; object-fit: cover; opacity: .45; }
.promo-drill { position: absolute; right: 16px; top: 14px; width: 116px; height: 87px; border-radius: 8px; object-fit: cover; opacity: .82; box-shadow: 0 8px 20px rgb(0 0 0 / 28%); }
@media (max-width: 1050px) { .news-grid { grid-template-columns: .45fr 1.3fr; } .news-promo { display: none; } }
@media (max-width: 767px) { .news-section { display: none; } }
</style>
