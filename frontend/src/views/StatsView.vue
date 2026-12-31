<script setup>
import { computed, ref, watch } from 'vue'
import { api } from '../api'
import { currentMonth, currentYear, signedYuan, yuan } from '../utils'

const mode = ref('month')
const month = ref(currentMonth())
const year = ref(currentYear())
const data = ref(null)
const loading = ref(false)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    if (mode.value === 'month') {
      if (!/^\d{4}-\d{2}$/.test(month.value)) return
      data.value = await api('/stats/monthly?month=' + month.value)
    } else {
      const y = String(year.value)
      if (!/^\d{4}$/.test(y)) return
      data.value = await api('/stats/yearly?year=' + y)
    }
  } catch (e) {
    error.value = e.message
    data.value = null
  } finally {
    loading.value = false
  }
}

watch([mode, month, year], load, { immediate: true })

const expenseCats = computed(() =>
  (data.value?.by_category || []).filter((c) => c.direction === 'expense'),
)
const incomeCats = computed(() =>
  (data.value?.by_category || []).filter((c) => c.direction === 'income'),
)
const maxMonth = computed(() => {
  const months = data.value?.months || []
  return Math.max(1, ...months.flatMap((m) => [m.income_cents, m.expense_cents]))
})
const yearTotals = computed(() => {
  const months = data.value?.months || []
  const income = months.reduce((s, m) => s + m.income_cents, 0)
  const expense = months.reduce((s, m) => s + m.expense_cents, 0)
  return { income, expense, balance: income - expense }
})
</script>

<template>
  <div class="page">
    <div class="topbar"><span>统计</span></div>

    <div class="segmented pad-top">
      <button type="button" class="seg-btn" :class="{ active: mode === 'month' }" @click="mode = 'month'">
        月统计
      </button>
      <button type="button" class="seg-btn" :class="{ active: mode === 'year' }" @click="mode = 'year'">
        年统计
      </button>
    </div>

    <div class="month-bar">
      <input v-if="mode === 'month'" v-model="month" type="month" class="input month-input">
      <input v-else v-model="year" type="number" min="2000" max="2100" class="input month-input" placeholder="年份">
    </div>

    <p v-if="error" class="error pad">{{ error }}</p>
    <p v-if="loading" class="muted pad">加载中…</p>

    <template v-if="data && mode === 'month'">
      <div class="summary card">
        <div class="label">{{ data.month }} 结余</div>
        <div class="amount" :class="data.balance_cents >= 0 ? 'income' : 'expense'">
          ¥ {{ signedYuan(data.balance_cents) }}
        </div>
        <div class="row">
          <span class="income">收入 ¥{{ yuan(data.income_cents) }}</span>
          <span class="expense">支出 ¥{{ yuan(data.expense_cents) }}</span>
        </div>
      </div>

      <div class="card section">
        <h2 class="section-title">按费用类型 · 支出</h2>
        <p v-if="expenseCats.length === 0" class="muted small">本月暂无支出</p>
        <div v-for="item in expenseCats" :key="item.category_id" class="bar-row">
          <div class="bar-head">
            <span>{{ item.name }}</span>
            <span>¥{{ yuan(item.total_cents) }} · {{ item.share }}%</span>
          </div>
          <div class="bar-track"><div class="bar-fill expense" :style="{ width: item.share + '%' }"></div></div>
        </div>
      </div>

      <div class="card section">
        <h2 class="section-title">按费用类型 · 收入</h2>
        <p v-if="incomeCats.length === 0" class="muted small">本月暂无收入</p>
        <div v-for="item in incomeCats" :key="item.category_id" class="bar-row">
          <div class="bar-head">
            <span>{{ item.name }}</span>
            <span>¥{{ yuan(item.total_cents) }} · {{ item.share }}%</span>
          </div>
          <div class="bar-track"><div class="bar-fill income" :style="{ width: item.share + '%' }"></div></div>
        </div>
      </div>

      <div class="card section">
        <h2 class="section-title">按支付方式（支出）</h2>
        <p v-if="data.by_payment_method.length === 0" class="muted small">本月暂无支出</p>
        <div v-for="item in data.by_payment_method" :key="item.payment_method_id" class="bar-row">
          <div class="bar-head">
            <span>{{ item.name }}</span>
            <span>¥{{ yuan(item.total_cents) }} · {{ item.share }}%</span>
          </div>
          <div class="bar-track"><div class="bar-fill expense" :style="{ width: item.share + '%' }"></div></div>
        </div>
      </div>

      <div class="card section">
        <h2 class="section-title">按标签（支出）</h2>
        <p v-if="data.by_tag.length === 0" class="muted small">本月没有带标签的支出</p>
        <div v-for="item in data.by_tag" :key="item.tag_id" class="bar-row">
          <div class="bar-head">
            <span>#{{ item.name }}</span>
            <span>¥{{ yuan(item.total_cents) }} · {{ item.share }}%</span>
          </div>
          <div class="bar-track"><div class="bar-fill expense" :style="{ width: item.share + '%' }"></div></div>
        </div>
      </div>
    </template>

    <template v-if="data && mode === 'year'">
      <div class="summary card">
        <div class="label">{{ data.year }} 年结余</div>
        <div class="amount" :class="yearTotals.balance >= 0 ? 'income' : 'expense'">
          ¥ {{ signedYuan(yearTotals.balance) }}
        </div>
        <div class="row">
          <span class="income">收入 ¥{{ yuan(yearTotals.income) }}</span>
          <span class="expense">支出 ¥{{ yuan(yearTotals.expense) }}</span>
        </div>
      </div>

      <div class="card section">
        <h2 class="section-title">逐月收支</h2>
        <div v-for="m in data.months" :key="m.month" class="month-row">
          <div class="bar-head">
            <span>{{ m.month.slice(5) }}月</span>
            <span class="income">收 {{ yuan(m.income_cents) }}</span>
            <span class="expense">支 {{ yuan(m.expense_cents) }}</span>
          </div>
          <div class="bar-track">
            <div class="bar-fill income" :style="{ width: (m.income_cents / maxMonth) * 100 + '%' }"></div>
          </div>
          <div class="bar-track">
            <div class="bar-fill expense" :style="{ width: (m.expense_cents / maxMonth) * 100 + '%' }"></div>
          </div>
        </div>
      </div>

      <div class="card section">
        <h2 class="section-title">全年按费用类型 · 支出</h2>
        <p v-if="expenseCats.length === 0" class="muted small">全年暂无支出</p>
        <div v-for="item in expenseCats" :key="item.category_id" class="bar-row">
          <div class="bar-head">
            <span>{{ item.name }}</span>
            <span>¥{{ yuan(item.total_cents) }} · {{ item.share }}%</span>
          </div>
          <div class="bar-track"><div class="bar-fill expense" :style="{ width: item.share + '%' }"></div></div>
        </div>
      </div>

      <div class="card section">
        <h2 class="section-title">全年按费用类型 · 收入</h2>
        <p v-if="incomeCats.length === 0" class="muted small">全年暂无收入</p>
        <div v-for="item in incomeCats" :key="item.category_id" class="bar-row">
          <div class="bar-head">
            <span>{{ item.name }}</span>
            <span>¥{{ yuan(item.total_cents) }} · {{ item.share }}%</span>
          </div>
          <div class="bar-track"><div class="bar-fill income" :style="{ width: item.share + '%' }"></div></div>
        </div>
      </div>
    </template>
  </div>
</template>
