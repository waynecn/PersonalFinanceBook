<script setup>
import { ref } from 'vue'
import { api } from '../api'

const props = defineProps({
  title: { type: String, required: true },
  items: { type: Array, required: true },
  apiPath: { type: String, required: true },
  showDirection: { type: Boolean, default: false },
})
const emit = defineEmits(['refresh', 'error'])

const newName = ref('')
const newDirection = ref('expense')
const editingId = ref(null)
const editName = ref('')

async function run(fn) {
  try {
    await fn()
    emit('refresh')
  } catch (e) {
    emit('error', e.message)
  }
}

function add() {
  if (!newName.value.trim()) return
  const body = props.showDirection
    ? { name: newName.value, direction: newDirection.value }
    : { name: newName.value }
  run(async () => {
    await api(props.apiPath, { method: 'POST', body })
    newName.value = ''
  })
}

function startEdit(item) {
  editingId.value = item.id
  editName.value = item.name
}

function saveEdit(item) {
  run(async () => {
    await api(`${props.apiPath}/${item.id}`, { method: 'PATCH', body: { name: editName.value } })
    editingId.value = null
  })
}

function toggle(item) {
  run(() =>
    api(`${props.apiPath}/${item.id}`, {
      method: 'PATCH',
      body: { is_active: !item.is_active },
    }),
  )
}

function remove(item) {
  if (!confirm(`确定删除「${item.name}」吗？`)) return
  run(() => api(`${props.apiPath}/${item.id}`, { method: 'DELETE' }))
}
</script>

<template>
  <div class="card section">
    <h2 class="section-title">{{ title }}</h2>
    <p v-if="items.length === 0" class="muted small">暂无，可在下方添加</p>
    <div v-for="item in items" :key="item.id" class="tax-row">
      <template v-if="editingId === item.id">
        <input v-model.trim="editName" class="input tax-edit" @keyup.enter="saveEdit(item)">
        <button class="btn btn-small btn-primary" @click="saveEdit(item)">保存</button>
        <button class="btn btn-small" @click="editingId = null">取消</button>
      </template>
      <template v-else>
        <span class="tax-name">
          {{ item.name }}
          <span v-if="showDirection" class="badge">{{ item.direction === 'income' ? '收入' : '支出' }}</span>
          <span v-if="!item.is_active" class="badge badge-muted">已停用</span>
        </span>
        <span class="tax-actions">
          <button class="btn btn-small" @click="startEdit(item)">改名</button>
          <button class="btn btn-small" @click="toggle(item)">{{ item.is_active ? '停用' : '启用' }}</button>
          <button class="btn btn-small btn-danger-outline" @click="remove(item)">删除</button>
        </span>
      </template>
    </div>
    <div class="tax-add">
      <input v-model.trim="newName" class="input" placeholder="新名称" @keyup.enter="add">
      <select v-if="showDirection" v-model="newDirection" class="input tax-dir">
        <option value="expense">支出</option>
        <option value="income">收入</option>
      </select>
      <button class="btn btn-primary btn-small" @click="add">添加</button>
    </div>
  </div>
</template>
