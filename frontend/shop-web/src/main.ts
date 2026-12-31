import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'
import 'element-plus/es/components/loading/style/css'
import App from './App.vue'
import router from './router'
import { useUserStore } from './stores/user'
import { useCartStore } from './stores/cart'
import './assets/styles/index.css'

const app = createApp(App)

app.use(createPinia())
app.use(router)
app.mount('#app')

const userStore = useUserStore()
const cartStore = useCartStore()
let handlingUnauthorized = false

window.addEventListener('auth:unauthorized', () => {
  if (handlingUnauthorized) return
  handlingUnauthorized = true
  userStore.clearSession()
  cartStore.clear()
  const current = router.currentRoute.value
  const navigation = current.name !== 'login'
    ? router.push({ name: 'login', query: { redirect: current.fullPath } })
    : Promise.resolve()
  void navigation.finally(() => {
    handlingUnauthorized = false
  })
})
