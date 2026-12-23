<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { apiRequest } from '../api'
import { formatDisclosureNumber as number } from '../utils/disclosureNumbers'
import CompanyPerformance from './CompanyPerformance.vue'
const props = defineProps({
  companyId: { type: Number, required: true },
  reportUrl: { type: String, default: '' },
  reportYear: { type: Number, default: null },
})
const data = ref(null)
const error = ref('')
const loading = ref(false)
const rows = computed(() => [...(data.value?.results || [])].sort((a, b) => b.period_end.localeCompare(a.period_end)))
const availableYears = computed(() => [...new Set(rows.value.map(row => row.period_end.slice(0, 4)))])
const hasSelectedYear = computed(() => availableYears.value.includes(String(props.reportYear)))
let requestId = 0
let controller

function unit(row) {
  if (row.currency !== 'KRW') return `${row.currency} · ${number(row.unit_multiplier)}배 단위`
  return ({ 1: '원', 1000: '천원', 1000000: '백만원', 100000000: '억원' })[row.unit_multiplier]
    || `${number(row.unit_multiplier)}원 단위`
}

function period(row) {
  const year = row.period_start.slice(0, 4)
  return row.period_start === `${year}-01-01` && row.period_end === `${year}-12-31`
    ? `${year}년` : `${row.period_start} ~ ${row.period_end}`
}

const hasCalculatedShare = row => row.segments.some(segment => segment.calculated_share !== null && segment.calculated_share !== undefined)
const isApproximate = row => row.segments.some(segment => segment.amount_precision === 'approximate')
const includesInternalSales = row => row.classification_basis === 'business-segments-including-internal-transactions'
const sourceQuotes = row => [...new Set(row.segments.flatMap(segment => segment.evidence || []).map(proof => proof.quote))]
const chartRows = computed(() => {
  const latest = rows.value.find(row => row.period_kind === 'annual')
  if (!latest) return []
  const fields = ['period_kind', 'accounting_scope', 'accounting_basis', 'classification_basis', 'currency', 'unit_multiplier']
  const compatible = rows.value.filter(row =>
    fields.every(field => row[field] === latest[field]) &&
    row.period_start.slice(5) === latest.period_start.slice(5) &&
    row.period_end.slice(5) === latest.period_end.slice(5) &&
    row.segments.length && row.segments.every(segment => Number(segment.revenue) >= 0)
  )
  return compatible.slice(0, 2)
})
const chartMax = computed(() => Math.max(0, ...chartRows.value.flatMap(row => row.segments.map(segment => Number(segment.revenue)))))

async function load() {
  const current = ++requestId
  controller?.abort()
  controller = new AbortController()
  loading.value = true
  data.value = null
  error.value = ''
  try {
    const result = await apiRequest(`/api/companies/${props.companyId}/revenue-structures/`, { signal: controller.signal })
    if (current === requestId) data.value = result
  } catch (problem) {
    if (current === requestId && problem.name !== 'AbortError') error.value = problem.message || '매출 자료를 불러오지 못했어요. 다시 확인해 주세요.'
  } finally {
    if (current === requestId) loading.value = false
  }
}
watch(() => props.companyId, load, { immediate: true })
onBeforeUnmount(() => { ++requestId; controller?.abort() })
</script>

<template>
  <section class="revenue" aria-labelledby="revenue-heading">
    <header class="revenue-header">
      <div><h2 id="revenue-heading">매출 구조</h2><p>어떤 사업에서 매출이 발생했는지, 확인된 공시 수치로 살펴보세요.</p></div>
    </header>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-else-if="loading" role="status">등록된 매출 자료를 확인하고 있어요.</p>
    <div v-else-if="data && !data.results.length" class="empty-revenue">
      <span class="availability">사업별 매출 자료 미등록</span>
      <h3>회사 전체 실적부터 살펴보세요</h3>
      <p>매출이 0원이라는 뜻은 아니에요. 이 기업의 사업·제품별 매출 수치가 검증되어 등록되면 이곳에 표시됩니다.</p>
      <p class="note">수집된 사업보고서와 공개 승인된 매출 자료는 별도예요. 회사 전체 매출만으로 개별 신사업의 실적을 판단하지 않습니다.</p>
      <a v-if="reportUrl" :href="reportUrl" target="_blank" rel="noopener noreferrer">{{ reportYear ? `${reportYear}년 ` : '' }}사업보고서에서 직접 확인하기 ↗</a>
      <p>아래는 회사 전체 실적이며 사업·제품별 매출 구성과는 구분됩니다.</p>
      <CompanyPerformance :company-id="companyId" :year="reportYear" />
    </div>
    <template v-else-if="data">
      <div v-if="rows.length" class="available-revenue" role="status">
        <strong>{{ reportYear && !hasSelectedYear ? '확인된 다른 연도의 매출 자료' : '확인된 매출 자료' }}</strong>
        <p v-if="reportYear && !hasSelectedYear">선택한 {{ reportYear }}년 사업보고서와 별도로, 검증된 {{ availableYears.join('·') }}년 매출 자료를 보여드려요.</p>
        <p v-else>{{ availableYears.join('·') }}년 자료를 최근 연도부터 보여드려요. 각 자료의 기간과 출처를 확인해 주세요.</p>
      </div>
      <figure v-if="chartMax > 0" class="segment-chart">
        <figcaption><strong>사업 부문별 공시 매출</strong> · {{ unit(chartRows[0]) }}<span v-if="includesInternalSales(chartRows[0])"> · 부문 간 내부거래 포함</span></figcaption>
        <p v-if="chartRows.length > 1">두 연도에 같은 금액 눈금을 사용합니다. 부문 연결과 증감률은 아래 공시 상세에서 확인하세요.</p>
        <div class="segment-panels">
          <section v-for="(row, index) in chartRows" :key="row.id" :class="{ previous: index > 0 }">
            <h3>{{ period(row) }} <small>{{ row.accounting_scope === 'consolidated' ? '연결' : '별도' }}</small></h3>
            <ul>
              <li v-for="segment in row.segments" :key="segment.label">
                <div><span>{{ segment.label }}</span><strong>{{ segment.amount_precision === 'approximate' ? '약 ' : '' }}{{ number(segment.revenue) }}</strong></div>
                <span class="segment-track" aria-hidden="true"><span :style="{ width: Number(segment.revenue) / chartMax * 100 + '%' }"></span></span>
              </li>
            </ul>
          </section>
        </div>
      </figure>
      <details v-if="rows.length" class="revenue-details" :open="chartMax <= 0">
      <summary>연도별 공시 금액·비중과 출처</summary>
      <article v-for="row in rows" :key="row.id">
        <div class="period-heading"><h3>{{ period(row) }}</h3><span>{{ row.accounting_scope === 'consolidated' ? '연결 기준 · 종속회사 포함' : '별도 기준 · 해당 법인' }}</span></div>
        <p class="unit-label">단위: {{ unit(row) }}<span v-if="isApproximate(row)"> · 반올림 공시값</span></p>
        <p v-if="includesInternalSales(row)" class="internal-sales-note">부문 간 내부거래가 포함된 금액이에요. 매출액이나 비중을 단순 합산해 회사 전체 매출로 해석하지 마세요. 문단과 표의 비중이 다르면 해당 비중은 표시를 보류합니다.</p>
        <div class="table-scroll"><table>
          <caption>{{ period(row) }} 사업·제품별 매출 · {{ unit(row) }}</caption>
          <thead><tr><th scope="col">사업·제품 부문</th><th scope="col">공시 매출액</th><th scope="col">공시 비중</th><th v-if="hasCalculatedShare(row)" scope="col">계산 비중</th></tr></thead>
          <tbody><tr v-for="segment in row.segments" :key="segment.label">
            <th scope="row">{{ segment.label }}</th><td class="amount">{{ segment.amount_precision === 'approximate' ? '약 ' : '' }}{{ number(segment.revenue) }} <span>{{ unit(row) }}</span></td>
            <td>{{ segment.reported_share === null || segment.reported_share === undefined ? '확인된 값 없음' : `${number(segment.reported_share)}%` }}</td>
            <td v-if="hasCalculatedShare(row)">{{ segment.calculated_share === null || segment.calculated_share === undefined ? '계산하지 않음' : `${number(segment.calculated_share)}%` }}</td>
          </tr></tbody>
        </table></div>
        <p v-if="row.dominant_segment">해당 분류의 최대 매출 부문: {{ row.dominant_segment }}</p>
        <p v-else class="note">이 자료만으로 회사 전체의 주력 사업이나 개별 신사업 성과를 단정하지 않습니다.</p>
        <p v-if="isApproximate(row)" class="note">반올림된 금액으로 정확한 매출 비율이나 기여도를 다시 계산하지 않습니다.</p>
        <details v-if="sourceQuotes(row).length" class="revenue-proofs"><summary>공시에서 확인한 근거와 집계 범위</summary><blockquote v-for="quote in sourceQuotes(row)" :key="quote">{{ quote }}</blockquote></details>
        <a :href="row.source_url" target="_blank" rel="noopener noreferrer">매출 근거 공시</a>
      </article>
      <article v-for="comparison in data.comparisons" :key="`${comparison.before_id}:${comparison.after_id}`">
        <h3>같은 기준의 매출 변화</h3>
        <p v-if="!comparison.comparable">부문 연결이나 비교 기준을 추가로 확인해야 합니다.</p>
        <p v-for="item in comparison.segments" :key="item.comparable_key">{{ item.before_label }} → {{ item.after_label }}: {{ item.change_percent === null ? '증감률 계산 불가' : `${number(item.change_percent)}% 변화` }}</p>
      </article>
      <p v-if="data.comparisons.length" class="note">{{ data.warning }}</p>
      </details>
    </template>
    <button v-if="error || (data && !data.results.length)" type="button" :disabled="loading" class="reload" @click="load">등록 자료 새로고침</button>
  </section>
</template>

<style scoped>
.revenue { margin: 24px 0 40px; padding: clamp(18px, 3vw, 28px); background: white; border: 1px solid #dbe3ef; border-radius: 14px; }
.revenue-header { display: flex; align-items: flex-start; gap: 14px; }
.segment-chart { margin: 20px 0; padding: 18px; border-radius: 10px; background: #f4f7fb; }
.segment-chart p, .segment-chart small { color: #475569; font-size: .85rem; }
.segment-panels { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); gap: 24px; }
.segment-panels ul { list-style: none; padding: 0; margin: 0; display: grid; gap: 12px; }
.segment-panels li div { display: flex; justify-content: space-between; gap: 8px; font-size: .875rem; }
.segment-track, .segment-track span { display: block; height: 10px; border-radius: 4px; }
.segment-track { background: #e0e8f3; margin-top: 6px; }
.segment-track span { background: #315d91; }
.previous .segment-track span { background: #547985; }
.revenue-details { margin-top: 16px; }
.revenue-details > summary { cursor: pointer; font-weight: 600; }
h2 { margin: 0; font-size: 24px; letter-spacing: -.04em; }
.revenue-header p { margin: 8px 0 0; color: #64748b; font-size: 14px; line-height: 1.7; }
.empty-revenue { margin-top: 22px; padding: 22px; border: 1px dashed #d6e0ed; border-radius: 10px; background: #fafcfe; }
.availability { display: inline-block; padding: 5px 9px; border-radius: 6px; background: #edf2f8; color: #58708d; font-size: 12px; }
.empty-revenue h3 { margin: 14px 0 8px; font-size: 17px; }
.empty-revenue p { color: #4d617a; font-size: 14px; line-height: 1.8; }
.empty-revenue a, article a { color: #315d91; font-size: 13px; line-height: 1.7; text-underline-offset: 3px; }
.note, .unit-label { font-size: 12px; line-height: 1.8; color: #6a7c91; }
.period-heading { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.period-heading h3 { margin: 0; font-size: 18px; }
.period-heading span { font-size: 12px; color: #6a7c91; }
.unit-label { margin: 8px 0; }
.internal-sales-note { padding: 12px 14px; border-left: 3px solid #b39a68; background: #fff9ee; color: #6c5836; font-size: 13px; line-height: 1.8; }
.amount { font-weight: 700; font-variant-numeric: tabular-nums; white-space: nowrap; }
.amount span { font-weight: 400; font-size: 12px; color: #64748b; }
.reload { margin-top: 16px; min-height: 40px; padding: 8px 12px; background: white; color: #315d91; border: 1px solid #cfdae8; border-radius: 7px; font: inherit; font-size: 13px; cursor: pointer; }
.reload:focus-visible { outline: 2px solid #315d91; outline-offset: 3px; }
caption { padding: 8px 0; text-align: left; font-size: 12px; color: #6a7c91; }
article { margin-top: 20px; }
.available-revenue { margin-top: 22px; padding: 16px; border-radius: 8px; background: #f0f5fc; color: #36577e; }
.available-revenue strong { font-size: 14px; }
.available-revenue p { margin: 6px 0 0; font-size: 13px; line-height: 1.8; }
.revenue-proofs { margin: 16px 0; color: #52647b; font-size: 13px; }
.revenue-proofs summary { cursor: pointer; line-height: 1.8; }
.revenue-proofs blockquote { margin: 12px 0; padding-left: 14px; border-left: 2px solid #c9d9ef; line-height: 1.9; overflow-wrap: anywhere; white-space: pre-wrap; }
.table-scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; }
th, td { padding: 10px; text-align: left; border-bottom: 1px solid #dbe3ef; }
@media (max-width: 480px) { .empty-revenue { padding: 16px; } th, td { padding: 10px 7px; font-size: 13px; } }
</style>
