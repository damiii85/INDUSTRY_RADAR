<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { auth, authenticatedRequest } from '../auth'

const props = defineProps({ companyId: { type: Number, required: true }, refreshKey: Number })
const prepared = ref(null)
const result = ref(null)
const loading = ref(false)
const running = ref(false)
const error = ref('')
const scope = ref('company')
const explain = ref(false)
const asOf = ref('')
const candidateYears = ref([2021, 2022, 2023, 2024])
const stages = { planned: '계획', research: '연구', development: '개발', commercialized: '사업화', production_supply: '양산·공급', revenue_generating: '매출 발생', expanding: '확장', withdrawn: '철수', unknown: '확인 불가' }
const path = '/api/benchmark/me/recommendations/'
const rows = computed(() => [...(result.value?.results || []), ...(result.value?.unknown_novelty_results || [])])
const canCompare = computed(() => prepared.value?.member?.status === 'ready_for_comparison' && prepared.value.eligible_company_count > 0)
let sequence = 0

function query() {
  const params = new URLSearchParams()
  if (scope.value === 'company') params.set('company_id', props.companyId)
  if (asOf.value) params.set('as_of', asOf.value)
  for (const year of [...candidateYears.value].sort()) params.append('candidate_years', year)
  return params.toString() ? `?${params}` : ''
}

async function prepare() {
  const current = ++sequence
  prepared.value = null
  result.value = null
  running.value = false
  error.value = ''
  explain.value = false
  if (!auth.user) { loading.value = false; return }
  if (!candidateYears.value.length) { error.value = '비교할 과거 연도를 하나 이상 선택해 주세요.'; loading.value = false; return }
  loading.value = true
  try {
    const data = await authenticatedRequest(`${path}${query()}`)
    if (current === sequence) {
      prepared.value = data
      result.value = data.result
      if (!asOf.value && data.scope?.as_of) asOf.value = data.scope.as_of
    }
  } catch (failure) {
    if (current === sequence) error.value = Object.values(failure.fields || {}).flat().join(' ') || failure.message
  } finally {
    if (current === sequence) loading.value = false
  }
}

async function compare() {
  if (!canCompare.value || running.value || loading.value) return
  const current = sequence
  const member = prepared.value.member
  running.value = true
  error.value = ''
  try {
    const data = await authenticatedRequest(path, { method: 'POST', body: {
      analysis_id: member.analysis_id, expected_profile_hash: member.profile_hash,
      candidate_years: [...candidateYears.value].sort(), ...(asOf.value ? { as_of: asOf.value } : {}),
      ...(scope.value === 'company' ? { company_id: props.companyId } : {}),
      generate_explanation: explain.value, external_ai_consent: explain.value,
    } })
    if (current === sequence) {
      result.value = data
      // Refresh counters without generating another explanation.
      const status = await authenticatedRequest(`${path}${query()}`)
      if (current === sequence) prepared.value = status
    }
  } catch (failure) {
    if (current === sequence) {
      const message = failure.message
      await prepare()
      error.value = message
    }
  } finally {
    if (current === sequence) running.value = false
  }
}

watch([() => auth.user?.id, () => props.companyId, () => props.refreshKey, scope, asOf,
  () => candidateYears.value.join(',')], prepare, { immediate: true })
onBeforeUnmount(() => { ++sequence })
</script>

<template>
  <section class="recommendations" aria-labelledby="recommendation-title" :aria-busy="loading || running">
    <h2 id="recommendation-title">과거 유사 기업과 신사업 검토 사례</h2>
    <p>우리 회사의 현재 사업과 다른 기업의 과거를 비교하고, 그 이후 공시에 등장한 확장 사례를 연결합니다.</p>
    <p v-if="!auth.ready" role="status">로그인 상태를 확인하고 있습니다.</p>
    <p v-else-if="!auth.user">회원 로그인과 회사 정보 입력 후 이용할 수 있습니다.</p>
    <template v-else>
      <label class="scope">조사 범위
        <select v-model="scope" :disabled="running"><option value="company">지금 보고 있는 기업</option><option value="all">전체 비교 기업</option></select>
      </label>
      <fieldset :disabled="running"><legend>비교할 과거 사업연도</legend>
        <label v-for="year in [2021, 2022, 2023, 2024, 2025]" :key="year"><input v-model="candidateYears" type="checkbox" :value="year" /> {{ year }}년</label>
      </fieldset>
      <label class="scope">공시 자료 기준일 <input v-model="asOf" type="date" :disabled="running" /></label>
      <p v-if="loading" role="status">비교 자료와 저장된 결과를 확인하고 있습니다.</p>
      <p v-if="error" role="alert">{{ error }}</p>
      <template v-if="prepared">
        <dl class="counts">
          <div><dt>수집 보고서</dt><dd>{{ prepared.catalog.collected_reports }}건</dd></div>
          <div><dt>승인 스냅샷</dt><dd>{{ prepared.catalog.approved_snapshots }}건</dd></div>
          <div><dt>검토 대기 스냅샷</dt><dd>{{ prepared.catalog.pending_snapshots || 0 }}건</dd></div>
          <div><dt>검토된 확장 사례</dt><dd>{{ prepared.catalog.approved_cases }}건</dd></div>
          <div><dt>검토 대기 사례</dt><dd>{{ prepared.catalog.pending_cases || 0 }}건</dd></div>
          <div><dt>현재 비교 가능한 기업</dt><dd>{{ prepared.eligible_company_count || 0 }}개</dd></div>
        </dl>
        <p class="note">자료 수량은 선택한 기업 범위의 전체 보유량입니다. 비교 가능 기업 수에는 연도·기준일·벡터 조건을 추가로 적용합니다.</p>
        <p v-if="prepared.status === 'profile_required'">먼저 회사 정보를 저장해 주세요.</p>
        <p v-else-if="prepared.status === 'profile_analysis_required'">위의 우리 회사 특징 분석을 완료하면 비교할 수 있습니다.</p>
        <p v-else-if="prepared.status === 'data_pending'">선택 범위의 공시 분석·확장 사례를 검토하고 있습니다. 검토 전 데이터를 임의 추천하지 않습니다.</p>
        <p v-else-if="prepared.status === 'stale'">자료 또는 승인 상태가 바뀌었습니다. 다시 비교해 주세요.</p>
        <label class="consent"><input v-model="explain" type="checkbox" :disabled="running || !canCompare" />
          <span>우리 회사의 사업 특징·관심 분야와 승인된 사례 근거를 외부 AI에 보내 관련성 설명도 생성합니다. 하루 {{ prepared.explanation_quota.limit }}회 중 {{ prepared.explanation_quota.remaining }}회 남았습니다.</span>
        </label>
        <p class="note">선택하지 않으면 AI 호출 없이 유사도와 사례만 계산합니다. 같은 조건의 완료 결과는 재사용합니다.</p>
        <button type="button" :disabled="!canCompare || loading || running || (explain && !prepared.explanation_quota.remaining)" @click="compare">{{ running ? '사례를 비교하고 있습니다…' : '과거 기업과 비교하기' }}</button>
      </template>
      <button type="button" class="secondary" :disabled="loading || running" @click="prepare">준비 상태 새로고침</button>
    </template>

    <template v-if="result">
      <p class="note">기준일 {{ result.query.as_of }} · 비교 연도 {{ result.query.candidate_years.join(', ') }} · 유사도는 성공 확률이 아닙니다.</p>
      <h3>과거 유사 기업</h3>
      <div class="similar-list">
        <article v-for="company in result.similar_companies" :key="company.company_id">
          <h4><a :href="`/companies/${company.company_id}?year=${company.matched_year}`">{{ company.name }} · {{ company.matched_year }}년</a></h4>
          <p>유사도 {{ company.similarity_score.toFixed(3) }}</p><p>{{ company.past_business }}</p>
          <p class="note">{{ company.reason }}</p>
          <a :href="company.source_url" target="_blank" rel="noopener noreferrer">당시 공시 확인</a>
        </article>
      </div>
      <h3>확장 사례 — 자사 신규성 확인 필요</h3>
      <p v-if="!rows.length">조건에 맞는 검토된 확장 사례가 없습니다.</p>
      <article v-for="candidate in rows" :key="candidate.candidate_key" class="case">
        <h4>{{ candidate.title }}</h4>
        <p>{{ candidate.company_name }}의 {{ candidate.matched_year }}년 사업과 비교 · {{ stages[candidate.latest_stage] }}</p>
        <p>확장 분야: {{ candidate.expansion_business }}</p>
        <details v-if="candidate.supporting_cases?.length"><summary>같은 분야로 표기된 다른 사례 {{ candidate.supporting_cases.length }}건</summary>
          <p class="note">동일한 분야 표기만 묶었습니다. 사업의 동일성과 전이 가능성은 추가 확인이 필요합니다.</p>
          <div v-for="support in candidate.supporting_cases" :key="support.candidate_key"><h5>{{ support.company_name }} · {{ support.title }}</h5><p v-for="item in support.timeline" :key="item.observation_id">{{ item.observed_year }}년 {{ stages[item.stage] }} — {{ item.summary }}</p></div>
        </details>
        <ol>
          <li v-for="item in candidate.timeline" :key="item.observation_id">
            {{ item.observed_year }}년 공시 · {{ stages[item.stage] }} · 사건 시점: {{ item.event_date?.value || '확인 불가' }}
            <span v-if="item.planned_event_date"> · 계획 일정: {{ item.planned_event_date.value }} (실행 확인 아님)</span>
            <p>{{ item.summary }}</p>
            <p v-if="item.subsequent_event === 'unknown'" class="note">과거 비교 시점 이후의 실제 사건인지 추가 확인이 필요합니다.</p>
            <details><summary>공시 근거</summary>
              <div v-for="proof in item.evidence" :key="`${proof.source_block_id}:${proof.start}`"><blockquote>{{ proof.quote }}</blockquote><a :href="proof.source_url" target="_blank" rel="noopener noreferrer">{{ proof.fiscal_year }}년 공시 원문</a></div>
            </details>
          </li>
        </ol>
        <template v-if="candidate.explanation.status === 'ready'">
          <h5>공시로 확인한 사실</h5><ul><li v-for="fact in candidate.explanation.facts" :key="fact">{{ fact }}</li></ul>
          <h5>우리와의 관련성 — AI 추론</h5><p>{{ candidate.explanation.inference }}</p>
          <h5>추가 확인할 조건</h5><ul><li v-for="item in candidate.explanation.unknowns" :key="item">{{ item }}</li></ul>
          <details><summary>AI 설명에 연결된 근거</summary><blockquote v-for="proof in candidate.explanation.evidence" :key="proof.source_block_id">{{ proof.quote }}</blockquote></details>
        </template>
        <p v-else-if="candidate.explanation.status === 'unavailable'" class="note">AI 설명을 제공하지 못했습니다. 계산 결과와 공시 근거는 확인할 수 있습니다.</p>
      </article>
      <details v-if="result.risk_cases.length"><summary>철수·중단 사례 {{ result.risk_cases.length }}건</summary><article v-for="candidate in result.risk_cases" :key="candidate.candidate_key"><h4>{{ candidate.company_name }} · {{ candidate.title }}</h4><p v-for="item in candidate.timeline" :key="item.observation_id">{{ item.observed_year }}년 {{ stages[item.stage] }}: {{ item.summary }}</p></article></details>
      <p v-for="warning in result.warnings" :key="warning.code" class="note">{{ warning.message }}</p>
    </template>
  </section>
</template>

<style scoped>
.recommendations { margin-block: 22px; padding: clamp(18px, 3vw, 30px); border: 1px solid #d9e3f0; border-radius: 10px; background: white; }
h2 { margin-top: 0; font-size: 22px; } h3 { margin-top: 28px; } h4 { margin: 0; font-size: 17px; } h5 { margin-bottom: 6px; font-size: 15px; }
p, li { line-height: 1.75; overflow-wrap: anywhere; }
.scope { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
select, button, input[type='date'] { min-height: 44px; padding: 10px 16px; border: 1px solid #c3d1e3; border-radius: 6px; font: inherit; }
fieldset { display: flex; gap: 14px; flex-wrap: wrap; margin: 16px 0; padding: 12px; border: 1px solid #d9e3f0; }
button { margin: 10px 12px 0 0; background: #0b1f46; color: white; cursor: pointer; } button:disabled { opacity: .5; cursor: not-allowed; }
.secondary { background: white; color: #0b1f46; }
.consent { display: flex; gap: 10px; align-items: start; margin-top: 20px; }.consent input { margin-top: 6px; }
.counts, .similar-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin: 20px 0; }
.counts div, .similar-list article, .case { padding: 16px; border: 1px solid #e1e8f1; border-radius: 8px; background: #f8faff; }
dt, .note { color: #52647b; } dd { margin: 8px 0 0; font-weight: 700; }
.case { margin-top: 18px; }.note { font-size: 14px; } blockquote { margin: 10px 0; padding-left: 12px; border-left: 3px solid #bed1e7; white-space: pre-wrap; overflow-wrap: anywhere; }
@media (max-width: 680px) { .counts, .similar-list { grid-template-columns: minmax(0, 1fr); } }
</style>
