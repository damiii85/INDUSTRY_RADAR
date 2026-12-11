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
        <a class="login-link" href="/login">로그인</a>
        <a class="signup-link" href="/signup">회원가입</a>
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
  min-height: 73px;
  max-width: 1440px;
  margin-inline: auto;
  padding-inline: clamp(12px, 4.86vw, 70px) clamp(12px, 3.47vw, 50px);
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
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}

.login-link {
  min-height: 44px;
  padding-inline: 8px;
  color: inherit;
  font-size: 15px;
}

.login-link:hover {
  color: #2563d9;
}

.signup-link {
  min-height: 38px;
  min-width: clamp(68px, 8vw, 115px);
  border-radius: 7px;
  background: #2563d9;
  color: #fff;
  font-size: 14px;
}

.signup-link:hover {
  background: #1c50b5;
}

a:focus-visible {
  outline: 2px solid #2563d9;
  outline-offset: 3px;
}
</style>
