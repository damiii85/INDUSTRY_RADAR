<script setup>
import { onMounted, ref } from 'vue'
import { accountRequest, auth, withdrawMemberConsent } from '../auth'
const records = ref([])
const error = ref('')
const confirming = ref(false)
const busy = ref(false)
async function load() {
  try { records.value = (await accountRequest('me/consents')).records }
  catch (failure) { error.value = failure.message }
}
async function withdraw() {
  if (busy.value) return
  busy.value = true
  try { await withdrawMemberConsent(); window.location.assign('/login?consent_withdrawn=1') }
  catch (failure) { error.value = failure.message; busy.value = false }
}
onMounted(() => { if (auth.user) load() })
</script>
<template>
  <section class="privacy-settings">
    <h1>개인정보 동의 관리</h1>
    <p><a href="/policies/privacy">개인정보 처리방침·문의 안내</a> · <a href="/policies/cookies">쿠키 사용 안내</a></p>
    <p v-if="!auth.user"><a href="/login">로그인</a> 후 본인의 동의 기록을 확인할 수 있습니다.</p>
    <template v-else>
      <p v-if="error" role="alert">{{ error }}</p>
      <ul><li v-for="(record, index) in records" :key="index">문서 {{ record.policy_version }} · 동의 {{ new Date(record.accepted_at).toLocaleString('ko-KR') }}<span v-if="record.withdrawn_at"> · 철회 {{ new Date(record.withdrawn_at).toLocaleString('ko-KR') }}</span></li></ul>
      <p v-if="!records.length">저장된 동의 기록이 없습니다. 과거 동의가 있었다고 소급 기록하지 않습니다.</p>
      <button v-if="!confirming" type="button" @click="confirming = true">개인정보 동의 철회</button>
      <div v-else class="withdraw-confirm">
        <p>철회하면 로그아웃되며 회원 기능 이용이 중단됩니다. <strong>기존 회원 정보·게시물·보고서가 즉시 삭제되지는 않습니다.</strong> 데이터 삭제 요청은 개인정보 안내의 문의 채널을 이용해 주세요.</p>
        <button type="button" :disabled="busy" @click="withdraw">{{ busy ? '철회 중…' : '동의를 철회하고 로그아웃' }}</button>
        <button type="button" :disabled="busy" @click="confirming = false">취소</button>
      </div>
    </template>
  </section>
</template>
<style scoped>
.privacy-settings { max-width: 850px; margin: auto; padding: 36px 22px 70px; line-height: 1.9; }a { color: #285b91; }li { margin-block: 10px; }.withdraw-confirm { padding: 16px; border: 1px solid #e3c6bd; background: #fff6f2; border-radius: 9px; }button { min-height: 42px; margin: 6px 8px 0 0; padding: 8px 14px; border: 1px solid #b5c7db; border-radius: 7px; background: white; color: #244970; font: inherit; cursor: pointer; }
</style>
