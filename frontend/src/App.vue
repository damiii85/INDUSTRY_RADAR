<script setup>
import AppHeader from './components/AppHeader.vue'
import AuthPage from './views/AuthPage.vue'
import CompanyDetailPage from './views/CompanyDetailPage.vue'
import CompanySearchPage from './views/CompanySearchPage.vue'
import HomePage from './views/HomePage.vue'

const path = window.location.pathname.replace(/\/$/, '')
const authPage = path === '/login' || path === '/signup'
const companyId = path.match(/^\/companies\/(\d+)$/)?.[1]
</script>

<template>
  <AppHeader />
  <main id="main-content">
    <AuthPage v-if="authPage" :signup="path === '/signup'" />
    <HomePage v-else-if="path === ''" />
    <CompanySearchPage v-else-if="path === '/companies'" />
    <CompanyDetailPage v-else-if="companyId" :company-id="Number(companyId)" />
  </main>
</template>

<style>
:root {
  --header-navy: #0b1f46;
  font-family: Inter, 'Noto Sans KR', 'Malgun Gothic', sans-serif;
  color: #142846;
  background: #f4f7fb;
}

body {
  margin: 0;
}
</style>
