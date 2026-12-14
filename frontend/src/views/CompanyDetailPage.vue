<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { apiRequest } from '../api'
import { auth } from '../auth'

const props = defineProps({
  companyId: { type: Number, required: true },
})

const company = ref(null)
const reports = ref([])
const years = computed(() => [...new Set(reports.value.map((report) => report.fiscal_year))].sort((a, b) => b - a))
const year = ref(Number(new URLSearchParams(window.location.search).get('year')) || null)
const loading = ref(false)
const error = ref('')
const sections = ['현재 유사 기업', '과거 유사 기업', '사업 변화 타임라인', '신사업 검토 후보']
const activeSection = ref('사업 변화 타임라인')
const report = computed(() => reports.value.find((item) => item.fiscal_year === year.value))
const statusLabels = { ready: '공개 분석 준비 완료', review_required: 'AI 분석 검토 대기', data_pending: '분석 준비 중', no_reports: '보고서 미수집' }
const filedDate = computed(() => report.value ? new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul' }).format(new Date(report.value.filed_at)) : '')
let controller = null
let sequence = 0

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

watch(() => props.companyId, loadCompany, { immediate: true })
watch(year, (value) => {
  const params = new URLSearchParams(window.location.search)
  if (value) params.set('year', value)
  window.history.replaceState(null, '', `${window.location.pathname}?${params}`)
})
onBeforeUnmount(() => controller?.abort())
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
          <p class="sample-label">OpenDART 기업 정보 · {{ statusLabels[company.analysis_status] }}</p>
          <h1 id="company-title">{{ company.name }} <span>{{ company.stock_code || company.corp_code }}</span></h1>
          <dl>
            <div><dt>산업 분류</dt><dd>{{ company.industry_category || (company.industry_code ? `업종 코드 ${company.industry_code}` : '미확인') }}</dd></div>
            <div><dt>공개 분석 연도</dt><dd>{{ company.available_years.length ? `${company.available_years.join(', ')}년` : '공개 승인된 분석 없음' }}</dd></div>
            <div><dt>수집 보고서</dt><dd>{{ company.collected_years.length ? `${company.collected_years.join(', ')}년` : '미수집' }}</dd></div>
          </dl>
        </div>
        <label class="year-picker">
          기준 사업연도
          <select v-model="year" :disabled="!years.length">
            <option v-if="!years.length" :value="null">보고서 없음</option>
            <option v-if="year && !years.includes(year)" :value="year">{{ year }}년 (미확보)</option>
            <option v-for="item in years" :key="item" :value="item">{{ item }}년</option>
          </select>
        </label>
      </section>

      <section class="panel report-panel" aria-labelledby="report-title">
        <h2 id="report-title">수집된 사업보고서</h2>
        <template v-if="report">
          <p>{{ report.report_name }} · {{ filedDate }} 공시</p>
          <p>{{ statusLabels[report.analysis_status] }}</p>
          <p v-if="report.analysis_status === 'review_required'" class="description">AI 분석 결과의 의미와 근거를 검토하고 있습니다. 승인 전 분석 내용은 공개하지 않습니다.</p>
          <a :href="report.source_url" target="_blank" rel="noopener noreferrer">DART 원문 확인</a>
        </template>
        <p v-else class="description">선택한 사업연도의 보고서가 없습니다. 다른 연도로 자동 대체하지 않습니다.</p>
        <p class="description">재무·연구개발 차트는 실제 데이터 연결을 준비 중입니다.</p>
      </section>

      <div class="analysis-nav" role="group" aria-label="기업 분석 항목">
        <button
          v-for="section in sections"
          :key="section"
          type="button"
          :aria-pressed="activeSection === section"
          aria-controls="analysis-panel"
          @click="activeSection = section"
        >{{ section }}</button>
      </div>

      <div class="analysis-layout">
        <section id="analysis-panel" class="panel" aria-labelledby="analysis-title">
          <h2 id="analysis-title">{{ activeSection }}</h2>
          <p class="empty">{{ activeSection }} 연결을 준비 중입니다. 승인된 공시와 실제 확장 사례를 바탕으로 제공할 예정입니다.</p>
          <a :href="auth.user ? '/mypage#company-analysis' : '/login'">{{ auth.user ? '우리 회사 특징 분석하기' : '로그인하고 우리 회사 정보 입력하기' }}</a>
        </section>

        <aside class="panel rag-panel" aria-labelledby="rag-title">
          <h2 id="rag-title">AI RAG 분석</h2>
          <p class="description">공시 원문을 근거로 기업의 사업 변화와 신사업 사례를 살펴보는 기능입니다.</p>
          <p class="empty">공시 검색과 답변 기능을 준비 중이에요.</p>
        </aside>
      </div>
    </template>

    <section v-else class="panel" aria-labelledby="missing-title">
      <h1 id="missing-title">기업을 찾을 수 없어요</h1>
      <p class="description">기업 검색에서 기업명이나 종목코드를 다시 검색해 주세요.</p>
    </section>
  </div>
</template>

<style scoped>
.report-panel { margin-top: 20px; }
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
