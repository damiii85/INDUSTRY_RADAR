<script setup>
import { computed, ref, watch } from 'vue'
import { apiRequest } from '../api'

const props = defineProps({
  companyId: { type: Number, required: true },
  year: { type: Number, default: null },
})

const data = ref(null)
const loading = ref(false)
const error = ref('')
const retry = ref(0)
const scope = ref('')
const availableScopes = ref([])
const metrics = computed(() => data.value?.financial_metrics)
const integer = new Intl.NumberFormat('ko-KR')
const rate = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 2 })
const signedRate = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 2, signDisplay: 'exceptZero' })
const history = computed(() => [...(data.value?.history || [])].sort((a, b) => a.fiscal_year - b.fiscal_year))
const peakRevenue = computed(() => Math.max(0, ...history.value.map(row => Number(row.revenue))))
const operationSources = computed(() => [...new Set(
  (data.value?.operations || []).map(item => item.source?.url).filter(Boolean)
)])
const researchRatio = computed(() => {
  const fact = data.value?.operations?.find(item => item.label === '매출 대비 연구개발비' && item.unit === '%')
  const value = fact?.value.trim().match(/^(\d+(?:\.\d+)?)\s*%?$/)
  if (!value || Number(value[1]) > 100) return null
  return { fact, percent: Number(value[1]) }
})
const operationGroups = computed(() => {
  const groups = new Map([
    ['연구개발', []], ['원재료·매입', []], ['생산·설비', []], ['기타 운영 지표', []],
  ])
  for (const item of data.value?.operations || []) {
    let group = '기타 운영 지표'
    if (/연구개발|연구과제/.test(item.label)) group = '연구개발'
    else if (/원재료|매입/.test(item.label)) group = '원재료·매입'
    else if (/생산|가동률|설비/.test(item.label)) group = '생산·설비'
    groups.get(group).push(item)
  }
  return [...groups].filter(([, items]) => items.length)
})

watch(() => [props.companyId, props.year, scope.value, retry.value], async ([id, year, selectedScope], _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  data.value = null
  error.value = ''
  loading.value = true
  const query = new URLSearchParams({ period: 'annual' })
  if (year) query.set('year', String(year))
  if (selectedScope) query.set('scope', selectedScope)
  try {
    const result = await apiRequest(`/api/companies/${id}/financials/?${query}`, { signal: controller.signal })
    if (!controller.signal.aborted) {
      data.value = result
      availableScopes.value = result.available_scopes
    }
  } catch (failure) {
    if (failure.name !== 'AbortError') error.value = '사업 실적을 불러오지 못했어요.'
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}, { immediate: true })

function money(value, currency) {
  if (value == null) return '자료 없음'
  return `${integer.format(BigInt(value))} ${currency === 'KRW' ? '원' : currency}`
}

function compactMoney(value, currency) {
  if (value != null && currency === 'KRW' && Math.abs(Number(value)) >= 1e12) {
    return `${rate.format(Number(value) / 1e12)}조 원`
  }
  return money(value, currency)
}

function percent(value, signed = false, unit = '%') {
  return value == null ? '비교 자료 없음' : `${(signed ? signedRate : rate).format(value)}${unit}`
}

function operationValue({ value, unit }) {
  if (unit === '%') return value.endsWith('%') ? value : `${value}%`
  return unit ? `${value} ${unit}` : value
}
</script>

<template>
  <section class="performance" aria-labelledby="financial-performance-title">
    <header class="performance-heading">
      <h2 id="financial-performance-title">사업 실적과 운영 지표</h2>
      <label v-if="availableScopes.length > 1 || scope">
        회계 범위
        <select v-model="scope" :disabled="loading">
          <option value="">기본 · 연결 우선</option>
          <option v-for="option in availableScopes" :key="option" :value="option">{{ option === 'CFS' ? '연결' : '별도' }}</option>
        </select>
      </label>
    </header>
    <p v-if="loading" role="status">공시 실적을 불러오고 있어요.</p>
    <p v-else-if="error" role="alert">{{ error }} <button @click="retry++">다시 불러오기</button></p>
    <template v-else>
      <template v-if="metrics">
        <p>{{ data.fiscal_year }}년 사업보고서 · {{ metrics.scope === 'CFS' ? '연결' : '별도' }} 기준</p>
        <dl class="metrics-grid">
          <div>
            <dt>매출액</dt>
            <dd :title="money(metrics.revenue, metrics.currency)">{{ compactMoney(metrics.revenue, metrics.currency) }}</dd>
            <small v-if="metrics.revenue_growth_percent != null">전년 대비 {{ percent(metrics.revenue_growth_percent, true) }}</small>
          </div>
          <div>
            <dt>매출원가</dt>
            <dd :title="money(metrics.cost_of_sales, metrics.currency)">{{ compactMoney(metrics.cost_of_sales, metrics.currency) }}</dd>
          </div>
          <div>
            <dt>매출원가율</dt>
            <dd>{{ metrics.cost_ratio_percent == null ? '자료 없음' : percent(metrics.cost_ratio_percent) }}</dd>
            <small v-if="metrics.cost_ratio_change_pp != null">전기 대비 {{ percent(metrics.cost_ratio_change_pp, true, '%p') }}</small>
          </div>
        </dl>
        <a :href="metrics.source.url" target="_blank" rel="noopener noreferrer">OpenDART 재무제표 근거 보기</a>
        <figure v-if="history.length > 1 && peakRevenue > 0 && history.every(row => Number(row.revenue) >= 0)" class="history">
          <figcaption><strong>최근 연간 매출</strong> <small>· 동일 회계 범위</small></figcaption>
          <ul class="history-bars">
            <li v-for="row in history" :key="row.fiscal_year">
              <span>{{ row.fiscal_year }}년</span>
              <span class="bar-track" aria-hidden="true"><span :style="{ width: Number(row.revenue) / peakRevenue * 100 + '%' }"></span></span>
              <span :title="money(row.revenue, metrics.currency)">{{ compactMoney(row.revenue, metrics.currency) }}</span>
            </li>
          </ul>
        </figure>
        <details class="history">
          <summary>정확한 금액과 연도별 출처</summary>
          <p>매출 {{ money(metrics.revenue, metrics.currency) }} · 전기 {{ money(metrics.previous_revenue, metrics.currency) }} · 매출원가 {{ money(metrics.cost_of_sales, metrics.currency) }}</p>
          <table v-if="history.length">
            <thead><tr><th scope="col">사업연도</th><th scope="col">매출액</th><th scope="col">출처</th></tr></thead>
            <tbody>
              <tr v-for="row in history" :key="row.fiscal_year">
                <th scope="row">{{ row.fiscal_year }}년</th>
                <td>{{ money(row.revenue, metrics.currency) }}</td>
                <td><a :href="row.url" target="_blank" rel="noopener noreferrer">공시</a></td>
              </tr>
            </tbody>
          </table>
        </details>
      </template>
      <p v-else>선택한 연도의 재무제표 수집 자료가 아직 없어요.</p>
      <section v-if="data?.operations?.length" class="operations" aria-labelledby="operations-title">
        <h3 id="operations-title">운영 지표</h3>
        <div class="operation-grid">
          <section v-for="[group, items] in operationGroups" :key="group">
            <h4>{{ group }}</h4>
            <figure v-if="group === '연구개발' && researchRatio" class="research-share">
              <div class="research-donut" :style="{ '--share': researchRatio.percent + '%' }">
                <strong>{{ percent(researchRatio.percent) }}</strong>
              </div>
              <figcaption>
                <strong>매출 대비 연구개발비</strong>
                <small>{{ data.fiscal_year }}년<span v-if="researchRatio.fact.scope"> · {{ researchRatio.fact.scope }}</span></small>
              </figcaption>
            </figure>
            <p v-else-if="group === '연구개발' && !items.some(item => item.label === '매출 대비 연구개발비')" class="research-missing">매출 대비 연구개발비 공시 비율 미확인</p>
            <dl class="operation-facts">
              <div v-for="item in items.filter(item => item !== researchRatio?.fact)" :key="item.key">
                <dt>{{ item.label }}<small v-if="item.scope">{{ item.scope }}</small></dt>
                <dd>{{ operationValue(item) }}</dd>
              </div>
            </dl>
          </section>
        </div>
        <footer v-if="operationSources.length" class="operation-sources">
          <a v-for="(url, index) in operationSources" :key="url" :href="url" target="_blank" rel="noopener noreferrer">
            DART 사업보고서 보기<span v-if="operationSources.length > 1"> {{ index + 1 }}</span> <span aria-hidden="true">↗</span>
          </a>
        </footer>
      </section>
    </template>
  </section>
</template>

<style scoped>
.performance { margin-block: 24px; border: 1px solid #dbe4ef; border-radius: 14px; background: white; padding: clamp(16px, 3vw, 26px); }
h2 { font-size: 1.4rem; margin: 0; }
.performance-heading { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
select { margin-left: 4px; padding: 5px 8px; min-height: 40px; border: 1px solid #c3d1e3; border-radius: 6px; font: inherit; color: inherit; }
p, small { color: #475569; }
.metrics-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); gap: 12px; margin-block: 16px; }
.metrics-grid div { border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; background: #f8fafc; }
dt { font-size: 0.9rem; color: #475569; }
dd { font-size: 1.05rem; font-weight: 700; margin: 6px 0 0; overflow-wrap: anywhere; }
.operations { margin-top: 24px; border-top: 1px solid #e2e8f0; }
.operation-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); align-items: start; gap: 14px; }
.operation-grid section { padding: 16px; border: 1px solid #e2e8f0; border-radius: 10px; }
.operation-grid h4 { margin: 0 0 14px; color: #163458; }
.research-share { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; margin: 0 0 10px; }
.research-donut { display: grid; flex: 0 0 78px; height: 78px; place-items: center; border-radius: 50%; background: conic-gradient(#315d91 var(--share), #e0e8f3 0); }
.research-donut strong { display: grid; width: 60px; height: 60px; place-items: center; border-radius: 50%; background: white; font-variant-numeric: tabular-nums; }
.research-share figcaption { display: grid; gap: 4px; font-size: .875rem; }
.research-missing { font-size: .875rem; }
.operation-facts { margin: 0; }
.operation-facts > div { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 8rem); align-items: start; gap: 8px; padding-block: 10px; border-top: 1px solid #e2e8f0; }
.operation-facts dt { color: #243952; font-weight: 600; }
.operation-facts dt small { display: block; margin-top: 4px; font-size: .78rem; font-weight: 400; line-height: 1.45; }
.operation-facts dd { margin: 0; text-align: end; font-size: 1rem; font-variant-numeric: tabular-nums; }
.operation-sources { display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.operation-sources a { padding: 8px 14px; border: 1px solid #cadaee; border-radius: 8px; background: #f4f7fb; font-size: .875rem; font-weight: 600; text-decoration: none; }
.operation-sources a:hover { background: #e6effa; }
.history { margin: 16px 0 0; }
figure.history { padding: 16px; border-radius: 10px; background: #f4f7fb; }
.history-bars { display: grid; gap: 10px; list-style: none; padding: 0; margin: 14px 0 0; }
.history-bars li { display: grid; grid-template-columns: 4rem minmax(24px, 1fr) minmax(0, 9rem); align-items: center; gap: 8px; font-size: .875rem; }
.bar-track { background: #e0e8f3; border-radius: 4px; overflow: hidden; }
.bar-track span { display: block; height: 12px; background: #315d91; }
.history summary { cursor: pointer; font-weight: 600; }
table { border-collapse: collapse; margin-top: 8px; width: 100%; font-size: 0.9rem; }
th, td { text-align: left; padding: 7px 5px; border-bottom: 1px solid #e2e8f0; }
a { color: #16437d; }
</style>
