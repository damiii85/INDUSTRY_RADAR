import { reactive, readonly } from 'vue'
import { apiRequest } from './api'

const state = reactive({ user: null, ready: false, error: '' })
export const auth = readonly(state)
let access = null
let csrf = null
let refreshing = null

async function request(path, { method = 'GET', body, token } = {}) {
  return apiRequest(`/api/accounts/${path}/`, { method, body, token, csrf })
}

async function getCsrf() {
  csrf = (await request('csrf')).csrf_token
}

export async function signup(payload) {
  await getCsrf()
  return request('signup', { method: 'POST', body: payload })
}

export async function startSocialLogin(provider, next = '/companies', consent = {}) {
  await getCsrf()
  return request(`social/${provider}/start`, { method: 'POST', body: { next, ...consent } })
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
    const session = await request('session-status')
    if (!session.has_refresh_cookie) { access = null; state.user = null; return }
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
  return authenticatedRequest(`/api/accounts/${path}/`, options)
}

export async function authenticatedRequest(path, options = {}) {
  try {
    return await apiRequest(path, { ...options, token: access, csrf })
  } catch (error) {
    if (error.status !== 401) throw error
    try {
      await refresh()
      return await apiRequest(path, { ...options, token: access, csrf })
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

export async function acceptMemberConsent(payload) {
  await getCsrf()
  const result = await accountRequest('me/consents', { method: 'POST', body: payload })
  state.user = result.user
}

export async function withdrawMemberConsent() {
  await getCsrf()
  await accountRequest('me/consents', { method: 'DELETE', body: {} })
  access = null
  state.user = null
}
