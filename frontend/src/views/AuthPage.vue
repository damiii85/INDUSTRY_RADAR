<script setup>
import { ref } from 'vue'

const props = defineProps({
  signup: Boolean,
})
const title = props.signup ? '회원가입' : '로그인'
const message = ref('')
const mismatch = ref(false)

document.title = `${title} | Industry Radar`

function submit(event) {
  const form = new FormData(event.currentTarget)
  mismatch.value = props.signup && form.get('password') !== form.get('password_confirm')
  if (mismatch.value) {
    message.value = '비밀번호와 비밀번호 확인이 일치하지 않습니다.'
    event.currentTarget.elements.namedItem('password_confirm').focus()
    return
  }
  message.value = '계정 서비스 연결을 준비 중입니다.'
}
</script>

<template>
  <div class="auth-page">
    <section class="brand-panel" aria-label="서비스 소개">
      <p class="brand-name">INDUSTRY RADAR</p>
      <p class="brand-heading">데이터를 근거로<br />새로운 사업 기회를 탐색합니다.</p>
      <p class="brand-description">OpenDART 공시 기반 기업 전략 분석</p>
    </section>

    <section class="form-panel" aria-labelledby="auth-title">
      <div class="auth-card">
        <h1 id="auth-title">{{ title }}</h1>
        <form @submit.prevent="submit" @input="message = ''; mismatch = false">
          <label>
            아이디
            <input name="username" autocomplete="username" maxlength="150" required />
          </label>
          <label v-if="signup">
            이메일 <span class="optional">(선택)</span>
            <input name="email" type="email" autocomplete="email" />
          </label>
          <label>
            비밀번호
            <input
              name="password"
              type="password"
              :autocomplete="signup ? 'new-password' : 'current-password'"
              required
            />
          </label>
          <label v-if="signup">
            비밀번호 확인
            <input
              name="password_confirm"
              type="password"
              autocomplete="new-password"
              :aria-invalid="mismatch || undefined"
              :aria-describedby="mismatch ? 'auth-feedback' : undefined"
              required
            />
          </label>
          <button type="submit">{{ title }}</button>
          <p v-if="message" id="auth-feedback" class="feedback" role="alert">{{ message }}</p>
        </form>

        <p v-if="signup" class="switch-page">이미 계정이 있으신가요? <a href="/login">로그인</a></p>
        <p v-else class="switch-page">계정이 없으신가요? <a href="/signup">회원가입</a></p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.auth-page {
  display: grid;
  grid-template-columns: minmax(0, 23fr) minmax(0, 25fr);
  min-height: calc(100vh - 52px);
  background: #fff;
}

.brand-panel {
  padding: clamp(32px, 5vw, 72px) clamp(32px, 6vw, 85px);
  background: linear-gradient(#142846db, #142846e8), #142846 url('../assets/login_background.png') center / cover;
  color: #fff;
}

.brand-name {
  margin: 0;
  font-size: clamp(20px, 2vw, 29px);
  font-weight: 700;
}

.brand-heading {
  margin: clamp(48px, 13vw, 190px) 0 0;
  font-size: clamp(25px, 2.8vw, 38px);
  font-weight: 700;
  line-height: 1.4;
  word-break: keep-all;
}

.brand-description {
  margin: 24px 0 0;
  color: #ceddf2;
}

.form-panel {
  display: grid;
  align-items: center;
  justify-items: center;
  padding: clamp(24px, 5vw, 64px);
}

.auth-card {
  box-sizing: border-box;
  width: min(100%, 580px);
  padding: clamp(22px, 3.5vw, 50px);
  border: 1px solid #dde5f0;
  border-radius: 9px;
}

h1 {
  margin: 0 0 32px;
  font-size: 24px;
}

form {
  display: grid;
  gap: 18px;
}

label {
  font-size: 14px;
  font-weight: 700;
}

.optional,
.switch-page {
  color: #52647b;
  font-weight: 400;
}

input,
button {
  box-sizing: border-box;
  width: 100%;
  min-height: 47px;
  border-radius: 6px;
  font: inherit;
}

input {
  display: block;
  margin-top: 8px;
  padding-inline: 13px;
  border: 1px solid #b8c5d8;
  color: #15243a;
  font-size: 16px;
  font-weight: 400;
}

input[aria-invalid='true'] {
  border-color: #b23825;
}

button {
  margin-top: 10px;
  min-height: 52px;
  border: 0;
  background: #2563d9;
  color: #fff;
  font-weight: 700;
  cursor: pointer;
}

button:hover {
  background: #1c50b5;
}

.switch-page {
  margin: 24px 0 0;
  text-align: center;
  font-size: 14px;
  line-height: 1.6;
}

.switch-page a {
  margin-inline-start: 4px;
  color: #2563d9;
  font-weight: 700;
}

.feedback {
  margin: 0;
  padding: 10px 12px;
  border-radius: 5px;
  background: #f4f7fb;
  font-size: 14px;
}

:focus-visible {
  outline: 2px solid #2563d9;
  outline-offset: 2px;
}

@media (max-width: 760px) {
  .auth-page {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto 1fr;
  }

  .brand-panel {
    padding: 28px 22px;
  }

  .brand-heading {
    margin-top: 20px;
  }

  .brand-description {
    margin-top: 12px;
  }
}
</style>
