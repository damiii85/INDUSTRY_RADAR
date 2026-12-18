<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { auth, authenticatedRequest } from '../auth'
import AnalysisLoading from './AnalysisLoading.vue'
import { preloadAnalysisImages } from './analysisLoadingSteps'
import { createMinimumDisplay } from '../utils/minimumDisplay'
defineEmits(['ask-case'])

const props = defineProps({ companyId: { type: Number, required: true }, refreshKey: Number })
const prepared = ref(null)
const result = ref(null)
const loading = ref(false)
const running = ref(false)
const display = createMinimumDisplay()
const error = ref('')
const scope = ref('all')
const explain = ref(false)
const asOf = ref('')
const candidateYears = ref([2021, 2022, 2023, 2024])
const stages = { planned: '계획', research: '연구', development: '개발', commercialized: '사업화', production_supply: '양산·공급', revenue_generating: '매출 발생', expanding: '확장', withdrawn: '철수', unknown: '확인 불가' }
const path = '/api/benchmark/me/recommendations/'
const rows = computed(() => [...(result.value?.results || []), ...(result.value?.unknown_novelty_results || [])])
const leadCandidate = computed(() => rows.value.find((candidate) => ['direct', 'adjacent'].includes(candidate.suitability?.level)))

function direction(candidate) {
  const level = candidate.suitability?.level
  if (!level || level === 'unknown') return '현재 역량과의 연결 근거부터 확인해 주세요.'
  return level === 'direct'
    ? '현재 사업과 같은 분야의 사례입니다. 제품·고객 요구사항이 맞는지 검토해 보세요.'
    : '현재 역량과 인접한 분야입니다. 활용할 수 있는 제품·공정과 추가 조건부터 검토해 보세요.'
}
function distinctSummary(item) {
  const normalize = (value) => String(value || '').replace(/\s+/g, '')
  return item.evidence.some((proof) => normalize(proof.quote) === normalize(item.summary)) ? '' : item.summary
}
const canCompare = computed(() => prepared.value?.member?.status === 'ready_for_comparison' && prepared.value.eligible_company_count > 0)
const canExplain = computed(() => canCompare.value && (prepared.value.explanation_quota.enabled === false || prepared.value.explanation_quota.remaining > 0))
const blockedReason = computed(() => {
  if (!prepared.value) return ''
  if (prepared.value.member?.status === 'profile_required') return '추천에 사용할 우리 회사 정보를 먼저 저장해 주세요.'
  if (prepared.value.member?.status !== 'ready_for_comparison') return '우리 회사 특징 분석을 먼저 완료해 주세요. 기업의 공시 조회와는 별도 단계입니다.'
  if (!prepared.value.eligible_company_count) return scope.value === 'company'
    ? '이 기업에는 선택한 조건에 맞는 공개 승인 분석이 없어 비교할 수 없습니다. 전체 비교 기업에서 추천 사례를 확인할 수 있습니다.'
    : '선택한 연도·기준일에 맞는 공개 승인 분석이 없습니다. 비교 연도와 기준일을 확인해 주세요.'
  return ''
})
let sequence = 0
let controller
onMounted(preloadAnalysisImages)

function query() {
  const params = new URLSearchParams()
  if (scope.value === 'company') params.set('company_id', props.companyId)
  if (asOf.value) params.set('as_of', asOf.value)
  for (const year of [...candidateYears.value].sort()) params.append('candidate_years', year)
  return params.toString() ? `?${params}` : ''
}

async function prepare() {
  const current = ++sequence
  controller?.abort()
  controller = new AbortController()
  const signal = controller.signal
  display.cancel()
  prepared.value = null
  result.value = null
  running.value = false
  error.value = ''
  explain.value = false
  if (!auth.user) { loading.value = false; return }
  if (!candidateYears.value.length) { error.value = '비교할 과거 연도를 하나 이상 선택해 주세요.'; loading.value = false; return }
  loading.value = true
  try {
    const data = await authenticatedRequest(`${path}${query()}`, { signal })
    if (current === sequence) {
      prepared.value = data
      result.value = data.result
      if (!asOf.value && data.scope?.as_of) asOf.value = data.scope.as_of
    }
  } catch (failure) {
    if (current === sequence && failure.name !== 'AbortError') error.value = Object.values(failure.fields || {}).flat().join(' ') || failure.message
  } finally {
    if (current === sequence) loading.value = false
  }
}

async function compare() {
  if (!canCompare.value || running.value || loading.value) return
  const current = sequence
  const member = prepared.value.member
  controller?.abort()
  controller = new AbortController()
  const signal = controller.signal
  display.start()
  running.value = true
  result.value = null
  error.value = ''
  try {
    const data = await authenticatedRequest(path, { method: 'POST', signal, body: {
      analysis_id: member.analysis_id, expected_profile_hash: member.profile_hash,
      candidate_years: [...candidateYears.value].sort(), ...(asOf.value ? { as_of: asOf.value } : {}),
      ...(scope.value === 'company' ? { company_id: props.companyId } : {}),
      generate_explanation: explain.value, external_ai_consent: explain.value,
    } })
    if (current === sequence) {
      // Refresh counters without generating another explanation.
      const status = await authenticatedRequest(`${path}${query()}`, { signal })
      if (current !== sequence) return
      const shown = await display.finish()
      if (shown && current === sequence) {
        result.value = data
        prepared.value = status
      }
    }
  } catch (failure) {
    if (current === sequence && failure.name !== 'AbortError') {
      const message = failure.message || 'AI 추천 결과를 불러오지 못했어요.'
      const refresh = prepare()
      error.value = message
      await refresh
    }
  } finally {
    if (current === sequence) {
      display.cancel()
      running.value = false
    }
  }
}

watch([() => auth.user?.id, () => props.companyId, () => props.refreshKey, scope, asOf,
  () => candidateYears.value.join(',')], prepare, { immediate: true })
watch(canExplain, (allowed) => { if (!allowed) explain.value = false })
onBeforeUnmount(() => { ++sequence; controller?.abort(); display.cancel() })
</script>

<template>
  <section class="recommendations" aria-labelledby="recommendation-title" :aria-busy="loading || running">
    <h2 id="recommendation-title">우리 회사를 위한 AI 추천</h2>
    <p>우리 회사의 현재 사업과 다른 기업의 과거를 비교하고, 그 이후 공시에 등장한 확장 사례를 연결합니다.</p>
    <p class="note">기본은 전체 비교 기업에서 찾는 맞춤 추천입니다. 현재 보고 있는 기업의 공시 승인 상태와 별도로 비교합니다.</p>
    <div v-if="result" class="result-summary" aria-label="추천 결과 요약">
      <span class="eyebrow">이번 분석의 핵심</span>
      <template v-if="leadCandidate">
        <h3>{{ leadCandidate.direction_proposal?.headline || `${leadCandidate.expansion_business} 분야를 먼저 검토해 보세요` }}</h3>
        <p>{{ direction(leadCandidate) }}</p>
        <p class="note">확인된 사례를 바탕으로 제시하는 검토 순서입니다. 진출 가능성이나 수익성을 확정한 결론은 아닙니다.</p>
        <a class="summary-link" :href="`#recommendation-case-${leadCandidate.case_id}`">추천 이유와 다음 행동 확인하기 <span aria-hidden="true">↓</span></a>
      </template>
      <template v-else>
        <h3>{{ rows.length ? '현재 정보로는 적합한 확장 방향을 고르기 어렵습니다' : '비교 조건에 맞는 확장 사례가 없습니다' }}</h3>
        <p>현재 제품·보유 기술을 구체적으로 보완하거나 비교 연도·범위를 확인해 주세요. 아래 공시 사례는 참고 자료로 확인할 수 있습니다.</p>
      </template>
    </div>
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
      <AnalysisLoading v-if="running" />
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
        <div v-if="blockedReason" class="notice" role="status">
          <p>{{ blockedReason }}</p>
          <button v-if="scope === 'company' && prepared.member?.status === 'ready_for_comparison' && !prepared.eligible_company_count"
            type="button" class="secondary" :disabled="loading || running" @click="scope = 'all'">전체 비교 기업으로 전환</button>
          <a v-if="prepared.member?.status === 'profile_required'" href="/mypage">우리 회사 정보 입력하기</a>
          <a v-else-if="prepared.member?.status !== 'ready_for_comparison'" href="#company-analysis">AI 추천을 위한 회사 분석으로 이동</a>
        </div>
        <p v-else-if="prepared.status === 'stale'">자료 또는 승인 상태가 바뀌었습니다. 다시 비교해 주세요.</p>
        <label class="consent"><input v-model="explain" type="checkbox" :disabled="loading || running || !canExplain" />
          <span>우리 회사의 사업 특징·현재 역량의 소개 인용문·관심 분야와 승인된 사례 근거를 외부 AI에 보내 관련성 설명도 생성합니다.<template v-if="prepared.explanation_quota.enabled !== false"> 하루 {{ prepared.explanation_quota.limit }}회 중 {{ prepared.explanation_quota.remaining }}회 남았습니다.</template></span>
        </label>
        <p class="note">위 체크는 AI 설명 추가에만 필요합니다. 체크하지 않아도 아래 버튼으로 유사도와 추천 사례를 분석할 수 있습니다. 같은 조건의 완료 결과는 재사용합니다.</p>
        <p v-if="canCompare && prepared.explanation_quota.enabled !== false && !prepared.explanation_quota.remaining" class="note">오늘 AI 설명 한도를 사용했습니다. 체크 없이 기본 추천 비교는 계속할 수 있습니다.</p>
        <button type="button" :disabled="!canCompare || loading || running || (explain && !canExplain)" @click="compare">{{ running ? 'AI 추천을 준비하고 있어요…' : 'AI 추천 보기' }}</button>
      </template>
      <button type="button" class="secondary" :disabled="loading || running" @click="prepare">준비 상태 새로고침</button>
    </template>

    <template v-if="result">
      <p class="note">기준일 {{ result.query.as_of }} · 비교 연도 {{ result.query.candidate_years.join(', ') }} · 유사도는 성공 확률이 아닙니다.</p>
      <details class="comparison-background">
      <summary>어떤 기업과 비교했나요? · 과거 유사 기업 {{ result.similar_companies.length }}개</summary>
      <p class="section-subtitle">추천의 출발점이 된 과거 사업입니다. 기업 간 유사성이 같은 확장 성과를 보장하지는 않습니다.</p>
      <div class="similar-list">
        <article v-for="company in result.similar_companies" :key="company.company_id">
          <h4><a :href="`/companies/${company.company_id}?year=${company.matched_year}`">{{ company.name }} · {{ company.matched_year }}년</a></h4>
          <p>유사도 {{ company.similarity_score.toFixed(3) }}</p><p>{{ company.past_business }}</p>
          <p class="note">{{ company.reason }}</p>
          <a :href="company.source_url" target="_blank" rel="noopener noreferrer">당시 공시 확인</a>
        </article>
      </div>
      </details>
      <div class="section-heading"><h3>검토할 확장 방향</h3>
      <p class="section-subtitle">무엇을 검토할지, 왜 연결되는지, 무엇을 확인해야 할지 순서대로 살펴보세요.</p></div>
      <p v-if="result.suitability_summary?.status === 'unconfirmed'" class="notice" role="status">현재 입력과 연결할 역량 근거가 부족합니다. 아래 사례는 참고 자료이며 적합한 진출 분야로 확인되지 않았습니다. 현재 제품·보유 기술을 구체적으로 보완해 주세요.</p>
      <p v-if="!rows.length">조건에 맞는 검토된 확장 사례가 없습니다.</p>
      <article v-for="(candidate, index) in rows" :id="`recommendation-case-${candidate.case_id}`" :key="candidate.candidate_key" class="case">
        <header class="case-header"><span class="eyebrow">검토 후보 {{ index + 1 }}</span>
        <h4>{{ candidate.expansion_business }}</h4>
        <span class="fit-badge">{{ candidate.suitability?.label || '연관성 확인 필요' }}</span>
        <p class="case-direction">{{ candidate.direction_proposal?.headline || direction(candidate) }}</p>
        <p v-if="candidate.direction_proposal?.status === 'exploratory'" class="note">이 방향은 계획·개발 사례를 참고한 탐색 제안입니다. 양산·매출이 확인된 사례와 구분해 주세요.</p></header>
        <section v-if="candidate.suitability" class="suitability" aria-label="우리 회사와의 연관성">
          <h5><span class="step-number">1</span> 우리 회사와 연결되는 이유</h5>
          <p class="section-subtitle">저장한 회사 소개에서 확인한 역량과 확장 분야의 연관성입니다. 기술 이전 가능성은 추가 검토가 필요합니다.</p>
          <ul v-if="candidate.suitability.basis.length">
            <li v-for="basis in candidate.suitability.basis" :key="basis.domain">
              {{ basis.domain }} · {{ basis.relation === 'direct' ? '같은 분야' : '인접 분야' }}
              <blockquote v-for="proof in basis.member_evidence" :key="`${proof.field}:${proof.quote}`">회사 소개: {{ proof.quote }}</blockquote>
            </li>
          </ul>
          <p v-else>현재 입력에서 확장 분야와 연결할 보유 역량을 확인하지 못했습니다. 역량이 없다는 뜻은 아닙니다.</p>
        </section>
        <details v-if="candidate.supporting_cases?.length"><summary>같은 분야로 표기된 다른 사례 {{ candidate.supporting_cases.length }}건</summary>
          <p class="note">동일한 분야 표기만 묶었습니다. 사업의 동일성과 전이 가능성은 추가 확인이 필요합니다.</p>
          <div v-for="support in candidate.supporting_cases" :key="support.candidate_key"><h5>{{ support.company_name }} · {{ support.title }}</h5><p v-for="item in support.timeline" :key="item.observation_id">{{ item.observed_year }}년 {{ stages[item.stage] }} — {{ item.summary }}</p></div>
        </details>
        <section class="evidence-section"><h5><span class="step-number">2</span> 다른 기업은 어디까지 실행했나요?</h5>
        <p class="section-subtitle">{{ candidate.company_name }}의 공시로 확인한 사실입니다. 이 기업의 성과가 우리 회사의 예상 성과를 뜻하지는 않습니다.</p>
        <p class="note">{{ candidate.matched_year }}년 기존 사업과 비교 · 최근 확인 단계: {{ stages[candidate.latest_stage] }}</p>
        <div v-if="candidate.direction_proposal" class="observed-products">
          <p v-if="candidate.direction_proposal.observed_products.length"><strong>공시 인용에서 확인한 제품 표현</strong></p>
          <a v-for="product in candidate.direction_proposal.observed_products" :key="product.name" class="product-chip"
            :href="product.evidence.source_url" target="_blank" rel="noopener noreferrer">{{ product.name }} · 원문 확인</a>
          <p v-if="!candidate.direction_proposal.observed_products.length" class="note">선택한 인용만으로 제품 세부명을 확인하기 어렵습니다. 상세 제품과 사양은 원문에서 추가 확인해야 합니다.</p>
        </div>
        <ol class="evidence-timeline">
          <li v-for="item in candidate.timeline" :key="item.observation_id">
            {{ item.observed_year }}년 공시 · {{ stages[item.stage] }} · 사건 시점: {{ item.event_date?.value || '확인 불가' }}
            <span v-if="item.planned_event_date"> · 계획 일정: {{ item.planned_event_date.value }} (실행 확인 아님)</span>
            <p v-if="distinctSummary(item)">{{ distinctSummary(item) }}</p>
            <p v-if="item.subsequent_event === 'unknown'" class="note">과거 비교 시점 이후의 실제 사건인지 추가 확인이 필요합니다.</p>
            <details class="source-excerpt"><summary>공시 원문 발췌 · 앞뒤 문맥 보기</summary>
              <p class="section-subtitle">같은 원문 문단에서 앞뒤 내용을 함께 발췌했습니다. 강조한 부분이 이 판단의 직접 근거이며, 생략한 부분은 …로 표시합니다.</p>
              <div v-for="proof in item.evidence" :key="`${proof.source_block_id}:${proof.start}`" class="excerpt-fragment">
                <p class="excerpt-location">{{ proof.fiscal_year }}년 공시 <template v-if="proof.section_path?.length"> · {{ proof.section_path.join(' › ') }}</template></p>
                <blockquote v-if="proof.excerpt" class="excerpt-text"><span v-if="proof.excerpt.leading_omitted" class="ellipsis">… </span><span>{{ proof.excerpt.before }}</span><mark>{{ proof.excerpt.highlight }}</mark><span>{{ proof.excerpt.after }}</span><span v-if="proof.excerpt.trailing_omitted" class="ellipsis"> …</span></blockquote>
                <blockquote v-else class="excerpt-text">{{ proof.quote }}</blockquote>
                <a :href="proof.source_url" target="_blank" rel="noopener noreferrer">{{ proof.fiscal_year }}년 공시 전체 보기 ↗</a>
              </div>
            </details>
          </li>
        </ol>
        </section>
        <section v-if="candidate.suitability" class="conditions-section">
          <h5><span class="step-number">3</span> 시작하기 전에 확인할 조건</h5>
          <p class="section-subtitle">일반적인 검토 항목입니다. 우리 회사에 이 역량이 없다고 판정한 목록은 아닙니다.</p>
          <ul><li v-for="check in candidate.suitability.checks" :key="check">{{ check }}</li></ul>
          <details v-if="candidate.direction_proposal"><summary>아직 확인되지 않은 정보</summary>
            <ul><li v-for="item in candidate.direction_proposal.unconfirmed" :key="item">{{ item }}</li></ul>
          </details>
        </section>
        <section class="next-action">
          <h5><span class="step-number">4</span> 다음에는 이렇게 확인해 보세요</h5>
          <p class="section-subtitle">공시 사실과 구분되는 검토 제안입니다. 구체적인 진출 방식은 아직 확인되지 않았습니다.</p>
          <ol v-if="candidate.direction_proposal" class="validation-steps">
            <li v-for="step in candidate.direction_proposal.validation_steps" :key="step.action">
              <strong>{{ step.action }}</strong>
              <p><span class="task-label">확인할 자료</span>{{ step.deliverable }}</p>
              <p><span class="task-label">판단 기준</span>{{ step.decision_rule }}</p>
            </li>
          </ol>
          <ol v-else-if="candidate.suitability?.level && candidate.suitability.level !== 'unknown'">
            <li>이 분야에서 공급하거나 수행할 제품·공정을 구체적으로 정리해 보세요.</li>
            <li>현재 보유 기술·설비로 대응할 수 있는 부분과 추가 검증할 부분을 나눠 보세요.</li>
            <li>고객 요구 사양과 시험·인증 조건을 확인한 뒤 소규모 검증 범위를 정해 보세요.</li>
          </ol>
          <p v-else>현재 회사의 제품·공정·보유 기술을 먼저 보완해 주세요. 이 사례를 진출 우선순위로 정하기에는 연결 근거가 부족합니다.</p>
          <p v-if="candidate.direction_proposal" class="note">{{ candidate.direction_proposal.caution }}</p>
        </section>
        <details v-if="candidate.explanation.status === 'ready'" class="ai-explanation"><summary>AI가 덧붙인 관련성 설명</summary>
          <h5>공시로 확인한 사실</h5><ul><li v-for="fact in candidate.explanation.facts" :key="fact">{{ fact }}</li></ul>
          <h5>우리와의 관련성 — AI 추론</h5><p>{{ candidate.explanation.inference }}</p>
          <h5>추가 확인할 조건</h5><ul><li v-for="item in candidate.explanation.unknowns" :key="item">{{ item }}</li></ul>
          <details><summary>AI 설명에 연결된 근거</summary><blockquote v-for="proof in candidate.explanation.evidence" :key="proof.source_block_id">{{ proof.quote }}</blockquote></details>
        </details>
        <p v-else-if="candidate.explanation.status === 'unavailable'" class="note">AI 설명을 제공하지 못했습니다. 계산 결과와 공시 근거는 확인할 수 있습니다.</p>
        <details v-if="candidate.suitability" class="judgment-limits"><summary>이 판단의 범위와 한계</summary>
          <p v-for="limit in candidate.suitability.limitations" :key="limit" class="note">{{ limit }}</p>
          <p class="note">회원 회사에 실제로 새로운 사업인지는 확인되지 않았습니다. 유사도는 성공 확률이 아닙니다.</p>
        </details>
        <button type="button" class="secondary case-chat-link" @click="$emit('ask-case', candidate.case_id)">이 사례로 근거 채팅 시작 <span aria-hidden="true">↓</span></button>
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
.notice { margin: 16px 0; padding: 14px; border-left: 3px solid #b47716; background: #fff8e8; }
.result-summary { margin: 24px 0; padding: clamp(20px, 3vw, 30px); border: 1px solid #b9d3ee; border-radius: 12px; background: #eef5ff; }
.result-summary h3 { margin: 10px 0; font-size: clamp(21px, 3vw, 27px); color: #102f59; line-height: 1.5; }
.eyebrow { color: #335d8b; font-size: 13px; font-weight: 700; letter-spacing: .04em; }
.summary-link { display: inline-block; margin-top: 6px; color: #164f91; font-weight: 700; text-underline-offset: 4px; }
.comparison-background { margin: 24px 0; padding: 18px; background: #f6f8fc; border: 1px solid #e1e8f1; border-radius: 8px; }
summary { cursor: pointer; line-height: 1.65; }
.section-heading h3 { margin-bottom: 4px; }
.section-subtitle { margin: 6px 0 14px; color: #52647b; font-size: 14px; line-height: 1.75; }
.case { padding: 0; overflow: hidden; background: white; scroll-margin-top: 100px; }
.case-header { padding: 24px; background: #f4f8ff; border-bottom: 1px solid #e1e8f1; }
.case-header h4 { font-size: 22px; line-height: 1.5; margin: 8px 0 12px; }
.fit-badge { display: inline-block; padding: 5px 10px; border-radius: 6px; color: #254b76; background: #e3edf9; font-size: 13px; }
.case-direction { margin-bottom: 0; font-weight: 600; }
.case > section { margin: 0 24px; padding: 20px 0; border-bottom: 1px solid #e7edf5; }
.case h5 { margin: 0 0 8px; font-size: 17px; }
.step-number { display: inline-flex; align-items: center; justify-content: center; width: 25px; height: 25px; margin-right: 6px; border-radius: 50%; background: #e9f0f9; color: #214d7a; font-size: 13px; }
.evidence-timeline { padding-left: 22px; }
.evidence-timeline > li + li { margin-top: 20px; }
.case > .next-action { margin: 18px 24px; padding: 18px; border: 1px solid #d3e4db; border-radius: 8px; background: #f2f8f4; }
.case > details, .case > .note { margin: 18px 24px; }
.next-action ol { padding-left: 22px; margin-bottom: 0; }
.product-chip { display: inline-block; margin: 0 8px 10px 0; padding: 6px 10px; border: 1px solid #d0dfee; border-radius: 6px; color: #285783; font-size: 14px; text-underline-offset: 3px; }
.validation-steps > li + li { margin-top: 18px; padding-top: 16px; border-top: 1px solid #d7e5dd; }
.validation-steps p { margin: 7px 0; }
.task-label { display: block; color: #476755; font-size: 12px; font-weight: 700; }
.source-excerpt { margin-top: 12px; }
.excerpt-fragment { margin: 14px 0; padding: 16px; background: #f7f9fc; border: 1px solid #e1e8f1; border-radius: 8px; }
.excerpt-location { margin: 0 0 10px; font-size: 12px; color: #52647b; }
.excerpt-text { margin: 0 0 12px; padding: 0; border: 0; color: #52647b; line-height: 1.95; white-space: pre-wrap; }
.excerpt-text mark { background: #fff0b8; color: #273b53; padding: 1px 0; box-decoration-break: clone; -webkit-box-decoration-break: clone; }
.ellipsis { color: #6d7d90; }
.case-chat-link { margin: 0 24px 24px; }
@media (max-width: 680px) { .counts, .similar-list { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 480px) { .case-header { padding: 18px; } .case > section { margin-inline: 18px; } .case > .next-action { margin: 16px; padding: 16px; } .case > details { margin-inline: 18px; } }
</style>
