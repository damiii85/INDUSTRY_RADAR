<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { auth, authenticatedRequest } from '../auth'
import AnalysisLoading from './AnalysisLoading.vue'
import { preloadAnalysisImages } from './analysisLoadingSteps'
import { createMinimumDisplay } from '../utils/minimumDisplay'

const props = defineProps({
  profileVersion: { type: Object, default: null },
  dirty: Boolean,
  profileLoading: Boolean,
  profileSaving: Boolean,
})
const emit = defineEmits(['updated'])
const state = ref(null)
const loading = ref(false)
const running = ref(false)
const display = createMinimumDisplay()
const consent = ref(false)
const error = ref('')
const runError = ref('')
const labels = {
  profile_required: '회사 정보를 먼저 저장해 주세요.', not_started: 'AI 추천에 사용할 우리 회사의 특징을 정리해요.',
  running: '이 계정의 AI 요청이 진행 중입니다.', needs_more_information: '사업 소개를 보완해 주세요.',
  ready_for_comparison: '회사 분석이 끝났어요. 이제 AI 추천을 확인해 보세요.', stale: '저장한 회사 정보가 변경됐어요. 다시 분석해 주세요.',
  failed: '지난 분석을 완료하지 못했어요.',
}
const fields = [
  ['current_business', '현재 사업'], ['products_services', '제품·서비스'],
  ['capabilities', '보유 역량'], ['customer_groups', '고객군'], ['plans', '향후 계획'],
]
const normalize = (value) => String(value || '').replace(/\s+/g, '').replace(/[.!?。]+$/, '')
const featureGroups = computed(() => Object.fromEntries(fields.map(([key]) => {
  const groups = new Map()
  for (const fact of state.value?.profile_summary?.[key] || []) {
    const quote = String(fact.quote || '').trim()
    const identity = normalize(quote) || normalize(fact.value)
    if (!groups.has(identity)) groups.set(identity, { quote, summaries: [] })
    const group = groups.get(identity)
    if (normalize(fact.value) !== normalize(quote)
        && !group.summaries.some(value => normalize(value) === normalize(fact.value))) {
      group.summaries.push(fact.value)
    }
  }
  return [key, [...groups.values()]]
})))
const path = '/api/benchmark/me/analysis/'
let generation = 0
let statusSequence = 0
let analysisController
let statusController
onMounted(preloadAnalysisImages)

async function loadStatus() {
  if (!auth.user) return
  const owner = auth.user.id
  const current = ++statusSequence
  statusController?.abort()
  const controller = new AbortController()
  statusController = controller
  loading.value = true
  error.value = ''
  try {
    const data = await authenticatedRequest(path, { signal: controller.signal })
    if (auth.user?.id === owner && current === statusSequence) state.value = data
  } catch (failure) {
    if (failure.name !== 'AbortError' && auth.user?.id === owner && current === statusSequence) error.value = failure.message
  } finally {
    if (auth.user?.id === owner && current === statusSequence) loading.value = false
  }
}

async function startAnalysis() {
  if (running.value || props.dirty || !props.profileVersion || !consent.value || !state.value?.can_run
      || !state.value.profile_hash || state.value.status === 'profile_required') return
  const current = generation
  const owner = auth.user?.id
  const controller = new AbortController()
  analysisController = controller
  display.start()
  running.value = true
  runError.value = ''
  ++statusSequence
  statusController?.abort()
  try {
    const result = await authenticatedRequest(path, { method: 'POST', signal: controller.signal, body: {
      expected_profile_hash: state.value.profile_hash, external_ai_consent: true,
    } })
    if (current !== generation || auth.user?.id !== owner) return
    if (result.status !== 'failed') {
      const shown = await display.finish()
      if (!shown) return
    }
    if (current === generation && auth.user?.id === owner) {
      state.value = result
      emit('updated')
    }
  } catch (failure) {
    if (current !== generation || auth.user?.id !== owner || failure.name === 'AbortError') return
    display.cancel()
    running.value = false
    runError.value = failure.message || '서버 연결을 확인해 주세요. 분석을 자동으로 다시 실행하지 않습니다.'
    await loadStatus()
  } finally {
    if (current === generation) {
      display.cancel()
      running.value = false
      analysisController = null
    }
  }
}

watch(() => auth.user?.id, () => {
  ++generation
  ++statusSequence
  analysisController?.abort()
  statusController?.abort()
  display.cancel()
  state.value = null
  running.value = false
  loading.value = false
  consent.value = false
  error.value = ''
  runError.value = ''
  if (auth.user) loadStatus()
}, { immediate: true })
watch(() => props.profileVersion, () => {
  consent.value = false
  if (running.value) {
    ++generation
    ++statusSequence
    analysisController?.abort()
    display.cancel()
    running.value = false
  }
  if (auth.user) loadStatus()
})
onBeforeUnmount(() => {
  ++generation
  ++statusSequence
  analysisController?.abort()
  statusController?.abort()
  display.cancel()
})
</script>

<template>
  <section id="company-analysis" class="member-analysis" aria-labelledby="member-analysis-title" :aria-busy="running || loading">
    <h2 id="member-analysis-title">AI 추천을 위한 회사 분석</h2>
    <p>저장한 사업 소개에서 현재 사업·제품·역량과 향후 계획을 구분합니다. 분석을 완료하면 기업 상세에서 과거 유사 기업과 확장 사례를 비교할 수 있습니다.</p>
    <p v-if="props.dirty" class="notice" role="status">수정 중인 회사 정보가 있어요. 먼저 회사 정보를 저장해 주세요.</p>
    <p v-if="loading && !state" role="status">분석 상태를 불러오고 있습니다.</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="runError" role="alert">{{ runError }}</p>
    <template v-if="state">
      <AnalysisLoading v-if="running" />
      <p v-else class="status" role="status">{{ labels[state.status] }}</p>
      <p v-if="state.status === 'ready_for_comparison'">현재 결과는 우리 회사의 비교용 특징이며, 다른 기업의 사례를 연결한 신사업 추천 결과는 아닙니다.</p>
      <p v-if="state.quota && state.quota.enabled !== false">오늘 새 분석 {{ state.quota.used }} / {{ state.quota.limit }}회 사용 · 기존 결과 조회는 추가 호출하지 않습니다.</p>
      <p v-if="state.quota?.enabled !== false && state.quota?.remaining === 0">일일 한도를 사용했습니다. 한국시간 다음 날 0시 이후 다시 실행할 수 있어요.</p>
      <template v-if="state.status !== 'profile_required' && state.status !== 'ready_for_comparison'">
        <p>저장이나 새로고침만으로 AI가 실행되지 않습니다. 실패한 요청도 이용 횟수에 포함될 수 있습니다.</p>
        <label class="consent">
          <input v-model="consent" type="checkbox" :disabled="running" />
          <span>저장한 사업 소개와 산업 정보를 외부 AI에 전송해 특징을 분석하는 데 동의합니다.</span>
        </label>
        <button type="button" :disabled="!consent || !state.can_run || !props.profileVersion || props.dirty || props.profileLoading || props.profileSaving || running || loading"
          @click="startAnalysis">{{ running ? '추천을 준비하고 있어요…' : 'AI 추천 준비하기' }}</button>
      </template>
      <ul v-if="state.missing_information?.length">
        <li v-for="item in state.missing_information" :key="item">{{ item }}</li>
      </ul>
      <div v-if="state.status === 'ready_for_comparison'" class="feature-grid">
        <section v-for="[key, label] in fields" :key="key">
          <h3>{{ label }}</h3>
          <ul v-if="featureGroups[key]?.length" class="fact-list">
            <li v-for="(group, index) in featureGroups[key]" :key="index" class="fact-item">
              <p v-if="group.summaries.length" class="fact-summary">{{ group.summaries.join(' · ') }}</p>
              <template v-if="group.quote">
                <p class="evidence-label">내 소개에서 확인한 근거</p>
                <blockquote>{{ group.quote }}</blockquote>
              </template>
            </li>
          </ul>
          <p v-else>입력한 소개에서 확인하지 못했습니다.</p>
        </section>
        <section><h3>관심 분야</h3><p>{{ state.interests || '미입력' }}</p><small>현재 보유 역량과 구분합니다.</small></section>
      </div>
      <p v-for="item in state.limitations" :key="item" class="limitation">{{ item }}</p>
    </template>
    <button type="button" class="secondary" :disabled="loading || running" @click="loadStatus">분석 상태 새로고침</button>
  </section>
</template>

<style scoped>
.member-analysis { margin-top: 36px; padding: clamp(18px, 3vw, 30px); border: 1px solid #d6e2f0; border-radius: 10px; background: #f7faff; scroll-margin-top: 90px; }
h2 { margin-top: 0; font-size: 22px; }
p, li { line-height: 1.7; }
.status { font-weight: 700; color: #153e72; }
.notice { padding: 12px; border-left: 3px solid #b47716; background: #fff8e8; }
.consent { display: flex; align-items: start; gap: 10px; margin: 18px 0; }
.consent input { margin-top: 6px; }
button { min-height: 44px; margin: 8px 10px 8px 0; padding: 10px 18px; border: 1px solid #0b1f46; border-radius: 6px; background: #0b1f46; color: white; cursor: pointer; font: inherit; }
button:disabled { opacity: .5; cursor: not-allowed; }
.secondary { background: white; color: #0b1f46; }
.feature-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-block: 22px; }
.feature-grid section { padding: 16px; border: 1px solid #e1e8f0; border-radius: 8px; background: white; }
h3 { margin: 0; font-size: 16px; }
ul { padding-left: 20px; }
details { margin: 6px 0 14px; color: #52647b; }
blockquote { margin: 8px 0; padding: 10px; border-left: 3px solid #b8cce3; white-space: pre-wrap; overflow-wrap: anywhere; }
.fact-list { margin: 14px 0 0; padding: 0; list-style: none; }
.fact-item + .fact-item { margin-top: 16px; padding-top: 14px; border-top: 1px solid #edf1f6; }
.fact-summary { margin: 0 0 8px; font-weight: 600; }
.evidence-label { margin: 0; color: #60748f; font-size: 12px; font-weight: 600; }
.fact-item blockquote { margin: 7px 0 0; padding: 0 0 0 12px; border-left: 2px solid #cad9ea; color: #30465f; font-size: 14px; }
.limitation { color: #52647b; font-size: 14px; }
@media (max-width: 680px) { .feature-grid { grid-template-columns: minmax(0, 1fr); } }
</style>
