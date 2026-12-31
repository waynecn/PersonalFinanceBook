export async function api(path, { method = 'GET', body, ...opts } = {}) {
  const res = await fetch('/api' + path, {
    method,
    credentials: 'same-origin',
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined,
    ...opts,
  })
  let data = null
  const text = await res.text()
  if (text) {
    try {
      data = JSON.parse(text)
    } catch (e) {
      data = null
    }
  }
  if (!res.ok) {
    const err = new Error((data && data.detail) || `请求失败 (${res.status})`)
    err.status = res.status
    throw err
  }
  return data
}
