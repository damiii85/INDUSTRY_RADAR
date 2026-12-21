<script setup>
import logo from '../assets/industry-radar-logo.png'
import { ref } from 'vue'
import { auth, logout } from '../auth'

const pending = ref(false)
const error = ref('')
async function signOut() {
  if (pending.value) return
  pending.value = true
  error.value = ''
  try {
    await logout()
    window.location.assign('/')
  } catch {
    error.value = '로그아웃하지 못했습니다. 다시 시도해 주세요.'
  } finally {
    pending.value = false
  }
}

defineProps({
  light: Boolean,
  isAuthenticated: Boolean,
})

const companySearch = /^\/companies\/?$/.test(window.location.pathname)
const companyCompare = /^\/companies\/compare\/?$/.test(window.location.pathname)
const companySection = /^\/companies(?:\/|$)/.test(window.location.pathname)
const communitySection = /^\/insights(?:\/|$)/.test(window.location.pathname)
const myPage = /^\/mypage(?:\/|$)/.test(window.location.pathname)
</script>

<template>
  <header class="site-header" :class="{ 'light-header': light, 'search-header': companySection }">
    <div class="header-inner">
      <a class="brand" :href="isAuthenticated ? '/companies' : '/'">
        <img :src="logo" :alt="isAuthenticated ? 'INDUSTRY RADAR 기업 검색' : 'INDUSTRY RADAR 홈'" width="2172" height="724" />
      </a>

      <nav class="account-links" aria-label="주 메뉴">
        <a href="/companies" :aria-current="companySearch ? 'page' : companySection && !companyCompare ? 'location' : undefined">기업 검색</a>
        <a href="/companies/compare" :aria-current="companyCompare ? 'page' : undefined">기업 비교</a>
        <a href="/insights" :aria-current="communitySection ? 'location' : undefined">커뮤니티</a>
        <template v-if="isAuthenticated">
          <a href="/mypage" :aria-current="myPage ? 'page' : undefined">마이페이지</a>
          <button type="button" :disabled="pending" @click="signOut">{{ pending ? '처리 중…' : '로그아웃' }}</button>
        </template>
        <template v-else-if="auth.ready">
          <a href="/login">로그인</a>
          <a href="/signup">회원가입</a>
        </template>
      </nav>
      <span v-if="error" role="alert">{{ error }}</span>
    </div>
  </header>
</template>

<style scoped>
.site-header {
  position: sticky;
  top: 0;
  z-index: 10;
  background: var(--header-navy);
  color: #fff;
}

.light-header {
  background: #fff;
  color: #142846;
}

.header-inner {
  box-sizing: border-box;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: var(--header-height);
  padding-inline: clamp(12px, 4vw, 72px);
}

.brand {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 0 1 212px;
  min-width: 0;
  height: 42px;
  overflow: hidden;
}

.brand img {
  display: block;
  flex: none;
  width: 116%;
  height: auto;
}

.site-header:not(.light-header) .brand img {
  filter: grayscale(1) invert(1) contrast(2) brightness(1.6);
  mix-blend-mode: screen;
}

.account-links {
  display: flex;
  flex: none;
  align-items: center;
  gap: clamp(8px, 2.9vw, 42px);
}

.account-links :is(a, button) {
  display: inline-grid;
  place-items: center;
  box-sizing: border-box;
  min-height: 64px;
  padding-inline: 8px;
  border-bottom: 2px solid transparent;
  color: inherit;
  font-size: 15px;
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}

.account-links button {
  padding-block: 0;
  border: 0;
  border-bottom: 2px solid transparent;
  background: transparent;
  font-family: inherit;
  cursor: pointer;
}

.account-links button:disabled {
  opacity: 0.65;
  cursor: default;
}

.account-links :is(a, button:enabled):hover {
  color: #38bdf8;
}

.account-links a[aria-current] {
  border-bottom-color: #38bdf8;
}

.light-header .account-links :is(a, button:enabled):hover,
.light-header .account-links a[aria-current] {
  color: #2563d9;
}

.search-header .header-inner {
  width: min(1280px, calc(100% - 2 * clamp(16px, 5.55vw, 80px)));
  margin-inline: auto;
  padding-inline: 0;
}

@media (max-width: 560px) {
  .header-inner {
    display: grid;
    grid-template-rows: 44px 44px;
    gap: 0;
  }

  .brand {
    width: min(175px, 100%);
  }

  .account-links {
    justify-content: space-between;
    gap: 2px;
  }

  .account-links :is(a, button) {
    min-height: 44px;
    padding-inline: 4px;
    font-size: clamp(11px, 2.9vw, 14px);
  }
}

a:focus-visible,
.account-links button:focus-visible {
  outline: 2px solid #38bdf8;
  outline-offset: -3px;
}
</style>
