<script setup>
import { computed, onMounted, ref } from 'vue'
import { apiRequest } from '../api'
const props = defineProps({ kind: String })
const document = ref(null)
const error = ref('')
const titles = { privacy: '개인정보 처리방침 및 수집·이용 안내', terms: '서비스 이용약관', cookies: '쿠키 사용 안내' }
const title = computed(() => titles[props.kind] || titles.privacy)
async function load() {
  error.value = ''
  try { document.value = await apiRequest('/api/accounts/policies/') }
  catch { error.value = '안내를 불러오지 못했습니다.' }
}
onMounted(load)
</script>
<template>
  <article class="policy-page">
    <h1>{{ title }}</h1>
    <nav aria-label="서비스 정책"><a href="/policies/privacy">개인정보</a><a href="/policies/terms">이용약관</a><a href="/policies/cookies">쿠키 안내</a></nav>
    <p v-if="error" role="alert">{{ error }} <button @click="load">다시 확인</button></p>
    <template v-else-if="document">
      <p>시행 버전 {{ document.version }} · 운영자 {{ document.operator }}</p>
      <p v-if="document.contact_email">개인정보 문의: <a :href="`mailto:${document.contact_email}`">{{ document.contact_email }}</a></p>
      <p v-else class="notice">프로젝트 시연 단계입니다. 개인정보 문의 연락처는 준비 중이며 공개 운영 준비가 완료되지 않았습니다.</p>
      <template v-if="kind === 'cookies'">
        <p>{{ document.cookie_notice }}</p>
        <section v-for="cookie in document.cookies" :key="cookie.name"><h2>{{ cookie.name }} · 필수</h2><p>사용 목적: {{ cookie.purpose }}</p><p>보관 기간: {{ cookie.duration }}</p></section>
      </template>
      <section v-for="item in kind === 'cookies' ? [] : document[kind] || document.privacy" :key="item.title"><h2>{{ item.title }}</h2><p>{{ item.text }}</p></section>
      <p><a href="/privacy-settings">내 개인정보 동의 내역·철회</a></p>
    </template>
    <p v-else role="status">안내를 불러오고 있습니다.</p>
  </article>
</template>
<style scoped>
.policy-page { max-width: 850px; margin: auto; padding: 36px 22px 70px; line-height: 1.9; overflow-wrap: anywhere; }h1 { font-size: 26px; }h2 { font-size: 18px; margin-top: 28px; }nav { display: flex; gap: 18px; flex-wrap: wrap; }a { color: #285b91; }.notice { padding: 14px; background: #fff6e4; border: 1px solid #e8d6b6; border-radius: 8px; }
</style>
