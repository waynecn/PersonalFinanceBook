<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const showNav = computed(() => ['/', '/stats', '/settings'].includes(route.path))
</script>

<template>
  <div class="app-shell">
    <router-view />
    <nav v-if="showNav" class="bottom-nav">
      <router-link to="/" exact-active-class="active" active-class="" >账本</router-link>
      <router-link to="/stats" active-class="active">统计</router-link>
      <router-link to="/settings" active-class="active">设置</router-link>
    </nav>
  </div>
</template>
