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

function percent(value, signed = false, unit = '%') {
  return value == null ? '비교 자료 없음' : `${(signed ? signedRate : rate).format(value)}${unit}`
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
            <dd>{{ money(metrics.revenue, metrics.currency) }}</dd>
            <small>전기 {{ money(metrics.previous_revenue, metrics.currency) }}</small>
          </div>
          <div>
            <dt>전년 대비 매출</dt>
            <dd>{{ percent(metrics.revenue_growth_percent, true) }}</dd>
          </div>
          <div>
            <dt>매출원가</dt>
            <dd>{{ money(metrics.cost_of_sales, metrics.currency) }}</dd>
          </div>
          <div>
            <dt>매출원가율</dt>
            <dd>{{ metrics.cost_ratio_percent == null ? '자료 없음' : percent(metrics.cost_ratio_percent) }}</dd>
            <small v-if="metrics.cost_ratio_change_pp != null">전기 대비 {{ percent(metrics.cost_ratio_change_pp, true, '%p') }}</small>
          </div>
        </dl>
        <a :href="metrics.source.url" target="_blank" rel="noopener noreferrer">OpenDART 재무제표 근거 보기</a>
        <details v-if="data.history.length > 1" class="history">
          <summary>최근 연간 매출 추이 · 동일 회계 범위</summary>
          <table>
            <thead><tr><th scope="col">사업연도</th><th scope="col">매출액</th><th scope="col">출처</th></tr></thead>
            <tbody>
              <tr v-for="row in data.history" :key="row.fiscal_year">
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
        <h3 id="operations-title">연구개발·생산·설비</h3>
        <ul>
          <li v-for="item in data.operations" :key="item.key">
            <strong>{{ item.label }}</strong>
            <span>{{ item.value }}{{ item.unit === '%' ? '' : ` ${item.unit || ''}` }}</span>
            <small v-if="item.scope">{{ item.scope }}</small>
            <a :href="item.source.url" target="_blank" rel="noopener noreferrer">공시 근거</a>
          </li>
        </ul>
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
.operations ul { padding: 0; list-style: none; display: grid; gap: 8px; }
.operations li { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.history { margin-top: 14px; }
.history summary { cursor: pointer; font-weight: 600; }
table { border-collapse: collapse; margin-top: 8px; width: 100%; font-size: 0.9rem; }
th, td { text-align: left; padding: 7px 5px; border-bottom: 1px solid #e2e8f0; }
a { color: #16437d; }
</style>
