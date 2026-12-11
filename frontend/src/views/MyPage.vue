<script setup>
import { auth } from '../auth'
document.title = '마이페이지 | Industry Radar'
</script>

<template>
  <div class="mypage">
    <header class="page-intro">
      <div class="content">
        <h1>마이페이지</h1>
        <p>계정 정보와 소속 기업 정보를 확인할 수 있어요.</p>
      </div>
    </header>

    <div class="content profile-content">
      <p v-if="!auth.ready" role="status">계정 정보를 확인하고 있습니다.</p>
      <div v-else-if="!auth.user" class="sign-in">
        <div>
          <h2>로그인이 필요해요</h2>
          <p>로그인하면 계정 정보를 확인할 수 있습니다.</p>
        </div>
        <a href="/login">로그인</a>
      </div>

      <div v-if="auth.user" class="profile-sections">
        <section aria-labelledby="account-title">
          <h2 id="account-title">계정 정보</h2>
          <dl>
            <div><dt>아이디</dt><dd>{{ auth.user.login_id }}</dd></div>
            <div><dt>닉네임</dt><dd>{{ auth.user.nickname || '미설정' }}</dd></div>
            <div><dt>이메일</dt><dd>{{ auth.user.email }}</dd></div>
          </dl>
        </section>
        <section aria-labelledby="company-profile-title">
          <h2 id="company-profile-title">소속 기업 정보</h2>
          <dl>
            <div><dt>기업명</dt><dd>—</dd></div>
            <div><dt>산업</dt><dd>—</dd></div>
            <div><dt>사업 소개</dt><dd>—</dd></div>
            <div><dt>관심 키워드</dt><dd>—</dd></div>
          </dl>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
.mypage {
  min-height: calc(100vh - var(--header-height));
  color: #101c35;
  background: #fff;
}

.content {
  width: min(1152px, calc(100% - 2 * clamp(16px, 5vw, 72px)));
  margin-inline: auto;
}

.page-intro {
  padding-block: clamp(36px, 5.5vw, 72px);
  background: var(--header-navy);
  color: #fff;
}

h1,
h2 {
  margin: 0;
}

h1 {
  font-size: clamp(28px, 4vw, 42px);
}

h2 {
  font-size: 20px;
}

.page-intro p {
  margin: 14px 0 0;
  color: #d5e2f8;
}

.profile-content {
  padding-block: 28px 64px;
}

.sign-in {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: clamp(18px, 3vw, 28px);
  border-radius: 8px;
  background: #f4f7fb;
}

.sign-in p {
  margin: 8px 0 0;
  color: #52647b;
  line-height: 1.5;
}

.sign-in a {
  display: inline-grid;
  place-items: center;
  min-height: 44px;
  padding-inline: 20px;
  border-radius: 7px;
  background: var(--header-navy);
  color: #fff;
  font-weight: 600;
  text-decoration: none;
}

.sign-in a:focus-visible {
  outline: 2px solid #2563eb;
  outline-offset: 3px;
}

.profile-sections {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: clamp(24px, 5vw, 64px);
  margin-top: 34px;
}

dl {
  margin: 15px 0 0;
  border-top: 1px solid #e2e8f0;
}

dl div {
  display: grid;
  grid-template-columns: minmax(100px, 1fr) 2fr;
  gap: 12px;
  padding-block: 15px;
  border-bottom: 1px solid #e2e8f0;
}

dd {
  margin: 0;
  color: #52647b;
}

@media (max-width: 680px) {
  .profile-sections {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
