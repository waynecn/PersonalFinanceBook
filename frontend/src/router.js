import { createRouter, createWebHistory } from 'vue-router'
import { auth, loadUser } from './auth'

const routes = [
  { path: '/login', component: () => import('./views/LoginView.vue'), meta: { public: true } },
  { path: '/', component: () => import('./views/HomeView.vue') },
  { path: '/record/new', component: () => import('./views/RecordFormView.vue') },
  { path: '/record/:id/edit', component: () => import('./views/RecordFormView.vue'), props: true },
  { path: '/stats', component: () => import('./views/StatsView.vue') },
  { path: '/settings', component: () => import('./views/SettingsView.vue') },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  if (to.meta.public) return true
  if (!auth.user) {
    const ok = await loadUser()
    if (!ok) return { path: '/login', query: { redirect: to.fullPath } }
  }
  return true
})

export default router
