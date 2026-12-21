<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { apiRequest } from '../api'
import { accountRequest, auth, authenticatedRequest } from '../auth'
import DartCompanySearch from '../components/DartCompanySearch.vue'
import DartComparisonEvidence from '../components/DartComparisonEvidence.vue'
import EvidenceChat from '../components/EvidenceChat.vue'
import AnalysisLoading from '../components/AnalysisLoading.vue'
import { preloadAnalysisImages } from '../components/analysisLoadingSteps'
import { createMinimumDisplay } from '../utils/minimumDisplay'

const props = defineProps({ initialPeerId: Number, embedded: Boolean })

const company = ref(null)
const peer = ref(null)
const year = ref('')
const scope = ref('')
const result = ref(null)
const loading = ref(false)
const loadingTarget = ref(false)
const error = ref('')
const targetError = ref('')
const chat = ref(null)
const strategy = ref(null)
const strategyError = ref('')
const strategyRunning = ref(false)
const consent = ref(false)
const strategyHeading = ref(null)
const strategyResults = ref(null)
const comparisonHeading = ref(null)
const lastYears = ref([])
const display = createMinimumDisplay()
let strategyController
const chatHeading = ref(null)
let companySelected = false
let comparisonController
const prefillController = new AbortController()
const duplicate = computed(() => company.value && company.value.id === peer.value?.id)
const canCompare = computed(() => company.value && peer.value && !duplicate.value)
const availableYears = computed(() => lastYears.value.length ? lastYears.value : [...new Set([
  ...(company.value?.collected_years || []), ...(peer.value?.collected_years || []),
])].sort((left, right) => right - left))

const rows = [
  { key: 'revenue', label: '매출액' },
  { key: 'revenue_growth_percent', label: '전년 대비 매출 증감률', percent: true },
  { key: 'cost_of_sales', label: '매출원가' },
  { key: 'cost_ratio_percent', label: '매출원가율', percent: true },
]
const differenceNotes = {
  accounting_basis_mismatch: '감사보고서와 사업보고서의 회계 기준이 달라 단순 차이 계산을 보류했어요.',
  scope_mismatch: '회계 범위가 달라 차이를 계산할 수 없어요.',
  currency_mismatch: '통화가 달라 차이를 계산할 수 없어요.',
  period_unverified: '같은 회계 기간임을 확인할 수 없어 차이를 계산하지 않았어요.',
  data_pending: '한쪽 기업의 재무 자료가 아직 없어요.',
}
const integer = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 0 })
const rate = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 2 })
const signedRate = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 2, signDisplay: 'exceptZero' })

watch(() => auth.user?.id, async (id, _, onCleanup) => {
  if (!id || companySelected) return
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  loadingTarget.value = true
  targetError.value = ''
  try {
    const data = await accountRequest('me/analysis-target', { signal: controller.signal })
    if (!controller.signal.aborted && !companySelected) company.value = data.target
  } catch (failure) {
    if (failure.name !== 'AbortError') targetError.value = '등록한 기업을 불러오지 못했어요. 직접 검색할 수 있어요.'
  } finally {
    if (!controller.signal.aborted) loadingTarget.value = false
  }
}, { immediate: true })

onMounted(async () => {
  preloadAnalysisImages()
  const id = props.initialPeerId || Number(new URLSearchParams(window.location.search).get('peer'))
  if (!Number.isSafeInteger(id) || id < 1) return
  try {
    const selected = await apiRequest(`/api/companies/${id}/`, { signal: prefillController.signal })
    if (!peer.value && !prefillController.signal.aborted) peer.value = selected
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = '비교할 기업을 불러오지 못했어요. 검색해서 다시 선택해 주세요.'
  }
})

onUnmounted(() => {
  display.cancel()
  strategyController?.abort()
  comparisonController?.abort()
  prefillController.abort()
})

function choose(side, value) {
  display.cancel()
  strategyController?.abort()
  strategy.value = null
  strategyError.value = ''
  strategyRunning.value = false
  consent.value = false
  if (side === 'company') {
    companySelected = true
    company.value = value
  } else {
    prefillController.abort()
    peer.value = value
  }
  comparisonController?.abort()
  result.value = null
  error.value = ''
  loading.value = false
  year.value = ''
  scope.value = ''
  lastYears.value = []
  chat.value = null
}

async function compare() {
  if (!canCompare.value || loading.value || strategyRunning.value) return
  comparisonController?.abort()
  const controller = new AbortController()
  comparisonController = controller
  loading.value = true
  error.value = ''
  chat.value = null
  strategyController?.abort()
  display.cancel()
  strategy.value = null
  strategyError.value = ''
  strategyRunning.value = false
  consent.value = false
  const params = new URLSearchParams({ company_id: company.value.id, peer_id: peer.value.id })
  if (year.value) params.set('year', year.value)
  if (scope.value) params.set('scope', scope.value)
  try {
    const data = await apiRequest(`/api/companies/compare/?${params}`, { signal: controller.signal })
    if (!controller.signal.aborted) {
      result.value = data
      lastYears.value = data.available_years
      await nextTick()
      comparisonHeading.value?.focus({ preventScroll: true })
    }
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = failure.message || '비교 결과를 불러오지 못했어요.'
  } finally {
    if (comparisonController === controller) loading.value = false
  }
}

function metric(value, isPercent, currency, difference = false) {
  if (value == null) return '—'
  if (isPercent) return `${(difference ? signedRate : rate).format(value)}${difference ? '%p' : '%'}`
  const amount = BigInt(value)
  return `${difference && amount > 0n ? '+' : ''}${integer.format(amount)} ${currency === 'KRW' ? '원' : currency}`
}

function scopeName(metrics) {
  if (!metrics) return '재무 자료 없음'
  return metrics.scope === 'CFS' ? '연결 기준' : '별도 기준'
}

async function recommend() {
  if (!result.value || !auth.user || !consent.value || strategyRunning.value) return
  const current = new AbortController()
  strategyController = current
  strategyRunning.value = true
  strategyError.value = ''
  strategy.value = null
  display.start()
  await nextTick()
  strategyHeading.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  try {
    const payload = { company_id: result.value.company.id, peer_id: result.value.peer.id,
      as_of: result.value.as_of, external_ai_consent: true }
    if (result.value.fiscal_year) payload.year = result.value.fiscal_year
    if (result.value.scope) payload.scope = result.value.scope
    const response = await authenticatedRequest('/api/benchmark/strategy/', {
      method: 'POST', body: payload, signal: current.signal,
    })
    if (current.signal.aborted) return
    const shown = await display.finish()
    if (shown && !current.signal.aborted && strategyController === current) {
      strategy.value = response
      await nextTick()
      strategyResults.value?.focus({ preventScroll: true })
    }
  } catch (failure) {
    if (!current.signal.aborted) strategyError.value = failure.message
  } finally {
    if (strategyController === current) {
      display.cancel()
      strategyRunning.value = false
    }
  }
}

function citationSource(id) {
  return strategy.value?.sources.find(item => item.id === id)
}

watch(() => auth.user?.id, () => {
  display.cancel()
  strategyController?.abort()
  strategy.value = null
  strategyRunning.value = false
  consent.value = false
})

watch([year, scope], () => {
  comparisonController?.abort()
  strategyController?.abort()
  display.cancel()
  loading.value = false
  strategyRunning.value = false
  result.value = null
  strategy.value = null
  strategyError.value = ''
  consent.value = false
  chat.value = null
})

async function ask(change) {
  chat.value = { ...change, years: [change.fiscal_year] }
  await nextTick()
  chatHeading.value?.focus()
}
</script>

<template>
  <div class="compare-page" :class="{ embedded }">
    <header class="intro">
      <component :is="embedded ? 'h2' : 'h1'">DART 기업 비교</component>
      <p>내 기업과 비교할 기업을 각각 검색하고, 같은 사업연도의 공시와 실적을 비교해 보세요.</p>
    </header>

    <div class="company-grid">
      <section class="picker-card" aria-labelledby="primary-company-title">
        <component :is="embedded ? 'h3' : 'h2'" id="primary-company-title">내 DART 기업</component>
        <p v-if="!auth.ready || loadingTarget" role="status">등록한 기업을 불러오고 있어요.</p>
        <p v-if="targetError" role="status">{{ targetError }}</p>
        <div v-if="company" class="selection">
          <strong>{{ company.name }}</strong><span>{{ company.stock_code || company.corp_code }}</span>
          <button type="button" class="quiet-button" :disabled="strategyRunning" @click="choose('company', null)">변경</button>
        </div>
        <p v-else-if="auth.ready && auth.user && !loadingTarget && !targetError" class="notice">
          <a href="/mypage">마이페이지</a>에서 내 기업을 등록하면 기본으로 불러와요.
        </p>
        <DartCompanySearch input-id="dart-primary-search" label="내 기업 검색"
          action-label="내 기업으로 선택" reports-only :disabled="!auth.ready || loadingTarget || strategyRunning" :selected-id="company?.id" :excluded-id="peer?.id" @select="choose('company', $event)" />
      </section>
      <section class="picker-card" aria-labelledby="peer-company-title">
        <component :is="embedded ? 'h3' : 'h2'" id="peer-company-title">비교할 DART 기업</component>
        <div v-if="peer" class="selection">
          <strong>{{ peer.name }}</strong><span>{{ peer.stock_code || peer.corp_code }}</span>
          <button type="button" class="quiet-button" :disabled="strategyRunning" @click="choose('peer', null)">변경</button>
        </div>
        <DartCompanySearch input-id="dart-peer-search" label="비교할 기업 검색"
          action-label="비교 기업으로 선택" :disabled="strategyRunning" :selected-id="peer?.id" :excluded-id="company?.id" @select="choose('peer', $event)" />
      </section>
    </div>

    <form class="controls" @submit.prevent="compare">
      <label>사업연도
        <select v-model="year" :disabled="loading || strategyRunning">
          <option value="">가장 최근 공통 연도</option>
          <option v-for="option in availableYears" :key="option" :value="String(option)">
            {{ option }}년{{ result && !result.shared_years.includes(option) ? ' · 한쪽 공시만 있음' : '' }}
          </option>
        </select>
      </label>
      <label>회계 범위
        <select v-model="scope" :disabled="loading || strategyRunning">
          <option value="">공통 범위 · 연결 우선</option>
          <option value="CFS">연결</option>
          <option value="OFS">별도</option>
        </select>
      </label>
      <button type="submit" :disabled="!canCompare || loading || strategyRunning">{{ loading ? '비교 중…' : '두 기업 비교' }}</button>
    </form>
    <p v-if="!canCompare && !duplicate" class="notice">내 기업과 비교할 기업을 선택하면 공시 비교를 시작할 수 있어요.</p>
    <p v-if="duplicate" class="notice" role="alert">비교할 다른 기업을 골라 주세요.</p>
    <p v-if="error" class="notice" role="alert">{{ error }}</p>
    <div v-if="loading" class="comparison-pending" role="status"><span class="pending-dot" aria-hidden="true"></span>두 기업의 공시와 같은 기간의 실적을 확인하고 있어요.</div>

    <template v-if="result && !loading">
      <section class="result-card" aria-labelledby="comparison-title">
        <div class="result-heading">
          <div><h2 id="comparison-title" ref="comparisonHeading" tabindex="-1">{{ result.company.name }}와 {{ result.peer.name }} 비교</h2>
            <p>{{ result.fiscal_year ? `${result.fiscal_year}년 연간 공시` : '공통 사업연도 자료 없음' }} · {{ result.as_of }} 기준</p></div>
        </div>
        <p v-if="!result.fiscal_year" class="notice">두 기업에 공통으로 수집된 연도가 없어요. 사업연도를 직접 고르면 보유한 기업의 자료를 볼 수 있어요.</p>
        <div class="pair-summary">
          <span>{{ result.industry_status === 'code_match' ? 'DART 업종코드 일치' : result.industry_status === 'code_differs' ? 'DART 업종코드 다름' : '업종코드 비교 자료 없음' }}</span>
          <span v-if="result.business_similarity.status === 'ready'">사업 구조 유사도 {{ rate.format(result.business_similarity.score) }} · 코사인</span>
          <span v-else>승인된 사업 구조 자료 부족</span>
        </div>
        <div class="table-scroll">
          <table>
            <caption>연간 재무 비교</caption>
            <thead><tr><th scope="col">항목</th>
              <th scope="col">{{ result.company.name }}<small>{{ scopeName(result.company.financial_metrics) }}</small></th>
              <th scope="col">{{ result.peer.name }}<small>{{ scopeName(result.peer.financial_metrics) }}</small></th>
              <th scope="col">차이<small>내 기업 − 비교 기업</small></th></tr></thead>
            <tbody>
              <tr v-for="row in rows" :key="row.key">
                <th scope="row">{{ row.label }}</th>
                <td>{{ metric(result.company.financial_metrics?.[row.key], row.percent, result.company.financial_metrics?.currency) }}</td>
                <td>{{ metric(result.peer.financial_metrics?.[row.key], row.percent, result.peer.financial_metrics?.currency) }}</td>
                <td>{{ metric(result.financial_comparison.deltas?.[row.key], row.percent, result.company.financial_metrics?.currency, true) }}</td>
              </tr>
              <tr><th scope="row">출처</th>
                <td><a v-if="result.company.financial_metrics" :href="result.company.financial_metrics.source.url" target="_blank" rel="noopener noreferrer">DART 재무제표</a></td>
                <td><a v-if="result.peer.financial_metrics" :href="result.peer.financial_metrics.source.url" target="_blank" rel="noopener noreferrer">DART 재무제표</a></td><td></td></tr>
            </tbody>
          </table>
        </div>
        <p v-if="differenceNotes[result.financial_comparison.status]" class="notice">{{ differenceNotes[result.financial_comparison.status] }}</p>
      </section>
      <section class="result-card strategy-card" aria-labelledby="pair-strategy-title" :aria-busy="strategyRunning">
        <header class="strategy-heading"><div>
        <h2 id="pair-strategy-title" ref="strategyHeading" tabindex="-1">우리 기업을 위한 AI 전략 추천</h2>
        <p>선택한 두 기업의 공시와 실적을 근거로 신사업 검토 후보와 기존 사업 개선 과제를 제안합니다.</p>
        </div><span v-if="strategy" class="completed-state" role="status">분석 완료</span></header>
        <p v-if="!auth.user"><a href="/login">로그인</a> 후 AI 전략 추천을 이용할 수 있어요.</p>
        <template v-else>
          <div v-if="!strategyRunning && !strategy" class="strategy-start">
          <label class="consent-line"><input v-model="consent" type="checkbox" /> 두 기업의 공개 공시 발췌와 재무 자료를 SSAFY GMS에 전송하는 데 동의합니다.</label>
          <button type="button" :disabled="!consent || !result.company.report || !result.peer.report" @click="recommend">AI 전략 추천 받기</button>
          </div>
          <AnalysisLoading v-if="strategyRunning" message="선택한 두 기업의 공시로 전략을 검토하고 있어요" />
          <p v-if="!result.company.report || !result.peer.report" class="notice">두 기업의 동일 연도 공시를 준비하면 분석을 실행할 수 있어요.</p>
          <p v-if="strategyError" role="alert" class="strategy-error">{{ strategyError }} 실행 결과를 확인한 후 다시 요청해 주세요.</p>
          <div v-if="strategy" ref="strategyResults" tabindex="-1" class="strategy-results">
            <p class="analysis-scope">{{ result.company.name }} · 비교 기업 {{ result.peer.name }} · {{ strategy.fiscal_year }}년 공시 기준</p>
            <div class="strategy-groups">
            <section v-for="group in [{ key: 'new_business_opportunities', label: '신사업 검토 후보' }, { key: 'existing_business_improvements', label: '기존 사업 개선 과제' }]" :key="group.key">
              <h3>{{ group.label }}</h3>
              <p v-if="!strategy[group.key].length">공시 근거가 부족해 판단을 보류했어요.</p>
              <article v-for="(item, index) in strategy[group.key]" :key="index" class="strategy-item">
                <h4>{{ item.title }}</h4><p>{{ item.rationale }}</p>
                <p v-for="risk in item.risks" :key="risk">위험 요인 · {{ risk }}</p>
                <p v-for="step in item.next_steps" :key="step">확인할 사항 · {{ step }}</p>
                <blockquote v-for="(proof, i) in item.citations" :key="i">
                  {{ proof.quote }} <a :href="citationSource(proof.source_id)?.url" target="_blank" rel="noopener noreferrer">{{ citationSource(proof.source_id)?.company }} 공시</a>
                </blockquote>
              </article>
            </section>
            </div>
            <p v-for="missing in strategy.missing_data" :key="missing" class="notice">자료 한계 · {{ missing }}</p>
          </div>
        </template>
      </section>
      <section class="evidence-section" aria-labelledby="comparison-evidence-title">
        <h2 id="comparison-evidence-title">사업과 공시 근거</h2>
        <div class="company-grid">
          <DartComparisonEvidence :company="result.company" @ask="ask" />
          <DartComparisonEvidence :company="result.peer" @ask="ask" />
        </div>
      </section>
      <section v-if="chat" class="result-card" aria-labelledby="comparison-chat-title">
        <h2 id="comparison-chat-title" ref="chatHeading" tabindex="-1">{{ chat.title }} 공시 질의</h2>
        <EvidenceChat v-if="auth.user" :candidate="chat" :as-of="result.as_of" :data-version="String(chat.observation_id)" />
        <p v-else><a href="/login">로그인</a>하면 이 사례의 공시 근거에 질문할 수 있어요.</p>
      </section>
    </template>
  </div>
</template>

<style scoped>
.compare-page { max-width: 1160px; margin: 0 auto; padding: clamp(20px, 4vw, 48px) clamp(14px, 4vw, 32px) 64px; }
.compare-page.embedded { padding: 12px 0; }
.intro h1 { margin: 0; font-size: clamp(1.9rem, 5vw, 2.7rem); }
.intro h2 { margin: 0; font-size: clamp(1.45rem, 3vw, 1.85rem); }
.picker-card :is(h2, h3) { margin: 0 0 14px; font-size: 1.25rem; }
.intro p, .result-heading p { color: #475569; margin: 8px 0 0; }
.company-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.intro + .company-grid { margin-top: 22px; }
.picker-card, .result-card { background: #fff; border: 1px solid #dbe4ef; border-radius: 12px; padding: clamp(14px, 3vw, 24px); min-width: 0; }
h2 { margin: 0 0 12px; font-size: clamp(1.15rem, 3vw, 1.45rem); }
.selection { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 8px 10px; margin-bottom: 12px; border-radius: 7px; background: #f1f5f9; }
.selection span { color: #475569; }
.quiet-button { margin-left: auto; background: white; color: #223c64; border: 1px solid #c3d1e3; padding: 4px 8px; min-height: 36px; }
.controls { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 10px; padding: 16px 0; }
.controls label { display: grid; gap: 5px; font-size: 0.875rem; font-weight: 600; }
select, button { min-height: 44px; border-radius: 6px; padding: 7px 12px; font: inherit; }
select { border: 1px solid #c3d1e3; background: white; color: #142846; }
button { border: 1px solid transparent; background: #0b1f46; color: white; cursor: pointer; }
button:disabled { opacity: 0.55; cursor: default; }
.result-card, .evidence-section { margin-top: 16px; }
.pair-summary { display: flex; flex-wrap: wrap; gap: 6px 16px; color: #3b5877; margin: 12px 0; font-size: 0.9rem; }
.table-scroll { overflow-x: auto; }
table { width: 100%; min-width: 440px; border-collapse: collapse; font-size: 0.9rem; font-variant-numeric: tabular-nums; }
caption { text-align: left; margin: 8px 0; font-weight: 700; }
th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid #e2e8f0; }
thead { background: #f1f5f9; }
th small { display: block; color: #52657c; margin-top: 4px; font-weight: 500; }
a { color: #17487d; }
.notice { color: #475569; font-size: 0.9rem; }
.picker-card { border-top: 3px solid #4a76ad; box-shadow: 0 4px 16px #13284606; }
.picker-card:nth-child(2) { border-top-color: #40a6a7; }
.selection { min-height: 50px; background: #edf4fc; border: 1px solid #d5e4f4; }
.picker-card:nth-child(2) .selection { background: #edf8f7; border-color: #cce8e5; }
.controls { margin: 16px 0; padding: 16px; background: #eef3f9; border-radius: 10px; }
.controls > button { margin-left: auto; min-width: 160px; }
.strategy-card { border-color: #b8cfe6; background: linear-gradient(150deg, #f4f8ff, white 65%); }
.strategy-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.strategy-heading p { margin: 0 0 18px; color: #475569; line-height: 1.7; }
.strategy-start { display: grid; justify-items: start; gap: 16px; padding-top: 12px; border-top: 1px solid #dbe4ef; }
.strategy-start > button { padding-inline: 26px; }
.consent-line { display: flex; gap: 9px; align-items: flex-start; line-height: 1.7; font-size: 0.9rem; }
.consent-line input { width: 18px; height: 18px; flex-shrink: 0; margin-top: 4px; accent-color: #194a83; }
.completed-state { flex-shrink: 0; background: #e6f5ed; color: #17603d; padding: 6px 10px; border-radius: 6px; font-size: 0.85rem; font-weight: 600; }
.strategy-error { padding: 12px 16px; background: #fff1ef; border: 1px solid #f5d2cc; color: #8f3023; border-radius: 8px; }
.analysis-scope { color: #506981; font-size: 0.85rem; }
.strategy-groups { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
.strategy-groups > section { min-width: 0; padding: 16px; border: 1px solid #dce5ef; border-radius: 10px; background: white; }
.strategy-groups h3 { margin: 0 0 12px; font-size: 1.05rem; color: #214f80; }
.strategy-groups h4 { margin: 0 0 10px; font-size: 1rem; }
.strategy-groups p { line-height: 1.75; }
.comparison-pending { display: flex; align-items: center; gap: 12px; padding: 24px; border-radius: 12px; border: 1px solid #dbe4ef; background: white; color: #42617e; }
.pending-dot { width: 10px; height: 10px; flex-shrink: 0; border-radius: 50%; background: #437caf; animation: comparison-pulse 1.1s ease-in-out infinite alternate; }
@keyframes comparison-pulse { to { opacity: 0.3; } }
@media(prefers-reduced-motion:reduce) { .pending-dot { animation: none; } }
@media(max-width:680px) { .strategy-groups { grid-template-columns: 1fr; }.controls > button { width: 100%; margin-left: 0; }.strategy-heading { flex-wrap: wrap; } }
.strategy-item { padding-block: 10px; border-top: 1px solid #dbe4ef; }
.strategy-item blockquote { margin: 10px 0; padding: 10px; background: #f1f5f9; overflow-wrap: anywhere; }
#comparison-chat-title { scroll-margin-top: 104px; }
@media (max-width: 680px) { .company-grid { grid-template-columns: 1fr; } }
</style>
