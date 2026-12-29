import { createApp } from 'vue'
import { createPinia } from 'pinia'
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
window.addEventListener('auth:unauthorized', () => {
  userStore.logout()
  cartStore.clear()
  const current = router.currentRoute.value
  if (current.name !== 'login') {
    void router.push({ name: 'login', query: { redirect: current.fullPath } })
  }
})
