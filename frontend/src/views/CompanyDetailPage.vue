<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { apiRequest } from '../api'
import { auth, accountRequest } from '../auth'
import MemberAnalysisPanel from '../components/MemberAnalysisPanel.vue'
import CompanyRecommendations from '../components/CompanyRecommendations.vue'
import CompanyRevenue from '../components/CompanyRevenue.vue'
import CompanyPerformance from '../components/CompanyPerformance.vue'
import CompanyComparePage from './CompanyComparePage.vue'
import CompanyResearchEvidence from '../components/CompanyResearchEvidence.vue'
import RagChatPanel from '../components/RagChatPanel.vue'
import { reportParagraphs } from '../utils/reportParagraphs'

const props = defineProps({
  companyId: { type: Number, required: true },
})

const company = ref(null)
const companyMark = computed(() => {
  const name = company.value?.name.replace(/^\s*(?:\(주\)|㈜|주식회사)\s*/, '').trim() || ''
  return Array.from(name.match(/[\p{L}\p{N}]/gu) || []).slice(0, 2).join('').toUpperCase() || '▥'
})
const analysisTabs = [
  { id: 'performance', label: '사업 실적' },
  { id: 'revenue', label: '매출 구조' },
  { id: 'research', label: '특허·산업 근거' },
  { id: 'comparison', label: '우리 회사와 비교' },
]
const activeTab = ref('performance')

function navigateTabs(event, index) {
  const last = analysisTabs.length - 1
  const destinations = {
    ArrowLeft: index === 0 ? last : index - 1,
    ArrowRight: index === last ? 0 : index + 1,
    Home: 0,
    End: last,
  }
  const destination = destinations[event.key]
  if (typeof destination !== 'number') return
  event.preventDefault()
  const id = analysisTabs[destination].id
  activeTab.value = id
  document.getElementById(`report-tab-${id}`)?.focus({ preventScroll: true })
}
const reports = ref([])
const years = computed(() => [...new Set(reports.value.map((report) => report.fiscal_year))].sort((a, b) => b - a))
const year = ref(Number(new URLSearchParams(window.location.search).get('year')) || null)
const loading = ref(false)
const error = ref('')
const memberProfile = ref(null)
const profileLoading = ref(false)
const profileError = ref('')
const recommendationRefresh = ref(0)
const chatCaseId = ref(null)
function openCaseChat(caseId) {
  chatCaseId.value = caseId
  document.getElementById('rag-chat')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
const report = computed(() => reports.value.find((item) => item.fiscal_year === year.value))
const overviewParagraphs = computed(() => reportParagraphs(report.value?.business_overview?.text))
const statusLabels = { ready: '공개 분석 준비 완료', review_required: 'AI 분석 검토 대기', data_pending: '분석 준비 중', no_reports: '보고서 미수집' }
const filedDate = computed(() => report.value ? new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul' }).format(new Date(report.value.filed_at)) : '')
const homepage = computed(() => {
  try {
    const url = new URL(company.value?.profile.hmpg_url)
    return ['http:', 'https:'].includes(url.protocol) ? url.href : null
  } catch { return null }
})
const established = computed(() => {
  const value = company.value?.profile.est_dt || ''
  return /^\d{8}$/.test(value) ? `${value.slice(0, 4)}-${value.slice(4, 6)}-${value.slice(6, 8)}` : value
})
let controller = null
let sequence = 0
let memberSequence = 0

async function loadMemberProfile() {
  const owner = auth.user?.id
  const current = ++memberSequence
  memberProfile.value = null
  profileError.value = ''
  if (!owner) { profileLoading.value = false; return }
  profileLoading.value = true
  try {
    const data = await accountRequest('me/company')
    if (owner === auth.user?.id && current === memberSequence) memberProfile.value = data.company_profile
  } catch (failure) {
    if (owner === auth.user?.id && current === memberSequence) profileError.value = failure.message
  } finally {
    if (current === memberSequence) profileLoading.value = false
  }
}

async function loadCompany() {
  controller?.abort()
  controller = new AbortController()
  const current = ++sequence
  loading.value = true
  error.value = ''
  try {
    const [detail, collection] = await Promise.all([
      apiRequest(`/api/companies/${props.companyId}/`, { signal: controller.signal }),
      apiRequest(`/api/companies/${props.companyId}/reports/?page_size=50`, { signal: controller.signal }),
    ])
    if (current !== sequence) return
    company.value = detail
    reports.value = collection.results
    if (!year.value) year.value = years.value[0] || null
    document.title = `${detail.name} 기업 상세 | Industry Radar`
  } catch (failure) {
    if (failure.name === 'AbortError' || current !== sequence) return
    error.value = failure.status === 404 ? '기업을 찾을 수 없습니다. 검색에서 다시 확인해 주세요.' : failure.message
  } finally {
    if (current === sequence) loading.value = false
  }
}

watch(() => props.companyId, () => {
  activeTab.value = 'performance'
  loadCompany()
}, { immediate: true })
watch(() => auth.user?.id, loadMemberProfile, { immediate: true })
watch(year, (value) => {
  const params = new URLSearchParams(window.location.search)
  if (value) params.set('year', value)
  window.history.replaceState(null, '', `${window.location.pathname}?${params}`)
})
onBeforeUnmount(() => { controller?.abort(); ++memberSequence })
</script>

<template>
  <div class="detail-page">
    <nav class="breadcrumbs" aria-label="현재 위치">
      <a href="/companies">기업 검색</a>
      <span aria-hidden="true">/</span>
      <span aria-current="page">{{ company?.name ?? '기업 상세' }}</span>
    </nav>

    <p v-if="loading" role="status" class="panel">기업과 보고서를 불러오고 있습니다.</p>
    <div v-else-if="error" role="alert" class="panel">{{ error }} <button @click="loadCompany">다시 시도</button></div>
    <template v-else-if="company">
      <section class="panel company-summary" aria-labelledby="company-title">
        <div>
          <div class="company-identity">
            <span class="company-mark" aria-hidden="true">{{ companyMark }}</span>
            <div>
              <p class="sample-label">OpenDART 기업 정보 · {{ statusLabels[company.analysis_status] }}</p>
              <h1 id="company-title">{{ company.name }} <span>{{ company.stock_code || company.corp_code }}</span></h1>
            </div>
          </div>
          <dl>
            <div><dt>산업 분류</dt><dd>{{ company.industry_category || (company.industry_code ? `업종 코드 ${company.industry_code}` : '미확인') }}</dd></div>
            <div><dt>공개 분석 연도</dt><dd>{{ company.available_years.length ? `${company.available_years.join(', ')}년` : '공개 승인된 분석 없음' }}</dd></div>
            <div><dt>수집 보고서</dt><dd>{{ company.collected_years.length ? `${company.collected_years.join(', ')}년` : '미수집' }}</dd></div>
            <div><dt>영문명</dt><dd>{{ company.profile.corp_name_eng || '미확인' }}</dd></div>
            <div><dt>대표자</dt><dd>{{ company.profile.ceo_nm || '미확인' }}</dd></div>
            <div><dt>설립일</dt><dd>{{ established || '미확인' }}</dd></div>
            <div><dt>홈페이지</dt><dd><a v-if="homepage" :href="homepage" target="_blank" rel="noopener noreferrer">{{ homepage }}</a><span v-else>미확인</span></dd></div>
          </dl>
          <p class="description">기본정보는 최근 기업개황 조회값입니다. 아래 사업개요는 선택한 보고서 연도를 기준으로 표시합니다.</p>
        </div>
        <label class="year-picker">
          사업개요 조회 연도
          <select v-model="year" :disabled="!years.length">
            <option v-if="!years.length" :value="null">보고서 없음</option>
            <option v-if="year && !years.includes(year)" :value="year">{{ year }}년 (미확보)</option>
            <option v-for="item in years" :key="item" :value="item">{{ item }}년</option>
          </select>
        </label>
      </section>

      <section class="panel report-panel" aria-labelledby="overview-title">
        <h2 id="overview-title">사업 개요</h2>
        <div v-if="report" class="report-meta">
          <span>{{ report.report_name }} · {{ filedDate }} 공시</span>
          <a :href="report.source_url" target="_blank" rel="noopener noreferrer">DART 원문 <span aria-hidden="true">↗</span></a>
        </div>
        <template v-if="report?.business_overview">
          <p v-if="overviewParagraphs.length" class="business-overview overview-preview">{{ overviewParagraphs[0].text }}</p>
          <details>
            <summary>사업 개요 원문 발췌</summary>
          <p class="overview-path">{{ report.business_overview.section_path.join(' → ') }}</p>
          <div class="overview-sections">
            <section v-for="(paragraph, index) in overviewParagraphs" :key="index" class="overview-section">
              <h3>{{ paragraph.heading }}</h3>
              <p class="business-overview">{{ paragraph.text }}</p>
            </section>
          </div>
          <p v-if="report.business_overview.truncated" class="description">긴 문단의 앞부분을 표시했습니다.</p>
          <a :href="report.business_overview.source_url" target="_blank" rel="noopener noreferrer">출처: {{ report.fiscal_year }}년 사업보고서</a>
          </details>
        </template>
        <p v-else class="description">선택한 연도에 표시할 수 있는 원문 사업개요가 아직 준비되지 않았습니다.</p>
      </section>

      <div class="evidence-navigation" role="tablist" aria-label="기업 분석">
        <button v-for="(tab, index) in analysisTabs" :id="`report-tab-${tab.id}`" :key="tab.id" type="button" role="tab"
          :aria-selected="activeTab === tab.id" :aria-controls="`report-panel-${tab.id}`"
          :tabindex="activeTab === tab.id ? 0 : -1" @click="activeTab = tab.id" @keydown="navigateTabs($event, index)">
          {{ tab.label }}
        </button>
      </div>

      <div v-show="activeTab === 'performance'" id="report-panel-performance" role="tabpanel" aria-labelledby="report-tab-performance" tabindex="0">
        <CompanyPerformance :company-id="companyId" :year="report?.fiscal_year ?? null" />
      </div>
      <div v-show="activeTab === 'revenue'" id="report-panel-revenue" role="tabpanel" aria-labelledby="report-tab-revenue" tabindex="0">
        <CompanyRevenue :company-id="companyId" :report-url="report?.source_url || ''" :report-year="report?.fiscal_year" />
      </div>
      <div v-show="activeTab === 'research'" id="report-panel-research" role="tabpanel" aria-labelledby="report-tab-research" tabindex="0">
        <CompanyResearchEvidence :company-id="companyId" />
      </div>
      <section v-show="activeTab === 'comparison'" id="report-panel-comparison" class="comparison-section" role="tabpanel" aria-labelledby="report-tab-comparison" tabindex="0">
        <CompanyComparePage :key="companyId" :initial-peer-id="companyId" embedded />
        <details class="panel member-context">
          <summary>직접 입력한 회사 정보로 AI 추천 받기</summary>
          <h3 id="member-context-title">비교 기준이 되는 우리 회사</h3>
          <p v-if="!auth.ready" role="status">로그인 상태를 확인하고 있습니다.</p>
          <p v-else-if="!auth.user"><a href="/login">로그인</a>하고 회사 정보를 입력하면 이 화면에서 회사 특징을 분석할 수 있습니다.</p>
          <p v-else-if="profileLoading" role="status">저장한 회사 정보를 불러오고 있습니다.</p>
          <p v-else-if="profileError" role="alert">{{ profileError }} <button @click="loadMemberProfile">다시 확인</button></p>
          <template v-else-if="memberProfile">
            <h4>{{ memberProfile.company_name }}</h4>
            <p>{{ memberProfile.business_description }}</p>
            <p class="description">관심 분야: {{ memberProfile.interests || '미입력' }}</p>
            <a href="/mypage">회사 정보 수정하기</a>
            <MemberAnalysisPanel :profile-version="memberProfile" :profile-loading="profileLoading" @updated="recommendationRefresh++" />
          </template>
          <p v-else>맞춤 분석에 사용할 회사 정보가 없습니다. <a href="/mypage">회사 정보 입력하기</a></p>
        <CompanyRecommendations :company-id="companyId" :refresh-key="recommendationRefresh" @ask-case="openCaseChat" />
        </details>
        <RagChatPanel :company-id="companyId" :initial-case-id="chatCaseId" />
      </section>
    </template>

    <section v-else class="panel" aria-labelledby="missing-title">
      <h1 id="missing-title">기업을 찾을 수 없어요</h1>
      <p class="description">기업 검색에서 기업명이나 종목코드를 다시 검색해 주세요.</p>
    </section>
  </div>
</template>

<style scoped>
.evidence-navigation { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin: 20px 0; }
.evidence-navigation button { min-height: 44px; padding: 10px; border: 1px solid #dce5f0; border-radius: 10px; background: white; color: #254d85; font: inherit; font-size: 14px; font-weight: 700; cursor: pointer; }
.evidence-navigation button:hover { border-color: #9fb9df; background: #edf4ff; }
.evidence-navigation button[aria-selected="true"] { border-color: #153b70; background: #153b70; color: white; box-shadow: 0 2px 5px #153b7026; }
.evidence-navigation button:focus-visible { outline: 2px solid #315d91; outline-offset: 3px; }
[role="tabpanel"] { min-block-size: calc(100dvh - 44px); display: flow-root; }
.report-meta { display: flex; flex-wrap: wrap; gap: 8px 20px; margin-top: 12px; color: #475569; }
.report-panel summary { cursor: pointer; font-weight: 600; }
.overview-preview { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; }
.comparison-section { margin-top: 24px; }
.member-context h3 { margin-top: 0; font-size: 18px; }
.member-context h4 { margin-bottom: 0; font-size: 16px; }
:deep(h2[id]) { scroll-margin-top: calc(var(--header-height, 64px) + 16px); }
.report-panel { margin-top: 20px; }
.business-overview { line-height: 1.9; white-space: pre-wrap; overflow-wrap: anywhere; }
.overview-path { margin: 18px 0; padding-block: 10px; border-bottom: 1px solid #edf1f6; color: #64748b; font-size: 12px; line-height: 1.7; overflow-wrap: anywhere; }
.overview-sections { display: grid; gap: 22px; max-width: 960px; }
.overview-section + .overview-section { padding-top: 22px; border-top: 1px solid #edf1f6; }
.overview-section h3 { display: flex; align-items: center; gap: 10px; margin: 0; font-size: 16px; line-height: 1.6; }
.overview-section .business-overview { margin: 10px 0 0; }
dd { overflow-wrap: anywhere; }
.detail-page {
  width: min(1280px, calc(100% - 2 * clamp(16px, 5.55vw, 80px)));
  margin-inline: auto;
  padding-block: 26px 64px;
  color: #101c35;
}

.breadcrumbs {
  display: flex;
  gap: 10px;
  margin-bottom: 22px;
  color: #64748b;
  font-size: 14px;
}

.breadcrumbs a {
  color: #2563eb;
}

.panel {
  min-width: 0;
  padding: clamp(18px, 2.6vw, 32px);
  border: 1px solid #e2e8f0;
  border-radius: 9px;
  background: #fff;
}

.company-summary {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: end;
  gap: 18px;
}
.company-identity { display: flex; align-items: center; gap: clamp(10px, 2vw, 16px); }
.company-identity > div { min-width: 0; }
.company-mark { display: grid; flex: 0 0 clamp(46px, 7vw, 64px); aspect-ratio: 1; place-items: center; border: 1px solid #d7e3f1; border-radius: 14px; background: #eff5fc; color: #183d6e; font-size: clamp(1rem, 3vw, 1.375rem); font-weight: 750; }

.sample-label,
.description {
  color: #64748b;
}

.sample-label {
  margin: 0 0 8px;
  font-size: 13px;
}

h1,
h2 {
  margin: 0;
}

h1 {
  font-size: clamp(26px, 4vw, 38px);
}

h1 span {
  white-space: nowrap;
  color: #64748b;
  font-size: 0.55em;
  font-weight: 500;
}

h2 {
  font-size: 20px;
}

dl {
  display: grid;
  gap: 8px;
  margin: 18px 0 0;
}

dl div {
  display: grid;
  grid-template-columns: 7em minmax(0, 1fr);
  gap: 8px;
}

dt {
  color: #64748b;
}

dd {
  margin: 0;
}

.year-picker {
  display: grid;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
}

select,
button {
  min-height: 44px;
  padding-inline: 12px;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  background: #fff;
  color: inherit;
  font: inherit;
}

.analysis-nav {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-block: 18px;
}

button {
  cursor: pointer;
  font-weight: 600;
}

button[aria-pressed='true'] {
  border-color: #2563eb;
  background: #2563eb;
  color: #fff;
}

:focus-visible {
  outline: 2px solid #2563eb;
  outline-offset: 3px;
}

.analysis-layout {
  display: grid;
  grid-template-columns: minmax(0, 2.4fr) minmax(0, 1fr);
  align-items: start;
  gap: 20px;
}

.description,
.empty {
  line-height: 1.6;
}

.empty {
  margin: 20px 0 0;
  padding: 16px;
  border-radius: 6px;
  background: #f4f7fb;
}

.timeline {
  margin: 20px 0 0;
  padding: 0;
  list-style: none;
}

.timeline li {
  display: grid;
  grid-template-columns: minmax(4em, auto) minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  padding-block: 14px;
  border-top: 1px solid #e2e8f0;
}

.event-year {
  font-weight: 700;
}

.stage {
  padding: 4px 10px;
  border-radius: 4px;
  background: #eaf2ff;
  color: #0b1f46;
  font-size: 13px;
}

@media (max-width: 760px) {
  .evidence-navigation { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .analysis-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 540px) {
  .analysis-nav {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
