<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { apiRequest } from '../api'
import { exploreTopics } from '../data/exploreTopics'

const initial = new URLSearchParams(window.location.search)
const search = ref(initial.get('q') || '')
const submittedQuery = ref(search.value.trim())
const industry = ref(initial.get('industry') || '')
const industryGroup = ref(initial.get('industry_group') || '')
const year = ref(initial.get('year') || '')
const hasReports = ref(['true', '1'].includes(initial.get('has_reports')))
const ordering = ref(initial.get('ordering') || 'reports_first')
const industries = ref([])
const summary = ref(null)
const years = ref([])
const companies = ref([])
const total = ref(0)
const page = ref(Number(initial.get('page')) || 1)
const loading = ref(false)
const error = ref('')
const suggestionQuery = ref('')
const suggestionOpen = ref(false)
const suggestions = ref([])
const activeSuggestion = ref(-1)
const showSuggestions = computed(() => suggestionOpen.value && suggestions.value.length > 0)
const statusLabels = { ready: '분석 준비 완료', review_required: '분석 검토 중', data_pending: '분석 준비 중', no_reports: '보고서 미수집' }
let controller = null
let sequence = 0
let revealResults = false

async function loadCompanies(nextPage = 1) {
  controller?.abort()
  controller = new AbortController()
  const current = ++sequence
  const params = new URLSearchParams({ page: nextPage, page_size: 20 })
  if (submittedQuery.value) params.set('q', submittedQuery.value)
  if (industry.value) params.set('industry', industry.value)
  if (industryGroup.value) params.set('industry_group', industryGroup.value)
  if (year.value) params.set('year', year.value)
  if (hasReports.value) params.set('has_reports', 'true')
  if (ordering.value !== 'reports_first') params.set('ordering', ordering.value)
  const locationParams = new URLSearchParams(params)
  if (!submittedQuery.value) locationParams.set('browse', 'all')
  window.history.replaceState(null, '', `/companies?${locationParams}`)
  loading.value = true
  error.value = ''
  try {
    const data = await apiRequest(`/api/companies/?${params}`, { signal: controller.signal })
    if (current !== sequence) return
    companies.value = data.results
    total.value = data.count
    page.value = nextPage
    industries.value = data.filters?.industry_groups || []
    summary.value = data.filters?.summary || null
    years.value = data.filters?.years || []
    if (revealResults) {
      revealResults = false
      await nextTick()
      document.getElementById('results-title')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  } catch (failure) {
    if (failure.name === 'AbortError' || current !== sequence) return
    error.value = failure.message || '기업을 불러오지 못했습니다. 서버 연결을 확인해 주세요.'
    companies.value = []
    total.value = 0
  } finally {
    if (current === sequence) loading.value = false
  }
}

function clearResults() {
  search.value = ''
  submittedQuery.value = ''
  industry.value = ''
  industryGroup.value = ''
  year.value = ''
  hasReports.value = false
  ordering.value = 'reports_first'
  suggestionOpen.value = false
  loadCompanies()
}

function chooseIndustry(value) {
  search.value = ''
  submittedQuery.value = ''
  industry.value = ''
  industryGroup.value = value
  revealResults = true
  loadCompanies()
}

function submitSearch() {
  suggestionOpen.value = false
  submittedQuery.value = search.value.trim()
  industry.value = ''
  industryGroup.value = ''
  year.value = ''
  hasReports.value = false
  revealResults = true
  loadCompanies()
}

async function exploreCompany(query) {
  error.value = ''
  try {
    const params = new URLSearchParams({ q: query })
    const data = await apiRequest(`/api/companies/?${params}`)
    if (data.results?.length) {
      window.location.assign(`/companies/${data.results[0].id}`)
      return
    }
    search.value = query
    submitSearch()
  } catch (failure) {
    error.value = failure.message || '기업을 불러오지 못했어요.'
    revealResults = true
    await nextTick()
    document.getElementById('results-title')?.scrollIntoView({ block: 'start' })
  }
}

function updateSuggestionInput(event) {
  suggestionQuery.value = event.target.value
  suggestionOpen.value = true
}

function openSuggestions(event) {
  suggestionQuery.value = event.target.value
  suggestionOpen.value = true
}

function chooseSuggestion(company) {
  window.location.assign(`/companies/${company.id}`)
}

function handleSuggestionKeys(event) {
  if (event.isComposing || event.keyCode === 229) return
  if (event.key === 'Escape' && suggestionOpen.value) {
    event.preventDefault()
    suggestionOpen.value = false
  } else if (event.key === 'ArrowDown' && !suggestionOpen.value && suggestionQuery.value.trim()) {
    event.preventDefault()
    suggestionOpen.value = true
  } else if (showSuggestions.value && ['ArrowDown', 'ArrowUp'].includes(event.key)) {
    event.preventDefault()
    const last = suggestions.value.length - 1
    if (event.key === 'ArrowDown') {
      activeSuggestion.value = activeSuggestion.value === last ? 0 : activeSuggestion.value + 1
    } else {
      activeSuggestion.value = activeSuggestion.value <= 0 ? last : activeSuggestion.value - 1
    }
  } else if (event.key === 'Enter' && showSuggestions.value && activeSuggestion.value >= 0) {
    event.preventDefault()
    chooseSuggestion(suggestions.value[activeSuggestion.value])
  }
}

watch([suggestionQuery, suggestionOpen], ([query, open], _, onCleanup) => {
  suggestions.value = []
  activeSuggestion.value = -1
  if (!open || !query.trim()) return
  const request = new AbortController()
  const timer = setTimeout(async () => {
    try {
      const params = new URLSearchParams({ q: query.trim() })
      const result = await apiRequest(`/api/companies/suggestions/?${params}`, { signal: request.signal })
      if (!request.signal.aborted) suggestions.value = result.results
    } catch {
      // The regular search remains available when suggestions are unavailable.
    }
  }, 180)
  onCleanup(() => {
    clearTimeout(timer)
    request.abort()
  })
})

onMounted(() => loadCompanies(page.value))
onBeforeUnmount(() => controller?.abort())
</script>

<template>
  <div class="company-page">
    <section class="search-hero" aria-labelledby="search-title">
      <div class="content-width">
        <div class="page-heading">
          <div class="title-group">
            <p class="eyebrow">COMPANY SEARCH</p>
            <h1 id="search-title">기업 검색</h1>
          </div>
          <p>공시 기반으로 기업을 검색하고, 유사기업 분석과 신사업 인사이트를 확인하세요.</p>
        </div>
        <div class="search-with-suggestions">
        <form class="search-form" role="search" @submit.prevent="submitSearch">
          <span class="search-icon" aria-hidden="true"></span>
          <input
            v-model="search"
            type="search"
            aria-label="기업명 또는 종목코드"
            role="combobox"
            aria-autocomplete="list"
            aria-controls="company-suggestions"
            :aria-expanded="showSuggestions"
            :aria-activedescendant="showSuggestions && activeSuggestion >= 0 ? `company-suggestion-${activeSuggestion}` : undefined"
            autocomplete="off"
            placeholder="기업명, 초성 또는 종목코드를 입력하세요."
            maxlength="100"
            @input="updateSuggestionInput"
            @focus="openSuggestions"
            @blur="suggestionOpen = false"
            @keydown="handleSuggestionKeys"
          />
          <button type="submit">검색</button>
        </form>
        <ul v-show="showSuggestions" id="company-suggestions" class="company-suggestions" role="listbox" aria-label="추천 기업">
          <li v-for="(company, index) in suggestions" :id="`company-suggestion-${index}`" :key="company.id" role="option"
            :aria-selected="activeSuggestion === index" @mousedown.prevent @click="chooseSuggestion(company)">
            <strong>{{ company.name }}</strong>
            <span>{{ company.stock_code || company.corp_code }}</span>
          </li>
        </ul>
        </div>
        <details class="search-guide">
          <summary aria-controls="search-guide-description">검색 가이드</summary>
          <p id="search-guide-description" class="search-guide-description">기업명·한글 초성·종목코드·DART 고유번호로 검색하세요. 예: 삼성전자, ㅅㅅㅈㅈ, 005930</p>
        </details>
        <p class="public-guide">공개 기업 정보와 사업보고서는 로그인 없이 볼 수 있어요.</p>
      </div>
    </section>

    <section class="topic-explore content-width" aria-labelledby="topic-title">
      <h2 id="topic-title">산업별로 기업을 둘러보세요</h2>
      <p>관심 있는 분야의 기업에서 탐색을 시작해 보세요. 분야별 예시이며 시장 순위나 AI 추천은 아닙니다.</p>
      <div class="topic-grid">
        <article v-for="topic in exploreTopics" :key="topic.title" class="topic-card">
          <h3>{{ topic.title }}</h3><p>{{ topic.description }}</p>
          <div class="topic-companies"><button v-for="company in topic.companies" :key="company.query" type="button" @click="exploreCompany(company.query)">{{ company.label }} ↗</button></div>
        </article>
      </div>
    </section>
    <section class="industry-browse content-width" aria-labelledby="explore-title">
      <div class="explore-heading">
        <div><p class="explore-eyebrow">기업 이름을 몰라도 괜찮아요</p><h2 id="explore-title">업종별로 기업을 둘러보세요</h2>
          <p>보고서가 있는 기업부터 보여드려요. 관심 업종을 고르거나 전체 기업을 살펴보세요.</p></div>
        <p v-if="summary" class="catalog-summary">DART 기업 원장 <strong>{{ summary.total_companies.toLocaleString() }}</strong>개<br />보고서 보유 기업 <strong>{{ summary.report_companies.toLocaleString() }}</strong>개</p>
      </div>
      <div v-if="industries.length" class="industry-chips" role="group" aria-label="업종별 기업 탐색">
        <button type="button" :aria-pressed="!industryGroup && !industry" @click="chooseIndustry('')">전체 업종</button>
        <button v-for="item in industries.filter(item => item.value !== 'unknown')" :key="item.value" type="button"
          :aria-pressed="industryGroup === item.value" @click="chooseIndustry(item.value)">
          {{ item.label }} <span>{{ (hasReports ? item.report_count : item.count).toLocaleString() }}</span>
        </button>
      </div>
      <p class="industry-notice">DART에 기록된 업종 코드의 상위 분류 기준이며, 업종 정보가 없는 기업은 ‘분류 미확인’에서 볼 수 있어요.</p>
    </section>

    <section class="results content-width" aria-labelledby="results-title">
      <div class="results-heading">
        <div>
          <h2 id="results-title">{{ submittedQuery ? '검색 결과' : hasReports ? '보고서 보유 기업' : '전체 기업' }} <span role="status">({{ total.toLocaleString() }}건)</span></h2>
          <p class="sample-label">{{ ordering === 'reports_first' && !submittedQuery ? '보고서 보유 기업 → 종목코드가 있는 기업 순으로 표시합니다.' : '선택한 검색·정렬 조건의 결과입니다.' }} 보고서 확보와 AI 분석 승인은 구분합니다.</p>
          <p v-if="industry" class="sample-label">업종 코드 조건: {{ industry }}</p>
          <button type="button" class="back-to-topics" @click="clearResults">검색·필터 초기화</button>
        </div>
        <div class="result-filters">
          <select v-model="industryGroup" aria-label="산업 분류" @change="chooseIndustry(industryGroup)">
            <option value="">업종 전체</option>
            <option v-for="item in industries" :key="item.value" :value="item.value">{{ item.label }} ({{ (hasReports ? item.report_count : item.count).toLocaleString() }})</option>
          </select>
          <select v-model="year" aria-label="수집 보고서 사업연도" @change="loadCompanies()">
            <option value="">보고서 사업연도 전체</option>
            <option v-for="item in years" :key="item" :value="item">{{ item }}년</option>
          </select>
          <select v-model="ordering" aria-label="기업 정렬" @change="loadCompanies()">
            <option value="reports_first">보고서 보유 기업 우선</option>
            <option value="name">기업명순</option>
          </select>
          <label class="report-toggle"><input v-model="hasReports" type="checkbox" @change="loadCompanies()" />보고서 있는 기업만</label>
        </div>
      </div>
      <p v-if="loading" role="status" class="empty">기업을 검색하고 있습니다.</p>
      <div v-else-if="error" role="alert" class="empty">{{ error }} <button @click="loadCompanies(page)">다시 시도</button></div>
      <table v-else-if="companies.length" aria-labelledby="results-title">
        <thead>
          <tr>
            <th scope="col">기업명 (종목코드)</th>
            <th scope="col">산업 분류</th>
            <th scope="col">분석 상태·사업연도</th>
            <th scope="col" class="detail-column"><span class="sr-only">상세</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="company in companies" :key="company.id">
            <th scope="row">
              <a class="company-name" :href="`/companies/${company.id}`">
                <span class="company-icon" aria-hidden="true">▥</span>
                <span>{{ company.name }} <span class="stock-code">({{ company.stock_code || company.corp_code }})</span></span>
              </a>
            </th>
            <td>{{ company.industry_name || '분류 미확인' }}<small v-if="company.industry_code" class="industry-code">DART {{ company.industry_code }}</small></td>
            <td>
              {{ statusLabels[company.analysis_status] || '상태 확인 중' }}
              <div v-if="company.available_years.length">공개 분석: {{ company.available_years.join(', ') }}년</div>
              <div v-else-if="company.collected_years.length">수집 보고서: {{ company.collected_years.join(', ') }}년</div>
            </td>
            <td class="detail-column" aria-hidden="true">→</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="empty">검색 조건에 맞는 기업이 없어요.</p>
      <nav v-if="!loading && !error && total > 20" aria-label="검색 결과 페이지" class="pagination">
        <button :disabled="page <= 1" @click="loadCompanies(page - 1)">이전</button>
        <span>{{ page }} / {{ Math.ceil(total / 20) }}</span>
        <button :disabled="page * 20 >= total" @click="loadCompanies(page + 1)">다음</button>
      </nav>
    </section>
  </div>
</template>

<style scoped>
#results-title { scroll-margin-top: 90px; }
.topic-explore { padding-block: 12px 32px; }
.topic-explore > p, .topic-card p { color: #60718a; font-size: 13px; line-height: 1.8; }
.topic-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
.topic-card { min-width: 0; padding: 22px; border: 1px solid #e0e8f2; border-radius: 12px; background: #f8faff; }
.topic-card h3 { margin: 0 0 10px; font-size: 19px; }
.topic-companies { display: flex; flex-wrap: wrap; gap: 8px; }
.topic-companies button { min-height: 40px; padding: 8px 10px; border: 1px solid #dce6f2; border-radius: 6px; background: white; color: #315d91; font: inherit; font-size: 12px; cursor: pointer; }
@media (max-width: 900px) { .topic-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .topic-grid { grid-template-columns: minmax(0, 1fr); } }
.search-with-suggestions { position: relative; }
.company-suggestions { position: absolute; inset: calc(100% + 6px) 0 auto; z-index: 5; list-style: none; margin: 0; padding: 6px; border: 1px solid #c7d6e9; border-radius: 12px; background: white; color: #101c35; box-shadow: 0 12px 24px #0b1f462e; }
.company-suggestions li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 12px; min-height: 44px; box-sizing: border-box; border-radius: 7px; cursor: pointer; }
.company-suggestions li:hover, .company-suggestions li[aria-selected="true"] { background: #eaf2ff; color: #153b70; }
.company-suggestions span { color: #475569; font-size: .875rem; font-variant-numeric: tabular-nums; }
.pagination { display: flex; gap: 16px; align-items: center; justify-content: center; margin-top: 24px; }
.company-page {
  min-height: calc(100vh - var(--header-height));
  background: #fff;
  color: #101c35;
  font-family: Pretendard, Inter, 'Noto Sans KR', 'Malgun Gothic', sans-serif;
}

.content-width {
  width: min(1280px, calc(100% - 2 * clamp(16px, 5.55vw, 80px)));
  margin-inline: auto;
}

.search-hero {
  padding-block: clamp(40px, 6vw, 86px) 56px;
  background:
    linear-gradient(180deg, #0b1f46 0%, transparent 21%, transparent 62%, #fff 100%),
    #0b1f46 url('../assets/company-search-banner.png') right center / cover no-repeat;
  color: #fff;
}

.title-group {
  padding-inline-start: clamp(14px, 2vw, 26px);
  border-inline-start: 3px solid #38bdf8;
}

h1 {
  margin: 0;
  font-size: clamp(34px, 4.3vw, 48px);
  line-height: 1.2;
}

.page-heading p {
  margin: 16px 0 0;
  color: #e1edff;
  font-size: clamp(16px, 1.4vw, 18px);
  line-height: 1.6;
  text-shadow: 0 1px 4px #071a38;
  word-break: keep-all;
}

.page-heading .eyebrow {
  margin: 0 0 10px;
  font-size: 13px;
  letter-spacing: 0.2em;
}

.results {
  padding-block: 16px 64px;
}

h2 {
  margin: 0;
  font-size: 22px;
}

h2 span {
  font-weight: 400;
}

.search-form {
  display: flex;
  align-items: center;
  gap: clamp(10px, 2vw, 24px);
  margin-top: clamp(28px, 4vw, 60px);
  padding: 3px 3px 3px clamp(12px, 2vw, 26px);
  border: 1px solid #b8c5d8;
  border-radius: 10px;
  background: #fff;
}

.search-icon {
  position: relative;
  flex: none;
  width: 16px;
  height: 16px;
  border: 2px solid #394969;
  border-radius: 50%;
}

.search-icon::after {
  position: absolute;
  right: -6px;
  bottom: -3px;
  width: 8px;
  height: 2px;
  background: #394969;
  transform: rotate(45deg);
  content: '';
}

input {
  flex: 1;
  min-width: 0;
  min-height: 44px;
  padding-inline: 4px;
  border: 0;
  border-radius: 6px;
  color: #142846;
  font: inherit;
}

button {
  flex: none;
  min-height: 56px;
  padding-inline: clamp(14px, 4vw, 54px);
  border: 0;
  border-radius: 9px;
  background: #0b1f46;
  color: #fff;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}

button:disabled {
  cursor: default;
}

:focus-visible {
  outline: 2px solid #2563d9;
  outline-offset: 2px;
}

.search-guide {
  margin-top: 12px;
  color: #101c35;
  text-align: right;
}

.search-guide summary {
  width: fit-content;
  margin-inline-start: auto;
  cursor: pointer;
  font-size: 14px;
}

.search-hero .search-guide-description {
  margin: 8px 0 0;
  color: #101c35;
  font-size: 14px;
  text-align: right;
}

.public-guide { margin: 16px 0 0; color: #40577a; font-size: 13px; line-height: 1.7; }
.industry-browse { padding-block: 12px 30px; }
.industry-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.industry-chips button { min-height: 38px; padding: 8px 12px; border: 1px solid #d8e3f0; border-radius: 20px; background: #fff; color: #385c85; font: inherit; font-size: 13px; text-align: left; cursor: pointer; }
.industry-chips button[aria-pressed='true'] { border-color: #214f85; background: #214f85; color: white; }
.industry-chips button span { margin-left: 4px; font-size: 11px; opacity: .8; }
.industry-notice { color: #64748b; font-size: 12px; line-height: 1.7; }
.catalog-summary { flex-shrink: 0; padding: 12px 16px; border-radius: 9px; background: #f0f5fb; }
.report-toggle { display: inline-flex; align-items: center; gap: 8px; min-height: 40px; font-size: 13px; white-space: nowrap; }
.industry-code { display: block; margin-top: 5px; font-size: 11px; color: #7b8ba1; }
.result-filters { max-width: 100%; }
.result-filters select { max-width: min(100%, 280px); }
.explore-heading { display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; flex-wrap: wrap; margin-bottom: 26px; }
.explore-heading p { max-width: 680px; margin: 10px 0 0; color: #60718a; font-size: 14px; line-height: 1.8; word-break: keep-all; }
.explore-heading .explore-eyebrow { margin: 0 0 10px; color: #3d6da5; font-size: 12px; font-weight: 700; }
.back-to-topics { min-height: 40px; padding: 8px 12px; border: 1px solid #d5e1ef; border-radius: 7px; background: #fff; color: #315d91; font: inherit; font-size: 13px; cursor: pointer; }
.back-to-topics { margin-top: 12px; }
.back-to-topics:hover { border-color: #89acd5; background: #eef5ff; }
.industry-chips button:focus-visible, .back-to-topics:focus-visible { outline: 2px solid #315d91; outline-offset: 3px; }

.results-heading,
.result-filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.results-heading {
  justify-content: space-between;
  margin-bottom: 18px;
}

.result-filters select {
  box-sizing: border-box;
  max-width: 100%;
  min-height: 40px;
  padding-inline: 10px;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  background: #fff;
  color: inherit;
  font: inherit;
}

.sample-label {
  margin: 6px 0 0;
  color: #64748b;
  font-size: 14px;
}

table {
  width: 100%;
  border-collapse: collapse;
  border-top: 1px solid #e2e8f0;
  text-align: left;
  font-size: 14px;
}

th,
td {
  box-sizing: border-box;
  height: 66px;
  padding: 12px 14px;
  border-bottom: 1px solid #e2e8f0;
}

thead,
td,
.stock-code {
  color: #64748b;
}

tbody tr {
  position: relative;
}

tbody tr:hover,
tbody tr:focus-within {
  background: #eff6ff;
}

.company-name {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-weight: 600;
  color: inherit;
  text-decoration: none;
}

.company-name::after {
  position: absolute;
  inset: 0;
  content: '';
}

.company-name:focus-visible {
  outline: none;
  text-decoration: underline;
}

.detail-column {
  width: 48px;
  text-align: right;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}

.stock-code {
  font-weight: 400;
}

.company-icon {
  flex: none;
  color: #2563eb;
  font-size: 20px;
}

.mobile-label {
  display: none;
}

.empty {
  margin: 0;
  padding: 30px 0;
  color: #52647b;
  text-align: center;
}

@media (max-width: 640px) {
  .search-hero {
    background-position: center, 64% center;
  }

  .page-heading {
    max-width: 34ch;
    text-shadow: 0 1px 4px #071a38;
  }

  th,
  td {
    padding: 10px 6px;
    overflow-wrap: anywhere;
  }
}

@media (max-width: 420px) {
  td.detail-column {
    position: absolute;
    inset: 14px 0 auto auto;
  }

  .mobile-label {
    display: inline;
  }

  thead {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }

  tbody tr {
    display: grid;
    gap: 6px;
    padding: 12px 0;
    border-bottom: 1px solid #dde5f0;
  }

  tbody th,
  td {
    height: auto;
    padding: 0;
    border: 0;
  }
}
</style>
