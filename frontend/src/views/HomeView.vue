<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import { auth } from '../auth'
import { currentMonth, shiftMonth, signedYuan, yuan } from '../utils'

const router = useRouter()
const month = ref(currentMonth())
const summaryRecords = ref([])
const records = ref([])
const categories = ref([])
const paymentMethods = ref([])
const tags = ref([])
const filters = reactive({
  type: '',
  category_id: '',
  payment_method_id: '',
  tag_id: '',
  merchant: '',
})
const loading = ref(false)
const error = ref('')

const hasFilters = computed(() => Object.values(filters).some((v) => v !== ''))
const incomeCents = computed(() =>
  summaryRecords.value.filter((r) => r.type === 'income').reduce((s, r) => s + r.amount_cents, 0),
)
const expenseCents = computed(() =>
  summaryRecords.value.filter((r) => r.type === 'expense').reduce((s, r) => s + r.amount_cents, 0),
)
const balanceCents = computed(() => incomeCents.value - expenseCents.value)

function params(obj) {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(obj)) {
    if (v !== '' && v !== null && v !== undefined) p.set(k, v)
  }
  return p.toString()
}

async function fetchFiltered() {
  const query = {
    month: month.value,
    type: filters.type,
    category_id: filters.category_id,
    payment_method_id: filters.payment_method_id,
    tag_id: filters.tag_id,
    merchant: filters.merchant.trim(),
  }
  records.value = await api('/records?' + params(query))
}

async function loadMonth() {
  loading.value = true
  error.value = ''
  try {
    summaryRecords.value = await api('/records?' + params({ month: month.value }))
    if (hasFilters.value) await fetchFiltered()
    else records.value = summaryRecords.value
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

let timer = null
async function onFiltersChanged() {
  if (!hasFilters.value) {
    records.value = summaryRecords.value
    return
  }
  loading.value = true
  error.value = ''
  try {
    await fetchFiltered()
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

watch(month, loadMonth)
watch(
  () => [filters.type, filters.category_id, filters.payment_method_id, filters.tag_id, filters.merchant],
  () => {
    clearTimeout(timer)
    timer = setTimeout(onFiltersChanged, 250)
  },
)

onMounted(async () => {
  try {
    const [c, p, t] = await Promise.all([api('/categories'), api('/payment-methods'), api('/tags')])
    categories.value = c
    paymentMethods.value = p
    tags.value = t
  } catch (e) {
    error.value = e.message
  }
  loadMonth()
})
</script>

<template>
  <div class="page">
    <div class="topbar">
      <span>我的账本</span>
      <span class="topbar-user">{{ auth.user?.username }}</span>
    </div>

    <div class="summary card">
      <div class="label">本月结余</div>
      <div class="amount" :class="balanceCents >= 0 ? 'income' : 'expense'">¥ {{ signedYuan(balanceCents) }}</div>
      <div class="row">
        <span class="income">收入 ¥{{ yuan(incomeCents) }}</span>
        <span class="expense">支出 ¥{{ yuan(expenseCents) }}</span>
      </div>
    </div>

    <div class="month-bar">
      <button class="icon-btn" type="button" @click="month = shiftMonth(month, -1)">‹</button>
      <input v-model="month" type="month" class="input month-input">
      <button class="icon-btn" type="button" @click="month = shiftMonth(month, 1)">›</button>
    </div>

    <div class="filters">
      <select v-model="filters.type" class="input">
        <option value="">全部类型</option>
        <option value="expense">支出</option>
        <option value="income">收入</option>
      </select>
      <select v-model="filters.category_id" class="input">
        <option value="">全部费用类型</option>
        <option v-for="c in categories" :key="c.id" :value="String(c.id)">
          {{ c.name }}{{ c.direction === 'income' ? '（收入）' : '' }}{{ !c.is_active ? '（已停用）' : '' }}
        </option>
      </select>
      <select v-model="filters.payment_method_id" class="input">
        <option value="">全部支付方式</option>
        <option v-for="p in paymentMethods" :key="p.id" :value="String(p.id)">
          {{ p.name }}{{ !p.is_active ? '（已停用）' : '' }}
        </option>
      </select>
      <select v-model="filters.tag_id" class="input">
        <option value="">全部标签</option>
        <option v-for="t in tags" :key="t.id" :value="String(t.id)">
          #{{ t.name }}{{ !t.is_active ? '（已停用）' : '' }}
        </option>
      </select>
      <input v-model="filters.merchant" class="input filter-merchant" placeholder="商家关键词">
    </div>

    <p v-if="error" class="error pad">{{ error }}</p>

    <div class="list">
      <p v-if="!loading && records.length === 0" class="empty">暂无记录</p>
      <div
        v-for="r in records"
        :key="r.id"
        class="item"
        @click="router.push(`/record/${r.id}/edit`)"
      >
        <span class="dot" :class="r.type"></span>
        <div class="item-main">
          <div class="item-title">
            {{ r.category_name }}<span v-if="r.merchant" class="muted"> · {{ r.merchant }}</span>
          </div>
          <div class="item-sub">
            {{ r.date }} · {{ r.payment_method_name }}<span v-for="t in r.tags" :key="t.id"> · #{{ t.name }}</span><span v-if="r.note"> · {{ r.note }}</span>
          </div>
        </div>
        <span class="amt" :class="r.type">{{ r.type === 'income' ? '+' : '-' }}{{ yuan(r.amount_cents) }}</span>
      </div>
    </div>

    <router-link class="fab" to="/record/new">+ 记一笔</router-link>
  </div>
</template>
