import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import App from './App.vue'
import router from './router'
import { useAuthStore } from './stores/auth'
import './styles/index.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(ElementPlus, { locale: zhCn })
app.mount('#app')

const authStore = useAuthStore()
let handlingUnauthorized = false

window.addEventListener('admin-auth:unauthorized', () => {
  if (handlingUnauthorized) return
  handlingUnauthorized = true
  authStore.clearSession()
  const current = router.currentRoute.value
  const navigation = current.name !== 'login'
    ? router.replace({ name: 'login', query: { redirect: current.fullPath } })
    : Promise.resolve()
  void navigation.finally(() => {
    handlingUnauthorized = false
  })
})
