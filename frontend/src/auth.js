import { reactive, readonly } from 'vue'

const state = reactive({ user: null, ready: false, error: '' })
export const auth = readonly(state)
let access = null
let csrf = null
let refreshing = null

async function request(path, { method = 'GET', body, token } = {}) {
  const response = await fetch(`/api/accounts/${path}/`, {
    method,
    credentials: 'same-origin',
    headers: {
      ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      ...(method !== 'GET' && csrf ? { 'X-CSRFToken': csrf } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  })
  const data = response.status === 204 ? null : await response.json()
  if (!response.ok) {
    const error = new Error(data?.error?.message || '요청을 처리하지 못했습니다.')
    error.status = response.status
    error.fields = data?.error?.fields || {}
    throw error
  }
  return data
}

async function getCsrf() {
  csrf = (await request('csrf')).csrf_token
}

export async function signup(payload) {
  await getCsrf()
  return request('signup', { method: 'POST', body: payload })
}

export async function login(payload) {
  await getCsrf()
  const data = await request('login', { method: 'POST', body: payload })
  access = data.access
  csrf = data.csrf_token
  state.user = data.user
  state.error = ''
}

async function refresh() {
  if (!refreshing) {
    refreshing = (async () => {
      await getCsrf()
      access = (await request('token/refresh', { method: 'POST', body: {} })).access
    })().finally(() => { refreshing = null })
  }
  return refreshing
}

export async function loadMe() {
  try {
    state.user = (await request('me', { token: access })).user
  } catch (error) {
    if (error.status !== 401) throw error
    await refresh()
    state.user = (await request('me', { token: access })).user
  }
}

export async function restoreAuth() {
  state.ready = false
  state.error = ''
  try {
    await refresh()
    await loadMe()
  } catch (error) {
    access = null
    state.user = null
    if (error.status !== 401) state.error = '로그인 상태를 확인하지 못했습니다. 다시 시도해 주세요.'
  } finally {
    state.ready = true
  }
}

export async function logout() {
  await getCsrf()
  await request('logout', { method: 'POST', body: {} })
  access = null
  state.user = null
}

export async function accountRequest(path, options = {}) {
  try {
    return await request(path, { ...options, token: access })
  } catch (error) {
    if (error.status !== 401) throw error
    try {
      await refresh()
      return await request(path, { ...options, token: access })
    } catch (retryError) {
      if (retryError.status === 401) {
        access = null
        state.user = null
      }
      throw retryError
    }
  }
}

export async function updateNickname(nickname) {
  const data = await accountRequest('me', { method: 'PATCH', body: { nickname } })
  state.user = data.user
}
