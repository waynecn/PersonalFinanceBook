<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import { auth } from '../auth'

const router = useRouter()
const route = useRoute()
const needsSetup = ref(false)
const loading = ref(true)
const error = ref('')
const form = reactive({ username: '', password: '', confirm: '' })

onMounted(async () => {
  try {
    const res = await api('/auth/setup-status')
    needsSetup.value = res.needs_setup
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
})

async function submit() {
  error.value = ''
  if (needsSetup.value && form.password !== form.confirm) {
    error.value = '两次输入的密码不一致'
    return
  }
  loading.value = true
  try {
    const path = needsSetup.value ? '/auth/register' : '/auth/login'
    const user = await api(path, {
      method: 'POST',
      body: { username: form.username, password: form.password },
    })
    auth.user = user
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    router.push(redirect)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="topbar"><span>我的账本</span></div>
    <div class="card login-card">
      <h1 class="login-title">{{ needsSetup ? '首次使用 · 创建管理员账号' : '登录' }}</h1>
      <p v-if="needsSetup" class="muted small">
        第一个注册的用户将成为管理员，之后由管理员创建其他账号。
      </p>
      <form class="form" @submit.prevent="submit">
        <label class="field">
          <span>用户名</span>
          <input
            v-model.trim="form.username"
            class="input"
            autocomplete="username"
            placeholder="3–32 位字母、数字或下划线"
            required
          >
        </label>
        <label class="field">
          <span>密码</span>
          <input
            v-model="form.password"
            type="password"
            class="input"
            :autocomplete="needsSetup ? 'new-password' : 'current-password'"
            placeholder="至少 8 位"
            required
          >
        </label>
        <label v-if="needsSetup" class="field">
          <span>确认密码</span>
          <input v-model="form.confirm" type="password" class="input" autocomplete="new-password" required>
        </label>
        <p v-if="error" class="error">{{ error }}</p>
        <button class="btn btn-primary btn-block" :disabled="loading">
          {{ needsSetup ? '创建并登录' : '登录' }}
        </button>
      </form>
    </div>
  </div>
</template>
