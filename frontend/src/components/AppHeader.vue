<script setup>
import logo from '../assets/logo.png'
</script>

<template>
  <header class="site-header">
    <div class="header-inner">
      <a class="brand" href="/">
        <img :src="logo" alt="INDUSTRY RADAR 홈" width="2172" height="724" />
      </a>

      <nav class="account-links" aria-label="계정">
        <a href="/login">로그인</a>
        <a href="/signup">회원가입</a>
      </nav>
    </div>
  </header>
</template>

<style scoped>
.site-header {
  position: sticky;
  top: 0;
  z-index: 10;
  background: #fff;
  border-bottom: 1px solid #dde5f0;
}

.header-inner {
  box-sizing: border-box;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 51px;
  padding-inline: clamp(12px, 4vw, 72px);
}

.brand {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 212px;
  min-width: 0;
  height: 42px;
  overflow: hidden;
}

.brand img {
  display: block;
  flex: none;
  width: 122%;
  height: auto;
}

.account-links {
  display: flex;
  flex: none;
  align-items: center;
  gap: clamp(8px, 2.9vw, 42px);
}

.account-links a {
  display: inline-grid;
  place-items: center;
  min-height: 44px;
  padding-inline: 8px;
  color: inherit;
  font-size: 15px;
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}

.account-links a:hover {
  color: #2563d9;
}

a:focus-visible {
  outline: 2px solid #2563d9;
  outline-offset: 3px;
}
</style>
