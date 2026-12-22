<script setup>
import { auth, restoreAuth } from './auth'
import AppHeader from './components/AppHeader.vue'
import AuthPage from './views/AuthPage.vue'
import CompanyComparePage from './views/CompanyComparePage.vue'
import CompanyDetailPage from './views/CompanyDetailPage.vue'
import CompanySearchPage from './views/CompanySearchPage.vue'
import CommunityPage from './views/CommunityPage.vue'
import HomePage from './views/HomePage.vue'
import MyPage from './views/MyPage.vue'
import PolicyPage from './views/PolicyPage.vue'
import ConsentPage from './views/ConsentPage.vue'
import PrivacySettingsPage from './views/PrivacySettingsPage.vue'

const path = window.location.pathname.replace(/\/$/, '')
const authPage = path === '/login' || path === '/signup'
const companyId = path.match(/^\/companies\/(\d+)$/)?.[1]
const postId = path.match(/^\/insights\/(\d+)(?:\/edit)?$/)?.[1]
const savedReportId = path.match(/^\/mypage\/reports\/(\d+)$/)?.[1]
const authReady = restoreAuth()
</script>

<template>
  <AppHeader :is-authenticated="!!auth.user" />
  <p v-if="auth.error" role="alert">{{ auth.error }} <button @click="restoreAuth">다시 확인</button></p>
  <main id="main-content">
    <PolicyPage v-if="/^\/policies\/(privacy|terms|cookies)$/.test(path)" :kind="path.split('/').pop()" />
    <p v-else-if="!auth.ready" role="status">로그인 상태를 확인하고 있습니다.</p>
    <PrivacySettingsPage v-else-if="path === '/privacy-settings'" />
    <ConsentPage v-else-if="auth.user?.requires_consent" />
    <AuthPage v-else-if="authPage" :signup="path === '/signup'" />
    <HomePage v-else-if="path === ''" />
    <CompanySearchPage v-else-if="path === '/companies'" />
    <CompanyComparePage v-else-if="path === '/companies/compare'" />
    <CompanyDetailPage v-else-if="companyId" :company-id="Number(companyId)" />
    <MyPage v-else-if="path === '/mypage' || path === '/mypage/company'" :editing-company="path.endsWith('/company')" />
    <CompanyComparePage v-else-if="savedReportId" :saved-report-id="Number(savedReportId)" />
    <CommunityPage v-else-if="path === '/insights' || path === '/insights/new' || postId"
      :post-id="postId ? Number(postId) : undefined"
      :writing="path === '/insights/new'"
      :editing="path.endsWith('/edit')"
      :auth-ready="authReady"
    />
  </main>
  <footer class="policy-footer"><a href="/policies/terms">이용약관</a><a href="/policies/privacy">개인정보 처리방침</a><a href="/policies/cookies">쿠키 안내</a><a v-if="auth.user" href="/privacy-settings">동의 관리</a></footer>
</template>

<style>
.policy-footer { display: flex; flex-wrap: wrap; justify-content: center; gap: 12px 22px; padding: 22px; border-top: 1px solid #dce4ef; font-size: 12px; }
.policy-footer a { color: #4a6380; }
:root {
  --header-navy: #0b1f46;
  --header-height: 64px;
  font-family: Inter, 'Noto Sans KR', 'Malgun Gothic', sans-serif;
  color: #142846;
  background: #f4f7fb;
}

body {
  margin: 0;
}

dialog {
  text-align: center;
  overflow-wrap: anywhere;
}

dialog .dialog-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 24px;
}

@media (max-width: 560px) {
  :root { --header-height: 88px; }
}
</style>
