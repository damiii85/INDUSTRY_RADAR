<script setup>
import { computed, onMounted, ref, useId, watch } from 'vue'
import { apiRequest } from '../api'

defineProps({ modelValue: Object })
const emit = defineEmits(['update:modelValue'])
const document = ref(null)
const error = ref('')
const loading = ref(false)
const terms = ref(false)
const privacy = ref(false)
const cookies = ref(false)
const notice = computed(() => document.value?.privacy || [])
const expanded = ref(false)
const detailsId = useId()
const allAccepted = computed({
  get: () => terms.value && privacy.value && cookies.value,
  set: (value) => { terms.value = privacy.value = cookies.value = value },
})
const partiallyAccepted = computed(() => !allAccepted.value && (terms.value || privacy.value || cookies.value))

async function load() {
  loading.value = true
  error.value = ''
  terms.value = privacy.value = cookies.value = false
  document.value = null
  try { document.value = await apiRequest('/api/accounts/policies/') }
  catch { error.value = '동의 안내를 불러오지 못했습니다. 다시 확인해 주세요.' }
  finally { loading.value = false }
}
watch([document, terms, privacy, cookies], () => emit('update:modelValue', {
  terms_accepted: terms.value, privacy_accepted: privacy.value, cookies_accepted: cookies.value,
  policy_version: document.value?.version, document_hash: document.value?.document_hash,
}))
onMounted(load)
</script>

<template>
  <fieldset class="consent-fields" :disabled="loading || !document">
    <legend class="visually-hidden">회원 이용 전 필수 동의</legend>
    <p v-if="loading" role="status">개인정보·쿠키 안내를 불러오고 있습니다.</p>
    <div class="consent-summary">
      <label><input v-model="allAccepted" :indeterminate="partiallyAccepted" type="checkbox" /><span>[필수] 약관·개인정보·필수 쿠키 안내 전체 동의</span></label>
      <button type="button" :aria-expanded="expanded" :aria-controls="detailsId" @click="expanded = !expanded">{{ expanded ? '접기' : '상세 보기' }}</button>
    </div>
    <div v-if="document" v-show="expanded" :id="detailsId" class="consent-details">
    <div class="collection-summary">
      <p><strong>이용 목적</strong> · {{ notice[0]?.text }}</p>
      <details><summary>수집 항목 확인</summary><p>{{ notice[1]?.text }}</p><p>{{ notice[2]?.text }}</p><p>{{ notice[3]?.text }}</p></details>
      <p><strong>보유·이용 기간</strong> · {{ notice[4]?.text }}</p>
      <p><strong>동의 거부</strong> · {{ notice[5]?.text }}</p>
      <p>{{ document.cookie_notice }}</p>
      <p v-if="!document.contact_ready" class="contact-pending">프로젝트 시연 단계로 개인정보 문의 연락처는 준비 중입니다.</p>
    </div>
    <label><input v-model="terms" type="checkbox" /><span>[필수] 이용약관에 동의합니다. <a href="/policies/terms" target="_blank" rel="noopener">내용 보기 ↗</a></span></label>
    <label><input v-model="privacy" type="checkbox" /><span>[필수] 개인정보 수집·이용에 동의합니다. <a href="/policies/privacy" target="_blank" rel="noopener">내용 보기 ↗</a></span></label>
    <label><input v-model="cookies" type="checkbox" /><span>[필수] 로그인·보안 쿠키 사용 안내를 확인하고 동의합니다. <a href="/policies/cookies" target="_blank" rel="noopener">쿠키 종류·기간 ↗</a></span></label>
    </div>
  </fieldset>
  <p v-if="error" class="consent-error" role="alert">{{ error }} <button type="button" @click="load">다시 불러오기</button></p>
</template>

<style scoped>
.consent-fields { min-width: 0; margin: 6px 0; padding: 12px; border: 1px solid #d5e0ed; border-radius: 9px; background: #f8fafd; }
.consent-summary { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.consent-summary label { flex: 1 1 210px; margin: 0 !important; font-weight: 500; }
.consent-summary button { width: auto; min-height: 32px; margin: 0; padding: 4px 6px; border: 0; background: transparent; color: #285b91; font: inherit; font-size: 12px; text-decoration: underline; cursor: pointer; }
.consent-details { margin-top: 14px; padding-top: 12px; border-top: 1px solid #d5e0ed; }
.visually-hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
legend { font-size: 14px; font-weight: 700; color: #274c77; padding-inline: 6px; }
.collection-summary { font-size: 12px; color: #52647b; line-height: 1.8; }
.collection-summary p { margin: 0 0 10px; }
summary { cursor: pointer; font-weight: 600; margin-bottom: 10px; }
.consent-fields label { display: flex; align-items: flex-start; gap: 9px; margin: 13px 0 0; font-size: 13px; line-height: 1.7; color: #243e5f; }
.consent-fields input { flex: 0 0 17px; width: 17px; height: 17px; min-height: 17px; margin: 3px 0 0; accent-color: #285b91; }
a { color: #285b91; white-space: nowrap; }.contact-pending { color: #81652e; }
.consent-error { color: #9b3f35; font-size: 13px; }button { padding: 6px 10px; cursor: pointer; }
</style>
