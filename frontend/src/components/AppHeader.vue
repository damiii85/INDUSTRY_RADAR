<script setup>
import logo from '../assets/industry-radar-logo.png'

defineProps({
  light: Boolean,
})

const companySearch = /^\/companies\/?$/.test(window.location.pathname)
const companySection = /^\/companies(?:\/|$)/.test(window.location.pathname)
</script>

<template>
  <header class="site-header" :class="{ 'light-header': light, 'search-header': companySection }">
    <div class="header-inner">
      <a class="brand" href="/">
        <img :src="logo" alt="INDUSTRY RADAR 홈" width="2172" height="724" />
      </a>

      <nav class="account-links" aria-label="주 메뉴">
        <a href="/companies" :aria-current="companySearch ? 'page' : companySection ? 'location' : undefined">기업 검색</a>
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
  min-height: 64px;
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
  width: 118%;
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

.account-links a {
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

.account-links a:hover {
  color: #38bdf8;
}

.account-links a[aria-current] {
  border-bottom-color: #38bdf8;
}

.light-header .account-links a:hover,
.light-header .account-links a[aria-current] {
  color: #2563d9;
}

.search-header .header-inner {
  width: min(1280px, calc(100% - 2 * clamp(16px, 5.55vw, 80px)));
  margin-inline: auto;
  padding-inline: 0;
}

@media (max-width: 420px) {
  .account-links {
    gap: 4px;
  }

  .account-links a {
    padding-inline: 4px;
    font-size: 13px;
  }
}

a:focus-visible {
  outline: 2px solid #38bdf8;
  outline-offset: -3px;
}
</style>
