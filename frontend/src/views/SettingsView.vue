<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import { auth, logout } from '../auth'
import { THEMES, theme, setTheme } from '../theme'
import TaxonomyList from '../components/TaxonomyList.vue'

const router = useRouter()
const categories = ref([])
const paymentMethods = ref([])
const tags = ref([])
const error = ref('')

const users = ref([])
const newUser = reactive({ username: '', password: '', is_admin: false })
const adminError = ref('')

async function loadTaxonomy() {
  try {
    const [c, p, t] = await Promise.all([api('/categories'), api('/payment-methods'), api('/tags')])
    categories.value = c
    paymentMethods.value = p
    tags.value = t
  } catch (e) {
    error.value = e.message
  }
}

async function loadUsers() {
  try {
    users.value = await api('/admin/users')
  } catch (e) {
    adminError.value = e.message
  }
}

async function createUser() {
  adminError.value = ''
  try {
    await api('/admin/users', { method: 'POST', body: { ...newUser } })
    newUser.username = ''
    newUser.password = ''
    newUser.is_admin = false
    await loadUsers()
  } catch (e) {
    adminError.value = e.message
  }
}

async function toggleUser(u) {
  adminError.value = ''
  try {
    await api(`/admin/users/${u.id}`, { method: 'PATCH', body: { is_active: !u.is_active } })
    await loadUsers()
  } catch (e) {
    adminError.value = e.message
  }
}

async function resetPassword(u) {
  const password = prompt(`为「${u.username}」设置新密码（至少 8 位）：`)
  if (!password) return
  adminError.value = ''
  try {
    await api(`/admin/users/${u.id}/reset-password`, { method: 'POST', body: { password } })
    alert('密码已重置，该用户需要重新登录')
  } catch (e) {
    adminError.value = e.message
  }
}

async function doLogout() {
  await logout()
  router.push('/login')
}

onMounted(() => {
  loadTaxonomy()
  if (auth.user?.is_admin) loadUsers()
})
</script>

<template>
  <div class="page">
    <div class="topbar"><span>设置</span></div>

    <div class="card section">
      <h2 class="section-title">主题配色</h2>
      <div class="theme-options">
        <button
          v-for="t in THEMES"
          :key="t.id"
          type="button"
          class="theme-option"
          :class="[t.id, { active: theme === t.id }]"
          @click="setTheme(t.id)"
        >
          <span class="theme-swatch" :class="t.id"></span>
          <span>
            <strong>{{ t.name }}</strong>
            <small class="muted">{{ t.desc }}</small>
          </span>
        </button>
      </div>
    </div>

    <p v-if="error" class="error pad">{{ error }}</p>

    <TaxonomyList
      title="费用类型"
      :items="categories"
      api-path="/categories"
      :show-direction="true"
      @refresh="loadTaxonomy"
      @error="error = $event"
    />
    <TaxonomyList
      title="支付方式"
      :items="paymentMethods"
      api-path="/payment-methods"
      @refresh="loadTaxonomy"
      @error="error = $event"
    />
    <TaxonomyList
      title="标签"
      :items="tags"
      api-path="/tags"
      @refresh="loadTaxonomy"
      @error="error = $event"
    />

    <div v-if="auth.user?.is_admin" class="card section">
      <h2 class="section-title">账号管理（管理员）</h2>
      <p v-if="adminError" class="error">{{ adminError }}</p>
      <div v-for="u in users" :key="u.id" class="tax-row">
        <span class="tax-name">
          {{ u.username }}
          <span v-if="u.is_admin" class="badge">管理员</span>
          <span v-if="!u.is_active" class="badge badge-muted">已停用</span>
        </span>
        <span class="tax-actions">
          <button class="btn btn-small" @click="resetPassword(u)">重置密码</button>
          <button class="btn btn-small" :disabled="u.id === auth.user.id" @click="toggleUser(u)">
            {{ u.is_active ? '停用' : '启用' }}
          </button>
        </span>
      </div>
      <div class="admin-add">
        <input v-model.trim="newUser.username" class="input" placeholder="用户名">
        <input v-model="newUser.password" type="password" class="input" placeholder="初始密码（至少 8 位）">
        <label class="tag-check"><input v-model="newUser.is_admin" type="checkbox"><span>设为管理员</span></label>
        <button class="btn btn-primary btn-small" @click="createUser">新建账号</button>
      </div>
    </div>

    <div class="pad">
      <button class="btn btn-block" @click="doLogout">退出登录</button>
    </div>
  </div>
</template>
