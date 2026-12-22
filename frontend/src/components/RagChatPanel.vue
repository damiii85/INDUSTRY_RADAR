<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { auth, authenticatedRequest } from '../auth'
import EvidenceChat from './EvidenceChat.vue'

const props = defineProps({ companyId: Number, initialCaseId: Number })
const cases = ref([])
const company = ref(null)
const selectedId = ref(null)
const asOf = ref('')
const today = ref('')
const loading = ref(false)
const error = ref('')
const selected = computed(() => props.companyId ? (company.value?.years?.length ? company.value : null) : cases.value.find(item => item.case_id === selectedId.value))
let generation = 0

async function loadCases() {
  const owner = auth.user?.id
  const current = ++generation
  cases.value = []
  company.value = null
  selectedId.value = null
  error.value = ''
  if (!owner) { loading.value = false; return }
  loading.value = true
  try {
    const status = await authenticatedRequest(props.companyId ? `/api/radar/company-chat/?company_id=${props.companyId}` : '/api/radar/chat/')
    if (current !== generation || owner !== auth.user?.id) return
    cases.value = (status.cases || []).filter(item => !props.companyId || item.company_id === props.companyId)
    company.value = status.company || null
    today.value = status.today
    asOf.value = status.today
    selectedId.value = cases.value.find(item => item.case_id === props.initialCaseId)?.case_id
      ?? cases.value.find(item => item.company_id === props.companyId)?.case_id ?? null
  } catch (failure) {
    if (current === generation) error.value = failure.message || '검색 가능한 자료를 불러오지 못했습니다.'
  } finally { if (current === generation) loading.value = false }
}

watch(() => [auth.user?.id, props.companyId], loadCases, { immediate: true })
watch(() => props.initialCaseId, (id) => { if (cases.value.some(item => item.case_id === id)) selectedId.value = id })
onBeforeUnmount(() => { ++generation })
</script>

<template>
  <section id="rag-chat" class="rag-chat-panel" aria-labelledby="rag-title">
    <header class="rag-header"><div><span class="rag-eyebrow">공시 근거 AI 채팅</span><h2 id="rag-title">공시에서 궁금한 점을 검색해 보세요</h2>
      <p>선택 기업의 공시 본문과 검증된 재무 자료에서 답을 찾습니다. 사업 변화 사례가 없어도 질문할 수 있습니다.</p></div></header>
    <p v-if="!auth.ready" role="status">로그인 상태를 확인하고 있습니다.</p>
    <p v-else-if="!auth.user"><a href="/login">로그인</a> 후 근거 채팅을 이용할 수 있습니다.</p>
    <p v-if="loading" role="status">검색 가능한 승인 자료를 불러오고 있습니다.</p>
    <p v-if="error" role="alert">{{ error }} <button type="button" @click="loadCases">다시 불러오기</button></p>
    <template v-if="auth.user && !loading && !error">
      <div v-if="cases.length" class="source-controls">
        <label>검색할 기업·사례<select v-model="selectedId"><option :value="null">검색 범위를 선택해 주세요</option>
          <option v-for="item in cases" :key="item.case_id" :value="item.case_id">{{ item.company_name }} · {{ item.expansion_business }}</option>
        </select></label>
        <label>공시 자료 기준일<input v-model="asOf" type="date" :max="today" /></label>
      </div>
      <div v-if="company && selected" class="source-controls company-source-controls"><label>공시 자료 기준일<input v-model="asOf" type="date" :max="today" /></label><p>선택한 날짜까지 공개된 자료를 기준으로 답변합니다.</p></div>
      <EvidenceChat v-if="selected && asOf" :key="selected.case_id || selected.company_id" :candidate="selected" :as-of="asOf" :data-version="JSON.stringify(selected)" :company-mode="Boolean(companyId)" />
      <div v-else class="empty-chat"><span aria-hidden="true">IR</span><h3>{{ cases.length ? '검색할 공시 자료를 선택해 주세요' : '이 기업의 수집된 공시가 아직 없습니다' }}</h3>
        <p>{{ cases.length ? '사례를 고르면 해당 사례의 근거에 질문할 수 있습니다.' : '사업보고서 또는 감사보고서를 수집하면 기업 공시 채팅을 사용할 수 있습니다.' }}</p>
      </div>
    </template>
  </section>
</template>

<style scoped>
.rag-chat-panel { margin-top: 24px; padding: clamp(18px,3vw,32px); border: 1px solid #dce5f0; border-radius: 12px; background: white; scroll-margin-top: 90px; min-width: 0; }
.rag-header { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; }.rag-eyebrow { font-size: 12px; font-weight: 700; color: #3e6795; }h2 { margin: 8px 0; font-size: clamp(20px,3vw,26px); line-height: 1.5; }.rag-header p { margin: 10px 0 20px; color: #52647b; line-height: 1.8; font-size: 14px; }
.source-controls { display: grid; grid-template-columns: minmax(0,1fr) auto; gap: 14px; margin: 8px 0 16px; }.source-controls label { display: grid; gap: 7px; font-size: 13px; font-weight: 600; }select,input { box-sizing: border-box; min-height: 44px; min-width: 0; max-width: 100%; width: 100%; border: 1px solid #c9d6e7; border-radius: 7px; padding: 10px; background: white; color: #243d5c; font: inherit; }
.scope-notice { font-size: 13px; color: #6d5a36; padding: 12px; background: #fff9ed; border-radius: 6px; line-height: 1.8; }.empty-chat { padding: 48px 24px; text-align: center; background: #f5f8fc; border: 1px solid #e0e7f0; border-radius: 12px; }.empty-chat > span { display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px; border-radius: 12px; background: #153d6c; color: white; font-weight: 700; }.empty-chat h3 { font-size: 18px; }.empty-chat p { font-size: 14px; line-height: 1.9; color: #60738b; max-width: 520px; margin-inline: auto; }
.company-source-controls { grid-template-columns: 200px minmax(0, 1fr); align-items: end; padding: 16px 18px; background: #f7f9fc; border: 1px solid #e4ebf3; border-radius: 12px; }
.company-source-controls p { margin: 0 0 10px; color: #64758a; font-size: 12px; line-height: 1.7; }
@media(max-width:600px) { .source-controls { grid-template-columns: minmax(0,1fr); }.rag-header { flex-wrap: wrap; }.company-source-controls p { margin: 0; } }
</style>
