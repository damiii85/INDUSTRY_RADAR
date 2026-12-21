<script setup>
import { computed, ref } from 'vue'
import ConsentFields from '../components/ConsentFields.vue'
import { acceptMemberConsent, logout } from '../auth'
const consent = ref({})
const busy = ref(false)
const error = ref('')
const complete = computed(() => consent.value.terms_accepted && consent.value.privacy_accepted && consent.value.cookies_accepted && consent.value.document_hash)
async function accept() {
  if (!complete.value || busy.value) return
  busy.value = true
  error.value = ''
  try { await acceptMemberConsent(consent.value) }
  catch (failure) { error.value = failure.message || '동의 내용을 저장하지 못했습니다.' }
  finally { busy.value = false }
}
async function decline() {
  busy.value = true
  error.value = ''
  try { await logout(); window.location.assign('/companies') }
  catch { error.value = '로그아웃하지 못했습니다. 다시 시도해 주세요.'; busy.value = false }
}
</script>
<template>
  <section class="consent-page">
    <h1>회원 이용을 위한 동의가 필요합니다</h1>
    <p>기존 동의 기록이 없거나 안내 내용이 변경되었습니다. 아래 내용을 확인해 주세요. 동의하지 않아도 공개 기업 검색은 이용할 수 있습니다.</p>
    <ConsentFields v-model="consent" />
    <p v-if="error" role="alert">{{ error }}</p>
    <div class="actions"><button type="button" :disabled="busy || !complete" @click="accept">{{ busy ? '처리 중…' : '동의하고 계속하기' }}</button><button type="button" :disabled="busy" @click="decline">동의하지 않고 공개 검색 이용</button></div>
  </section>
</template>
<style scoped>
.consent-page { max-width: 700px; margin: 36px auto; padding: 24px; background: white; border: 1px solid #d9e3ef; border-radius: 12px; line-height: 1.8; }h1 { font-size: 24px; }.actions { display: flex; gap: 10px; flex-wrap: wrap; }button { min-height: 44px; padding: 10px 16px; border: 1px solid #b9cce0; border-radius: 7px; color: #27496e; background: white; font: inherit; cursor: pointer; }button:first-child { background: #153c69; color: white; }button:disabled { opacity: .5; cursor: not-allowed; }
</style>
