<script setup>
import { computed, onBeforeUnmount, ref, useId, watch } from 'vue'
import { auth, authenticatedRequest } from '../auth'
import EvidenceChat from './EvidenceChat.vue'

const props = defineProps({ companyId: Number, peerId: Number, initialCaseId: Number, initialAsOf: String, initialYear: Number })
const titleId = useId()
const cases = ref([])
const company = ref(null)
const peer = ref(null)
const scopeNotice = ref('')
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
  peer.value = null
  scopeNotice.value = ''
  selectedId.value = null
  error.value = ''
  if (!owner) { loading.value = false; return }
  loading.value = true
  try {
    const params = new URLSearchParams({ company_id: props.companyId })
    if (props.peerId) params.set('peer_id', props.peerId)
    const status = await authenticatedRequest(props.companyId ? `/api/radar/company-chat/?${params}` : '/api/radar/chat/')
    if (current !== generation || owner !== auth.user?.id) return
    if (props.peerId && (status.company?.company_id !== props.companyId || status.peer?.company_id !== props.peerId)) {
      throw new Error('선택한 두 기업의 검색 범위를 확인하지 못했습니다. 다시 불러와 주세요.')
    }
    cases.value = (status.cases || []).filter(item => !props.companyId || item.company_id === props.companyId)
    company.value = status.company || null
    peer.value = status.peer || null
    scopeNotice.value = status.scope_notice || ''
    today.value = status.today
    asOf.value = props.initialAsOf || status.today
    selectedId.value = cases.value.find(item => item.case_id === props.initialCaseId)?.case_id
      ?? cases.value.find(item => item.company_id === props.companyId)?.case_id ?? null
  } catch (failure) {
    if (current === generation) error.value = failure.message || '검색 가능한 자료를 불러오지 못했습니다.'
  } finally { if (current === generation) loading.value = false }
}

watch(() => [auth.user?.id, props.companyId, props.peerId, props.initialAsOf, props.initialYear], loadCases, { immediate: true })
watch(() => props.initialCaseId, (id) => { if (cases.value.some(item => item.case_id === id)) selectedId.value = id })
onBeforeUnmount(() => { ++generation })
</script>

<template>
  <section id="rag-chat" class="rag-chat-panel" :aria-labelledby="titleId">
    <h2 :id="titleId">{{ peer ? '두 기업 비교 · 공시 근거 AI 채팅' : company ? '단일 기업 조회 · 공시 근거 AI 채팅' : '공시 근거 AI 채팅' }}</h2>
    <p v-if="scopeNotice" role="status">{{ scopeNotice }}</p>
    <div v-if="$slots['scope-control'] && (!selected || !asOf)" class="fallback-scope"><slot name="scope-control" /></div>
    <p v-if="!auth.ready" role="status">로그인 상태를 확인하고 있습니다.</p>
    <p v-else-if="!auth.user"><a href="/login">로그인</a> 후 근거 채팅을 이용할 수 있습니다.</p>
    <p v-if="loading" role="status">검색 가능한 승인 자료를 불러오고 있습니다.</p>
    <p v-if="error" role="alert">{{ error }} <button type="button" @click="loadCases">다시 불러오기</button></p>
    <template v-if="auth.user && !loading && !error">
      <EvidenceChat v-if="selected && asOf" :key="`${selected.case_id || selected.company_id}:${peer?.company_id || ''}:${initialYear || ''}`" v-model:as-of="asOf" :candidate="selected" :peer="peer" :initial-year="initialYear" :max-as-of="today" :company-mode="Boolean(companyId)">
        <template v-if="$slots['scope-control'] || cases.length" #scope-control>
          <slot name="scope-control">
            <select v-model="selectedId" class="chat-scope-select" aria-label="검색할 기업·사례">
              <option :value="null">검색 범위를 선택해 주세요</option>
              <option v-for="item in cases" :key="item.case_id" :value="item.case_id">{{ item.company_name }} · {{ item.expansion_business }}</option>
            </select>
          </slot>
        </template>
      </EvidenceChat>
      <div v-else class="empty-chat">
        <select v-if="cases.length" v-model="selectedId" class="chat-scope-select" aria-label="검색할 기업·사례">
          <option :value="null">검색 범위를 선택해 주세요</option>
          <option v-for="item in cases" :key="item.case_id" :value="item.case_id">{{ item.company_name }} · {{ item.expansion_business }}</option>
        </select>
        <p v-else>검색할 수집 공시가 아직 없습니다.</p>
      </div>
    </template>
  </section>
</template>

<style scoped>
.rag-chat-panel { margin-top: 24px; scroll-margin-top: 90px; min-width: 0; }
h2 { margin: 0 0 12px; font-size: clamp(19px, 3vw, 24px); line-height: 1.5; }
.fallback-scope { margin-bottom: 12px; }
.empty-chat { padding: 24px; text-align: center; background: #f5f8fc; border: 1px solid #d9e3ef; border-radius: 14px; }
.empty-chat p { margin: 0; color: #52647b; }
.chat-scope-select { max-width: 100%; min-height: 42px; border: 1px solid #c5d3e5; border-radius: 8px; background: white; color: inherit; padding: 6px 10px; font: inherit; }
</style>
