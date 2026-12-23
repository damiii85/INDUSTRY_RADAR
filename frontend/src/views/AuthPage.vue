<script setup>
import { computed, onMounted, ref } from 'vue'
import officeImage from '../assets/auth-deep-blue.png'
import googleMark from '../assets/social/google-signin.png'
import kakaoMark from '../assets/social/kakao-symbol.svg'
import { login, signup as register, startSocialLogin } from '../auth'
import { apiRequest } from '../api'
import ConsentFields from '../components/ConsentFields.vue'

const props = defineProps({
  signup: Boolean,
})
const title = props.signup ? '회원가입' : '로그인'
const message = ref('')
const mismatch = ref(false)
const pending = ref(false)
const fields = ref({})
const consent = ref({})
const consentComplete = computed(() => consent.value.terms_accepted && consent.value.privacy_accepted && consent.value.cookies_accepted && consent.value.document_hash)
const socialDialog = ref(null)
const socialProvider = ref('')
const socialConsent = ref({})
const socialConsentComplete = computed(() => socialConsent.value.terms_accepted && socialConsent.value.privacy_accepted && socialConsent.value.cookies_accepted && socialConsent.value.document_hash)
const socialProviders = ref({ google: false, kakao: false })
const socialLoading = ref(true)
const socialLoadError = ref(false)

async function loadSocialProviders() {
  socialLoading.value = true
  socialLoadError.value = false
  try {
    socialProviders.value = (await apiRequest('/api/accounts/social/providers/')).providers
  } catch {
    socialLoadError.value = true
  } finally {
    socialLoading.value = false
  }
}
onMounted(loadSocialProviders)

async function socialLogin(provider, acceptance = null) {
  if (pending.value) return
  if (props.signup && !acceptance) {
    socialConsent.value = {}
    socialProvider.value = provider
    socialDialog.value.showModal()
    return
  }
  pending.value = true
  message.value = ''
  try {
    const requested = new URLSearchParams(window.location.search).get('next') || '/companies'
    const next = /^\/(?:companies(?:\/compare|\/\d+)?|mypage(?:\/company|\/reports\/\d+)?|insights(?:\/new|\/\d+(?:\/edit)?)?)$/.test(requested) ? requested : '/companies'
    const result = await startSocialLogin(provider, next, props.signup ? acceptance : { login_only: true })
    window.location.assign(result.authorization_url)
  } catch (error) {
    message.value = error.message || '간편 로그인을 시작하지 못했습니다. 다시 시도해 주세요.'
    pending.value = false
  }
}

function confirmSocialSignup() {
  if (!socialConsentComplete.value || pending.value) return
  const provider = socialProvider.value
  const acceptance = { ...socialConsent.value }
  socialDialog.value.close()
  socialLogin(provider, acceptance)
}

document.title = `${title} | Industry Radar`

function clearFeedback(event) {
  delete fields.value[event.target.name]
  message.value = ''
  mismatch.value = false
}

async function submit(event) {
  if (pending.value) return
  const element = event.currentTarget
  const form = new FormData(event.currentTarget)
  fields.value = {}
  mismatch.value = props.signup && form.get('password') !== form.get('password_confirm')
  if (mismatch.value) {
    message.value = '비밀번호와 비밀번호 확인이 일치하지 않습니다.'
    event.currentTarget.elements.namedItem('password_confirm').focus()
    return
  }
  pending.value = true
  message.value = ''
  try {
    const payload = { login_id: form.get('login_id'), password: form.get('password') }
    if (props.signup) {
      if (!consentComplete.value) throw new Error('약관·개인정보·필수 쿠키 내용을 확인하고 동의해 주세요.')
      await register({ ...payload, email: form.get('email'), password_confirm: form.get('password_confirm'), ...consent.value })
      window.location.assign('/login?registered=1')
    } else {
      await login(payload)
      const next = new URLSearchParams(window.location.search).get('next') || ''
      const destination = /^\/(?:insights(?:\/(?:new|\d+(?:\/edit)?))?|mypage\/reports\/\d+)$/.test(next) ? next : '/companies'
      window.location.assign(destination)
    }
  } catch (error) {
    fields.value = error.fields || {}
    message.value = error.status === 429 ? '요청이 많습니다. 잠시 후 다시 시도해 주세요.'
      : error.status === 403 ? '보안 토큰을 갱신하려면 다시 제출해 주세요.'
      : Object.keys(fields.value).length ? ''
      : error.status ? error.message : '서버에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.'
    const first = Object.keys(fields.value)[0]
    if (first) element.elements.namedItem(first)?.focus()
  } finally {
    pending.value = false
  }
}

if (!props.signup && new URLSearchParams(window.location.search).get('registered') === '1') {
  message.value = '회원가입이 완료되었습니다. 로그인해 주세요.'
}
const socialError = new URLSearchParams(window.location.search).get('social_error')
if (socialError) {
  message.value = socialError === 'cancelled' ? '간편 로그인을 취소했습니다. 다시 시작할 수 있습니다.'
    : '간편 로그인을 완료하지 못했습니다. 로그인 버튼을 눌러 다시 시작해 주세요.'
  const clean = new URL(window.location.href)
  clean.searchParams.delete('social_error')
  window.history.replaceState(null, '', clean.pathname + clean.search)
}
if (new URLSearchParams(window.location.search).get('consent_withdrawn') === '1') {
  message.value = '개인정보 동의를 철회하고 로그아웃했습니다. 기존 데이터는 자동 삭제되지 않으며 삭제 요청 방법은 개인정보 안내에서 확인할 수 있습니다.'
}
if (props.signup && new URLSearchParams(window.location.search).get('social_signup') === '1') {
  message.value = '아직 가입되지 않은 소셜 계정입니다. 아래 간편 로그인 버튼을 눌러 가입해 주세요. 아이디·비밀번호 입력은 필요 없습니다.'
}
</script>

<template>
  <div class="auth-page">
    <div class="brand-panel">
      <img :src="officeImage" alt="" width="1172" height="1342" />
      <div class="brand-copy">
        <p class="brand-name">INDUSTRY RADAR</p>
        <p class="brand-heading">데이터를 근거로<br />새로운 사업 기회를 탐색합니다.</p>
        <p class="brand-description">OpenDART 공시 기반 기업 전략 분석</p>
      </div>
    </div>

    <section class="form-panel" aria-labelledby="auth-title">
      <div class="auth-card">
        <h1 id="auth-title">{{ title }}</h1>
        <form @submit.prevent="submit" @input="clearFeedback">
          <label>
            아이디
            <input
              name="login_id"
              autocomplete="username"
              :autocapitalize="signup ? 'none' : undefined"
              maxlength="150"
              :aria-invalid="!!fields.login_id"
              :aria-describedby="fields.login_id || signup ? 'login-id-feedback' : undefined"
              required
            />
            <small v-if="fields.login_id" id="login-id-feedback" class="feedback" role="alert">{{ fields.login_id.join(' ') }}</small>
            <small v-else-if="signup" id="login-id-feedback" class="field-hint">영문 소문자와 숫자만 사용해 주세요.</small>
          </label>
          <label v-if="signup">
            이메일
            <input name="email" type="email" autocomplete="email" maxlength="254" required />
            <small v-if="fields.email" class="feedback">{{ fields.email.join(' ') }}</small>
          </label>
          <label>
            비밀번호
            <input
              name="password"
              maxlength="128"
              type="password"
              :autocomplete="signup ? 'new-password' : 'current-password'"
              :aria-invalid="!!fields.password"
              :aria-describedby="fields.password ? 'password-feedback' : undefined"
              required
            />
            <small v-if="fields.password" id="password-feedback" class="feedback" role="alert">
              <span v-for="(issue, index) in fields.password" :key="index">{{ issue }}</span>
            </small>
          </label>
          <label v-if="signup">
            비밀번호 확인
            <input
              name="password_confirm"
              maxlength="128"
              type="password"
              autocomplete="new-password"
              :aria-invalid="mismatch || undefined"
              :aria-describedby="mismatch ? 'auth-feedback' : undefined"
              required
            />
            <small v-if="fields.password_confirm" class="feedback">{{ fields.password_confirm.join(' ') }}</small>
          </label>
          <ConsentFields v-if="signup" v-model="consent" />
          <button type="submit" :disabled="pending || (signup && !consentComplete)" :aria-busy="pending">{{ pending ? '처리 중…' : title }}</button>
          <p v-if="message" id="auth-feedback" class="feedback" role="alert">{{ message }}</p>
        </form>

        <section class="social-login" aria-label="간편 로그인">
          <div class="social-divider"><span>또는 간편 로그인</span></div>
          <button class="social-button google" type="button" :disabled="pending || socialLoading || !socialProviders.google" @click="socialLogin('google')">
            <span class="social-mark google-mark" aria-hidden="true"><img :src="googleMark" alt="" width="40" height="40" /></span>
            <span>Google로 계속하기</span>
          </button>
          <button class="social-button kakao" type="button" :disabled="pending || socialLoading || !socialProviders.kakao" @click="socialLogin('kakao')">
            <img class="social-mark" :src="kakaoMark" alt="" aria-hidden="true" width="20" height="20" />
            <span>카카오로 계속하기</span>
          </button>
          <p v-if="socialLoading" class="field-hint" role="status">간편 로그인을 확인하고 있습니다.</p>
          <p v-else-if="socialLoadError" class="field-hint" role="alert">간편 로그인을 확인하지 못했습니다. <button class="social-retry" type="button" @click="loadSocialProviders">다시 확인</button></p>
          <p v-else-if="!socialProviders.google && !socialProviders.kakao" class="field-hint">간편 로그인은 준비 중입니다. 아이디로 로그인할 수 있습니다.</p>
          <p v-else class="field-hint">{{ signup ? '버튼을 누른 뒤 필수 동의를 확인하면 가입을 진행해요. 아이디·비밀번호 입력은 필요 없어요.' : '가입한 소셜 계정으로 로그인해 주세요. 처음 이용한다면 회원가입으로 안내해 드려요.' }}</p>
        </section>
        <p v-if="signup" class="switch-page">이미 계정이 있으신가요? <a href="/login">로그인</a></p>
        <p v-else class="switch-page">계정이 없으신가요? <a href="/signup">회원가입</a></p>
      </div>
    </section>
    <dialog ref="socialDialog" class="social-consent-dialog" aria-labelledby="social-consent-title"
      @close="socialProvider = ''; socialConsent = {}">
      <h2 id="social-consent-title">{{ socialProvider === 'kakao' ? '카카오' : 'Google' }}로 가입하기</h2>
      <p>처음 가입할 때 필요한 서비스 동의예요. 자세한 내용은 펼쳐서 확인할 수 있어요.</p>
      <ConsentFields v-if="socialProvider" :key="socialProvider" v-model="socialConsent" />
      <div class="social-consent-actions">
        <button type="button" class="cancel-social" @click="socialDialog.close()">취소</button>
        <button type="button" :disabled="!socialConsentComplete || pending" @click="confirmSocialSignup">동의하고 계속하기</button>
      </div>
    </dialog>
  </div>
</template>

<style scoped>
.social-consent-dialog { box-sizing: border-box; width: min(520px, calc(100vw - 32px)); max-height: calc(100dvh - 40px); padding: 24px; border: 1px solid #d5e0ed; border-radius: 14px; color: #243e5f; text-align: left; }
.social-consent-dialog::backdrop { background: #071a3866; }
.social-consent-dialog h2 { margin: 0 0 12px; font-size: 21px; }
.social-consent-dialog > p { font-size: 14px; line-height: 1.7; }
.social-consent-actions { display: flex; gap: 12px; margin-top: 16px; }
.social-consent-actions .cancel-social { background: #eef3fa; color: #31577e; }
.social-consent-actions button:disabled { opacity: .5; cursor: not-allowed; }
.social-login { margin-top: 24px; }
.social-divider { display: flex; align-items: center; gap: 12px; margin-bottom: 16px; color: #6c7b8e; font-size: 12px; }
.social-divider::before, .social-divider::after { content: ''; height: 1px; background: #dfe5ed; flex: 1; }
.social-login .social-button { display: flex; align-items: center; justify-content: center; gap: 10px; width: 100%; min-height: 46px; margin-top: 10px; border: 1px solid #cdd4dc; border-radius: 6px; background: white; color: #1f2937; font: inherit; font-weight: 600; cursor: pointer; }
.social-mark { display: block; flex: 0 0 20px; width: 20px; height: 20px; object-fit: contain; }
.google-mark { position: relative; overflow: hidden; }
.google-mark img { position: absolute; width: 40px; height: 40px; max-width: none; left: -10px; top: -10px; }
.social-login .kakao { background: #fee500; border-color: #fee500; color: #191919; }
.social-login .social-button:disabled { opacity: .5; cursor: not-allowed; }
.social-login .social-retry { display: inline; width: auto; min-height: 0; padding: 2px 6px; background: transparent; color: #315c8b; font: inherit; text-decoration: underline; }
.social-login .field-hint { line-height: 1.7; font-size: 12px; }
.auth-page {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
  min-height: calc(100vh - var(--header-height));
  background: #fff;
}

.brand-panel {
  position: relative;
  background: #061c45;
}

.brand-panel img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: left bottom;
}

.brand-copy {
  position: relative;
  padding: clamp(36px, 6vw, 96px) clamp(22px, 4.2vw, 80px);
  color: #fff;
}

.brand-name {
  margin: 0;
  color: #b7d7ff;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.14em;
}

.brand-heading {
  margin: 16px 0 0;
  font-size: clamp(24px, 2.45vw, 38px);
  font-weight: 700;
  line-height: 1.35;
  word-break: keep-all;
}

.brand-description {
  margin: 14px 0 0;
  color: #d5e2f8;
  line-height: 1.5;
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

small.feedback {
  display: block;
  margin-top: 8px;
  background: #fff1ef;
  color: #8b2c22;
  font-size: 13px;
  font-weight: 500;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

small.feedback span {
  display: block;
}

.field-hint {
  display: block;
  margin-top: 6px;
  color: #52647b;
  font-size: 13px;
  font-weight: 400;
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
    min-height: clamp(200px, 44vw, 280px);
  }

  .brand-panel img {
    object-position: center 48%;
  }

  .brand-copy {
    padding: 26px 22px 44px;
    text-shadow: 0 1px 4px #071a38;
  }

  .brand-heading {
    font-size: clamp(22px, 4.4vw, 28px);
  }
}
</style>
