<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import { todayStr } from '../utils'

const route = useRoute()
const router = useRouter()
const editingId = computed(() => route.params.id || null)
const original = ref(null)
const categories = ref([])
const paymentMethods = ref([])
const tags = ref([])
const merchants = ref([])
const error = ref('')
const saving = ref(false)

const form = reactive({
  type: 'expense',
  amount: '',
  category_id: null,
  payment_method_id: null,
  date: todayStr(),
  merchant: '',
  note: '',
  tag_ids: [],
})

const directionCats = computed(() =>
  categories.value.filter(
    (c) =>
      c.direction === form.type &&
      (c.is_active || (original.value && original.value.category_id === c.id)),
  ),
)
const methodOptions = computed(() =>
  paymentMethods.value.filter(
    (p) => p.is_active || (original.value && original.value.payment_method_id === p.id),
  ),
)
const tagOptions = computed(() =>
  tags.value.filter((t) => t.is_active || form.tag_ids.includes(t.id)),
)

function onTypeChange() {
  if (form.category_id && !directionCats.value.some((c) => c.id === form.category_id)) {
    form.category_id = null
  }
}

onMounted(async () => {
  try {
    const [cs, ps, ts, ms] = await Promise.all([
      api('/categories'),
      api('/payment-methods'),
      api('/tags'),
      api('/merchants/suggestions'),
    ])
    categories.value = cs
    paymentMethods.value = ps
    tags.value = ts
    merchants.value = ms
    if (editingId.value) {
      const rec = await api(`/records/${editingId.value}`)
      original.value = rec
      Object.assign(form, {
        type: rec.type,
        amount: rec.amount,
        category_id: rec.category_id,
        payment_method_id: rec.payment_method_id,
        date: rec.date,
        merchant: rec.merchant,
        note: rec.note,
        tag_ids: rec.tags.map((t) => t.id),
      })
    }
  } catch (e) {
    error.value = e.message
  }
})

async function submit() {
  error.value = ''
  if (!form.category_id) {
    error.value = '请选择费用类型'
    return
  }
  if (!form.payment_method_id) {
    error.value = '请选择支付方式'
    return
  }
  saving.value = true
  try {
    const payload = {
      type: form.type,
      amount: form.amount,
      category_id: form.category_id,
      payment_method_id: form.payment_method_id,
      date: form.date,
      merchant: form.merchant,
      note: form.note,
      tag_ids: form.tag_ids,
    }
    if (editingId.value) {
      await api(`/records/${editingId.value}`, { method: 'PUT', body: payload })
    } else {
      await api('/records', { method: 'POST', body: payload })
    }
    router.push('/')
  } catch (e) {
    error.value = e.message
  } finally {
    saving.value = false
  }
}

async function remove() {
  if (!confirm('确定删除这条记录吗？')) return
  try {
    await api(`/records/${editingId.value}`, { method: 'DELETE' })
    router.push('/')
  } catch (e) {
    error.value = e.message
  }
}
</script>

<template>
  <div class="page">
    <div class="topbar">
      <button class="back-btn" type="button" @click="router.back()">‹ 返回</button>
      <span>{{ editingId ? '编辑记录' : '记一笔' }}</span>
      <span></span>
    </div>

    <form class="card form-card form" @submit.prevent="submit">
      <div class="segmented">
        <button
          type="button"
          class="seg-btn"
          :class="{ active: form.type === 'expense' }"
          @click="form.type = 'expense'; onTypeChange()"
        >
          支出
        </button>
        <button
          type="button"
          class="seg-btn"
          :class="{ active: form.type === 'income' }"
          @click="form.type = 'income'; onTypeChange()"
        >
          收入
        </button>
      </div>

      <label class="field">
        <span>金额（元）</span>
        <input
          v-model.trim="form.amount"
          class="input amount-input"
          inputmode="decimal"
          placeholder="0.00"
          required
        >
      </label>

      <label class="field">
        <span>费用类型</span>
        <select v-model="form.category_id" class="input" required>
          <option disabled :value="null">请选择</option>
          <option v-for="c in directionCats" :key="c.id" :value="c.id">
            {{ c.name }}{{ !c.is_active ? '（已停用）' : '' }}
          </option>
        </select>
      </label>

      <label class="field">
        <span>支付方式</span>
        <select v-model="form.payment_method_id" class="input" required>
          <option disabled :value="null">请选择</option>
          <option v-for="p in methodOptions" :key="p.id" :value="p.id">
            {{ p.name }}{{ !p.is_active ? '（已停用）' : '' }}
          </option>
        </select>
      </label>

      <label class="field">
        <span>日期</span>
        <input v-model="form.date" type="date" class="input" required>
      </label>

      <label class="field">
        <span>商家（选填）</span>
        <input v-model.trim="form.merchant" class="input" list="merchant-list" placeholder="如：楼下超市">
        <datalist id="merchant-list">
          <option v-for="m in merchants" :key="m" :value="m" />
        </datalist>
      </label>

      <div class="field">
        <span>标签（可多选）</span>
        <div v-if="tagOptions.length" class="tag-checks">
          <label v-for="t in tagOptions" :key="t.id" class="tag-check">
            <input v-model="form.tag_ids" type="checkbox" :value="t.id">
            <span>#{{ t.name }}{{ !t.is_active ? '（已停用）' : '' }}</span>
          </label>
        </div>
        <p v-else class="muted small">还没有标签，可在「设置」里添加</p>
      </div>

      <label class="field">
        <span>备注（选填）</span>
        <textarea v-model.trim="form.note" class="input" rows="2" placeholder="一些说明"></textarea>
      </label>

      <p v-if="error" class="error">{{ error }}</p>

      <button class="btn btn-primary btn-block" :disabled="saving">
        {{ editingId ? '保存修改' : '保存' }}
      </button>
      <button v-if="editingId" type="button" class="btn btn-danger btn-block" @click="remove">
        删除记录
      </button>
    </form>
  </div>
</template>
