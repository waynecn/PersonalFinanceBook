import { reactive } from 'vue'
import { api } from './api'

export const auth = reactive({ user: null })

export async function loadUser() {
  try {
    auth.user = await api('/auth/me')
    return true
  } catch (e) {
    auth.user = null
    return false
  }
}

export async function logout() {
  try {
    await api('/auth/logout', { method: 'POST' })
  } finally {
    auth.user = null
  }
}
