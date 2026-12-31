import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { authApi } from '@/api/auth'
import type { AuthUser } from '@/types/shop'

const STORAGE_KEY = 'hengtai_access_token'

export const useUserStore = defineStore('user', () => {
  const token = ref(localStorage.getItem(STORAGE_KEY) ?? '')
  const user = ref<AuthUser | null>(null)
  const isLoggedIn = computed(() => Boolean(token.value))

  function setSession(value: string, profile: AuthUser) {
    token.value = value
    user.value = profile
    localStorage.setItem(STORAGE_KEY, value)
  }

  function setUser(profile: AuthUser) {
    user.value = profile
  }

  function clearSession() {
    token.value = ''
    user.value = null
    localStorage.removeItem(STORAGE_KEY)
  }

  async function logout() {
    if (token.value) {
      await authApi.logout().catch(() => {})
    }
    clearSession()
  }

  return { token, user, isLoggedIn, setSession, setUser, clearSession, logout }
})
