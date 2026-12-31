import { ref } from 'vue'

export const THEMES = [
  { id: 'teal', name: '清爽蓝绿', desc: '默认推荐' },
  { id: 'cream', name: '暖调米白', desc: '柔和护眼' },
  { id: 'dark', name: '深色模式', desc: '夜间使用' },
]

export const theme = ref(document.documentElement.dataset.theme || 'teal')

export function setTheme(name) {
  if (!THEMES.some((t) => t.id === name)) return
  document.documentElement.dataset.theme = name
  theme.value = name
  try {
    localStorage.setItem('pb-theme', name)
  } catch (e) {}
}
