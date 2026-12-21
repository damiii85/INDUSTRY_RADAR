<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { accountRequest } from '../auth'
import DartCompanySearch from './DartCompanySearch.vue'

const target = ref(null)
const saving = ref(false)
const loadingTarget = ref(true)
const error = ref('')
const message = ref('')
const path = 'me/analysis-target'
const accountController = new AbortController()

onMounted(async () => {
  try {
    target.value = (await accountRequest(path, { signal: accountController.signal })).target
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = '내 기업 정보를 불러오지 못했어요.'
  } finally {
    loadingTarget.value = false
  }
})

onUnmounted(() => {
  accountController.abort()
})

async function setTarget(company = null) {
  if (saving.value || loadingTarget.value) return
  saving.value = true
  error.value = ''
  message.value = ''
  try {
    if (company) {
      const data = await accountRequest(path, {
        method: 'PUT', body: { company_id: company.id }, signal: accountController.signal,
      })
      target.value = data.target
      message.value = `${company.name}을 내 기업으로 등록했어요.`
    } else {
      await accountRequest(path, { method: 'DELETE', signal: accountController.signal })
      target.value = null
      message.value = '내 기업 등록을 해제했어요.'
    }
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = '내 기업 변경을 저장하지 못했어요.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="target-card" aria-labelledby="analysis-target-title">
    <h2 id="analysis-target-title">내 기업</h2>
    <p>DART에서 내 기업을 찾아 등록하세요. 기업 비교에서 기본으로 불러옵니다.</p>
    <p class="registration-note">등록은 소속 인증과 별개입니다.</p>
    <div v-if="target" class="selected-target">
      <div>
        <strong>{{ target.name }}</strong>
        <span>{{ target.stock_code || target.corp_code }}</span>
      </div>
      <a :href="`/companies/${target.id}`">사업 현황 보기</a>
      <a href="/companies/compare">다른 기업과 비교</a>
      <button type="button" class="secondary" :disabled="saving" @click="setTarget()">등록 해제</button>
    </div>
    <DartCompanySearch input-id="analysis-target-search" action-label="내 기업 등록"
      :selected-id="target?.id" :disabled="loadingTarget || saving" @select="setTarget" />
    <p v-if="message" role="status">{{ message }}</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
  </section>
</template>

<style scoped>
.target-card { background: white; border: 1px solid #dbe4ef; border-radius: 14px; padding: 22px; }
h2 { margin: 0; font-size: 1.25rem; }
p, small, .selected-target span { color: #475569; }
.selected-target { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.selected-target { margin-bottom: 18px; background: #f1f5f9; padding: 12px; border-radius: 8px; }
.selected-target div { flex: 1 1 170px; display: grid; gap: 3px; }
button { min-height: 44px; padding: 8px 14px; border: 0; border-radius: 6px; background: #0b1f46; color: white; font: inherit; cursor: pointer; }
button:disabled { opacity: 0.55; cursor: default; }
.secondary { background: white; color: #0b1f46; border: 1px solid #c3d1e3; }
.error { color: #991b1b; }
.registration-note { font-size: 0.8rem; }
</style>
