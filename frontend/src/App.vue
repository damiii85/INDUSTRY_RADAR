<script setup>
import AppHeader from './components/AppHeader.vue'
import AuthPage from './views/AuthPage.vue'

const path = window.location.pathname.replace(/\/$/, '')
const authPage = path === '/login' || path === '/signup'
</script>

<template>
  <AppHeader />
  <main id="main-content">
    <AuthPage v-if="authPage" :signup="path === '/signup'" />
  </main>
</template>

<style>
:root {
  font-family: Inter, 'Noto Sans KR', 'Malgun Gothic', sans-serif;
  color: #142846;
  background: #f4f7fb;
}

body {
  margin: 0;
}
</style>
