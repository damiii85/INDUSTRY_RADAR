<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { apiRequest } from '../api'
import { exploreTopics } from '../data/exploreTopics'

const initial = new URLSearchParams(window.location.search)
const search = ref(initial.get('q') || '')
const submittedQuery = ref(search.value.trim())
const industry = ref(initial.get('industry') || '')
const year = ref(initial.get('year') || '')
const browsing = ref(initial.get('browse') === 'all' || !!industry.value || !!year.value)
const hasSearch = computed(() => !!submittedQuery.value || browsing.value)
const industries = ref([])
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

async function loadCompanies(nextPage = 1) {
  if (!hasSearch.value) return
  controller?.abort()
  controller = new AbortController()
  const current = ++sequence
  const params = new URLSearchParams({ page: nextPage, page_size: 20 })
  if (submittedQuery.value) params.set('q', submittedQuery.value)
  if (industry.value) params.set('industry', industry.value)
  if (year.value) params.set('year', year.value)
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
    const options = new Map((data.filters?.industries || []).map((item) => [
      item.industry_category || item.industry_code,
      item.industry_category || `업종 코드 ${item.industry_code}`,
    ]))
    industries.value = [...options].map(([value, label]) => ({ value, label }))
    years.value = data.filters?.years || []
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
  ++sequence
  controller?.abort()
  submittedQuery.value = ''
  browsing.value = false
  companies.value = []
  total.value = 0
  error.value = ''
  industry.value = ''
  year.value = ''
  loading.value = false
  window.history.replaceState(null, '', '/companies')
}

function browseCompanies() {
  browsing.value = true
  loadCompanies()
}

function exploreCompany(query) {
  search.value = query
  submitSearch()
}

function submitSearch() {
  suggestionOpen.value = false
  submittedQuery.value = search.value.trim()
  loadCompanies()
}

function updateSuggestionInput(event) {
  suggestionQuery.value = event.target.value
  suggestionOpen.value = true
  clearResults()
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

watch([industry, year], () => loadCompanies())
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
            required
            @input="updateSuggestionInput"
            @focus="openSuggestions"
            @blur="suggestionOpen = false"
            @keydown="handleSuggestionKeys"
          />
          <button type="submit" :disabled="!search.trim()">검색</button>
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

    <section v-if="!hasSearch" class="explore content-width" aria-labelledby="explore-title">
      <div class="explore-heading"><div><p class="explore-eyebrow">어디서 시작할지 고민된다면</p><h2 id="explore-title">산업별로 기업을 둘러보세요</h2><p>관심 있는 분야의 기업을 골라 공시를 살펴보세요. 분야별 탐색 예시이며, 시장 순위나 AI 추천 결과는 아닙니다.</p></div><button type="button" class="browse-all" @click="browseCompanies">수집된 전체 기업 보기 <span aria-hidden="true">→</span></button></div>
      <div class="topic-grid">
        <article v-for="(topic, index) in exploreTopics" :key="topic.title" class="topic-card">
          <span class="topic-number">{{ String(index + 1).padStart(2, '0') }}</span><h3>{{ topic.title }}</h3><p>{{ topic.description }}</p>
          <div class="topic-companies"><button v-for="company in topic.companies" :key="company.query" type="button" @click="exploreCompany(company.query)">{{ company.label }} <span aria-hidden="true">↗</span></button></div>
        </article>
      </div>
    </section>

    <section v-if="hasSearch" class="results content-width" aria-labelledby="results-title">
      <div class="results-heading">
        <div>
          <h2 id="results-title">{{ submittedQuery ? '검색 결과' : '수집된 기업' }} <span role="status">({{ total }}건)</span></h2>
          <p class="sample-label">저장된 공시 데이터 기준 · 검토 대기와 공개 가능한 분석을 구분합니다.</p>
          <button type="button" class="back-to-topics" @click="search = ''; clearResults()">산업별 탐색으로 돌아가기</button>
        </div>
        <div class="result-filters">
          <select v-model="industry" aria-label="산업 분류">
            <option value="">업종 전체</option>
            <option v-for="item in industries" :key="item.value" :value="item.value">{{ item.label }}</option>
          </select>
          <select v-model="year" aria-label="수집 보고서 사업연도">
            <option value="">보고서 사업연도 전체</option>
            <option v-for="item in years" :key="item" :value="item">{{ item }}년</option>
          </select>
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
            <td>{{ company.industry_category || (company.industry_code ? `업종 코드 ${company.industry_code}` : '분류 미확인') }}</td>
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
.explore { padding-block: 12px 72px; }
.explore-heading { display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; flex-wrap: wrap; margin-bottom: 26px; }
.explore-heading p { max-width: 680px; margin: 10px 0 0; color: #60718a; font-size: 14px; line-height: 1.8; word-break: keep-all; }
.explore-heading .explore-eyebrow { margin: 0 0 10px; color: #3d6da5; font-size: 12px; font-weight: 700; }
.browse-all, .back-to-topics { min-height: 40px; padding: 8px 12px; border: 1px solid #d5e1ef; border-radius: 7px; background: #fff; color: #315d91; font: inherit; font-size: 13px; cursor: pointer; }
.back-to-topics { margin-top: 12px; }
.topic-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; }
.topic-card { display: flex; flex-direction: column; padding: 24px; min-width: 0; border: 1px solid #e0e8f2; border-radius: 12px; background: #f8faff; }
.topic-number { color: #7290b5; font-size: 12px; font-weight: 700; }
.topic-card h3 { margin: 14px 0 0; font-size: 20px; line-height: 1.5; }
.topic-card p { margin: 12px 0 20px; color: #60718a; font-size: 13px; line-height: 1.8; word-break: keep-all; }
.topic-companies { display: flex; flex-wrap: wrap; gap: 8px; margin-top: auto; }
.topic-companies button { display: inline-flex; align-items: center; gap: 8px; max-width: 100%; min-height: 40px; padding: 8px 10px; border: 1px solid #dce6f2; border-radius: 6px; background: #fff; color: #315d91; font: inherit; font-size: 12px; text-align: left; overflow-wrap: anywhere; cursor: pointer; }
.topic-companies button:hover, .browse-all:hover, .back-to-topics:hover { border-color: #89acd5; background: #eef5ff; }
.topic-companies button:focus-visible, .browse-all:focus-visible, .back-to-topics:focus-visible { outline: 2px solid #315d91; outline-offset: 3px; }
@media (max-width: 900px) { .topic-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .topic-grid { grid-template-columns: minmax(0, 1fr); gap: 12px; } .topic-card { padding: 20px; } }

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
