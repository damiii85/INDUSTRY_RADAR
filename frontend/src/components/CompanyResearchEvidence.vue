<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { apiRequest } from '../api'

const props = defineProps({ companyId: { type: Number, required: true } })
const data = ref(null)
const loading = ref(false)
const error = ref('')
let sequence = 0
let controller
const patentData = computed(() => data.value?.patents?.data)
const technologyTerms = computed(() => {
  const text = (patentData.value?.patents || []).map(p => `${p.title} ${p.abstract}`).join(' ')
  return ['로봇', '베어링', '모터', '가공', '감속', '구동', '제어', '냉각'].filter(term => text.includes(term))
})
const number = value => Number.isFinite(Number(value)) ? new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 2 }).format(Number(value)) : '확인 불가'
const fetched = value => new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeZone: 'Asia/Seoul' }).format(new Date(value))
function sparkline(points) {
  if (points.length < 2 || points.some((point, i) => i && point.year !== points[i - 1].year + 1)) return null
  const values = points.map(point => Number(point.value))
  if (values.some(value => !Number.isFinite(value))) return null
  const hasIndexBase = points.every(point => point.unit?.normalize('NFKC').replace(/\s+/g, '') === '2020=100')
  const scaleValues = hasIndexBase ? [...values, 100] : values
  const low = Math.min(...scaleValues)
  const span = Math.max(...scaleValues) - low || 1
  const y = value => 60 - (value - low) / span * 50
  return {
    points: values.map((value, i) => `${10 + i * 220 / (values.length - 1)},${y(value)}`).join(' '),
    baseline: hasIndexBase ? y(100) : null,
  }
}
const industryCharts = computed(() => new Map((data.value?.statistics || []).map(({ data: series }) => [
  series.scope, series.comparison_status === 'same_series' ? sparkline(series.points) : null,
])))
async function load() {
  const current = ++sequence
  controller?.abort()
  controller = new AbortController()
  loading.value = true
  error.value = ''
  data.value = null
  try {
    const result = await apiRequest(`/api/companies/${props.companyId}/research-evidence/`, { signal: controller.signal })
    if (current === sequence) data.value = result
  } catch (problem) {
    if (current === sequence && problem.name !== 'AbortError') error.value = problem.message
  } finally {
    if (current === sequence) loading.value = false
  }
}
watch(() => props.companyId, load, { immediate: true })
onBeforeUnmount(() => { sequence++; controller?.abort() })
</script>

<template>
  <section class="research" aria-labelledby="research-title">
    <header class="section-header">
      <h2 id="research-title">특허·산업 근거</h2>
      <button :disabled="loading" @click="load">저장된 근거 새로고침</button>
    </header>
    <p class="scope-note">아래는 현시점에 수집한 참고 자료입니다. 위에서 선택한 과거 공시 연도의 정보로 간주하지 않습니다.</p>
    <p v-if="loading" role="status">기술·시장 근거를 불러오고 있습니다.</p>
    <p v-else-if="error" role="alert">{{ error }}</p>
    <div v-else-if="data" class="evidence-grid">
      <article class="evidence-card patents">
        <p class="eyebrow">KIPRIS Plus · 기술</p>
        <h3>최근 공개 특허 후보</h3>
        <template v-if="patentData?.patents.length">
          <p class="badge">기업 연결 검토 중 · {{ patentData.sample_count }}개 표본</p>
          <p>‘{{ patentData.query_name }}’ 출원인 검색 결과입니다. 같은 법인인지 확인하기 전에는 보유 기술이나 추천 점수로 확정하지 않습니다.</p>
          <p v-if="technologyTerms.length">표본에 나오는 기술: <strong>{{ technologyTerms.join(' · ') }}</strong></p>
          <details v-for="patent in patentData.patents" :key="patent.application_number" class="patent">
            <summary>{{ patent.title }}</summary>
            <dl><dt>출원번호</dt><dd>{{ patent.application_number }}</dd><dt>출원일 / 공개일</dt><dd>{{ patent.application_date || '확인 불가' }} / {{ patent.public_date }}</dd><dt>출원인</dt><dd>{{ patent.applicants.map(a => a.name).join(' · ') }}</dd><dt>출원인 식별번호</dt><dd>{{ patent.applicants.map(a => a.applicant_number || '미제공').join(' · ') }}</dd><dt>IPC</dt><dd>{{ patent.ipc.join(' · ') || '미제공' }}</dd><dt>현재 권리 상태</dt><dd>{{ patent.current_status || '확인 불가' }}</dd></dl>
            <p>{{ patent.abstract || '이 표본에서 초록을 확인하지 못했습니다.' }}</p>
            <a :href="patent.source_url" target="_blank" rel="noopener noreferrer">KIPRIS 공식 데이터 안내 · 출원번호로 확인</a>
          </details>
          <p class="small">특허 표본은 기업 전체 기술이나 양산·매출 실적을 대표하지 않습니다. 수집일: {{ fetched(data.patents.collected_at) }}</p>
        </template>
        <template v-else>
          <p class="badge">{{ patentData ? '등록 표본에 공개 특허 없음' : '특허 참고 자료 미등록' }}</p>
          <p>{{ patentData ? '등록된 표본에서 기준일에 공개된 특허를 확인하지 못했어요.' : '이 기업에 연결된 공개 특허 참고 자료가 아직 등록되지 않았어요.' }} 특허가 없다는 뜻은 아닙니다.</p>
        </template>
      </article>
      <article v-for="snapshot in data.statistics" :key="snapshot.data.scope" class="evidence-card statistic">
        <p class="eyebrow">KOSIS · 산업 참고 지표</p><h3>{{ snapshot.data.label }}</h3>
        <template v-if="snapshot.data.points.length">
          <p class="stat-value">{{ number(snapshot.data.points.at(-1).value) }} <span>{{ snapshot.data.points.at(-1).unit }}</span></p>
          <p v-if="snapshot.data.points.at(-1).unit === '백만원' && Number(snapshot.data.points.at(-1).value) >= 1000000" class="small">약 {{ (Number(snapshot.data.points.at(-1).value) / 1000000).toFixed(2) }}조원 · 해당 산업 합계</p>
          <p>{{ snapshot.data.points.at(-1).year }}년 공표 자료 · 기업 매출과 별도</p>
          <p v-if="snapshot.data.latest_yoy_percent !== null" class="trend">전년 대비 {{ Number(snapshot.data.latest_yoy_percent) > 0 ? '+' : '' }}{{ snapshot.data.latest_yoy_percent }}% <span>같은 산업지표 기준</span></p>
          <p v-else class="scope-note">분류·비교 조건을 추가 검토하고 있어 성장률을 표시하지 않습니다.</p>
          <figure v-if="industryCharts.get(snapshot.data.scope)" class="sparkline">
            <svg viewBox="0 0 240 70" role="img" aria-label="연도별 산업지표 추이">
              <line v-if="industryCharts.get(snapshot.data.scope).baseline !== null" x1="10" x2="230" :y1="industryCharts.get(snapshot.data.scope).baseline" :y2="industryCharts.get(snapshot.data.scope).baseline" stroke="#8799ae" stroke-dasharray="4 3" />
              <polyline :points="industryCharts.get(snapshot.data.scope).points" fill="none" stroke="#446cad" stroke-width="2.5" />
            </svg>
            <figcaption>{{ snapshot.data.points[0].year }}–{{ snapshot.data.points.at(-1).year }}년<span v-if="industryCharts.get(snapshot.data.scope).baseline !== null"> · 점선 2020=100</span></figcaption>
          </figure>
          <details><summary>연도별 공표값</summary><div class="series-scroll"><table><thead><tr><th>연도</th><th>값</th></tr></thead><tbody><tr v-for="point in [...snapshot.data.points].reverse()" :key="point.year"><th>{{ point.year }}</th><td>{{ number(point.value) }}</td></tr></tbody></table></div></details>
          <p v-for="note in snapshot.data.limitations" :key="note" class="small">{{ note }}</p>
          <a :href="snapshot.data.source_url" target="_blank" rel="noopener noreferrer">공식 통계표 · {{ snapshot.data.table_id }}</a>
          <p class="small">수집일: {{ fetched(snapshot.collected_at) }}</p>
        </template>
      </article>
      <article v-if="!data.statistics.length" class="evidence-card"><h3>산업 흐름</h3><p class="badge">산업 참고 자료 미등록</p><p>이 기업에 연결된 산업 통계가 아직 등록되지 않았어요. 산업의 성장 여부를 판단한 결과는 아닙니다.</p></article>
    </div>
    <aside class="decision-note"><strong>사업 추가를 결정하기 전에</strong><p>유사 기업의 실제 공급·매출 근거, 우리 회사의 공정·설비 적합성, 필요한 인증·품질 수준과 고객 수요를 함께 확인해야 합니다. 특허나 산업 성장만으로 성공을 판단하지 않습니다.</p></aside>
  </section>
</template>

<style scoped>
.research { padding: 24px; margin: 24px 0; background: #f5f8ff; border: 1px solid #dbe4f4; border-radius: 16px; }
.section-header { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; }
.section-header h2 { margin: 0; font-size: 24px; letter-spacing: -.04em; }
h2, h3 { margin: 8px 0 12px; }
.eyebrow { color: #476a9f; font-size: .8rem; font-weight: 700; margin: 0; }
.evidence-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.evidence-card { min-width: 0; background: white; border: 1px solid #dce4f0; border-radius: 12px; padding: 20px; overflow-wrap: anywhere; }
.patents { grid-column: 1 / -1; }
.badge { display: inline-block; background: #fff4dc; color: #77551d; padding: 5px 10px; border-radius: 16px; font-size: .85rem; }
.patent { border-top: 1px solid #e4eaf3; padding: 14px 0; }
summary { cursor: pointer; font-weight: 600; }
dl { display: grid; grid-template-columns: 120px minmax(0, 1fr); gap: 8px; font-size: .9rem; }
dd { margin: 0; }
.stat-value { font-size: 1.8rem; font-weight: 700; margin-bottom: 0; }
.stat-value span { font-size: .8rem; font-weight: 400; }
.trend { font-weight: 600; }.trend span { font-size: .8rem; font-weight: 400; }
.small, .scope-note { font-size: .85rem; color: #56647b; line-height: 1.6; }
.sparkline { margin: 12px 0; }.sparkline svg { display: block; width: 100%; height: 80px; }.sparkline figcaption { color: #56647b; font-size: .75rem; }
.series-scroll { max-height: 190px; overflow: auto; }table { width: 100%; border-collapse: collapse; font-size: .9rem; }th, td { padding: 7px; border-bottom: 1px solid #e7edf5; text-align: left; }caption { text-align: left; font-size: .8rem; padding: 7px; }
.decision-note { margin-top: 20px; border-left: 3px solid #557cb2; padding: 12px 16px; background: #eaf0fb; }.decision-note p { margin-bottom: 0; line-height: 1.7; }
button { border: 1px solid #c5d2e6; border-radius: 8px; background: white; padding: 9px 12px; cursor: pointer; }button:disabled { opacity: .5; }
@media (max-width: 700px) { .research { padding: 16px; }.evidence-grid { grid-template-columns: minmax(0, 1fr); }dl { grid-template-columns: minmax(0, 1fr); }dt { font-weight: 600; } }
</style>
