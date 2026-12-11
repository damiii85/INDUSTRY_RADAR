<script setup>
import { computed } from 'vue'

const props = defineProps({
  companyId: { type: Number, required: true },
  year: { type: Number, required: true },
})

// 가상 수치이며 단위는 조 원이다.
const examples = [
  { year: 2020, revenue: 220, research: 20, operating: 32, net: 26 },
  { year: 2021, revenue: 260, research: 22, operating: 45, net: 34 },
  { year: 2022, revenue: 280, research: 24, operating: 38, net: 42 },
  { year: 2023, revenue: 250, research: 26, operating: 9, net: 13 },
  { year: 2024, revenue: 290, research: 30, operating: 30, net: 32 },
]
const series = [
  { key: 'operating', label: '영업이익', color: '#2563eb' },
  { key: 'net', label: '순이익', color: '#087d87' },
]
const ticks = [0, 10, 20, 30, 40, 50]
const rows = computed(() => props.companyId === 1 ? examples.filter((row) => row.year <= props.year) : [])
const current = computed(() => rows.value.find((row) => row.year === props.year))
const previous = computed(() => rows.value.find((row) => row.year === props.year - 1))
const researchShare = computed(() => current.value ? current.value.research / current.value.revenue * 100 : 0)
const percent = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 1 })
const change = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 1, signDisplay: 'exceptZero' })
const x = (index) => rows.value.length === 1 ? 240 : 46 + index * 388 / (rows.value.length - 1)
const y = (value) => 180 - value * 3

function growth(key) {
  return previous.value?.[key] > 0
    ? `${change.format((current.value[key] / previous.value[key] - 1) * 100)}%`
    : '비교 자료 없음'
}
</script>

<template>
  <section class="financials" aria-labelledby="financial-title">
    <h2 id="financial-title">재무 및 연구개발</h2>
    <p v-if="!current" class="note">선택한 기업과 사업연도의 재무 데이터가 아직 없어요.</p>
    <template v-else>
      <p class="note">{{ year }}년 기준 · 화면 확인용 가상 데이터</p>
      <div class="financial-grid">
        <section class="financial-panel" aria-labelledby="research-title">
          <h3 id="research-title">매출액 대비 연구개발비</h3>
          <div class="donut" :style="{ '--share': researchShare + '%' }" aria-hidden="true">
            <div><strong>{{ percent.format(researchShare) }}%</strong><span>매출액 대비</span></div>
          </div>
          <dl class="research-values">
            <div><dt>연구개발비</dt><dd>{{ current.research }}조 원</dd></div>
            <div><dt>매출액</dt><dd>{{ current.revenue }}조 원</dd></div>
            <div><dt>매출액 대비 비율</dt><dd>{{ percent.format(researchShare) }}%</dd></div>
          </dl>
        </section>

        <section class="financial-panel" aria-labelledby="profits-title">
          <h3 id="profits-title">영업이익·순이익 추이</h3>
          <ul class="metrics">
            <li v-for="item in series" :key="item.key">
              <i :style="{ backgroundColor: item.color }" aria-hidden="true"></i>
              <span>{{ item.label }} <strong>{{ current[item.key] }}조 원</strong></span>
              <small>전년 대비 {{ growth(item.key) }}</small>
            </li>
          </ul>
          <svg viewBox="0 0 464 210" role="img" aria-label="연도별 영업이익과 순이익 선 그래프. 단위는 조 원입니다.">
            <g v-for="tick in ticks" :key="tick">
              <line x1="39" x2="440" :y1="y(tick)" :y2="y(tick)" stroke="#e2e8f0" />
              <text x="32" :y="y(tick) + 4" text-anchor="end">{{ tick }}</text>
            </g>
            <text x="39" y="17">조 원</text>
            <g v-for="item in series" :key="item.key">
              <polyline
                :points="rows.map((row, i) => `${x(i)},${y(row[item.key])}`).join(' ')"
                fill="none"
                :stroke="item.color"
                stroke-width="2.5"
              />
              <circle v-for="(row, i) in rows" :key="row.year" :cx="x(i)" :cy="y(row[item.key])" r="4" :fill="item.color">
                <title>{{ row.year }}년 {{ item.label }} {{ row[item.key] }}조 원</title>
              </circle>
            </g>
            <text v-for="(row, i) in rows" :key="row.year" :x="x(i)" y="202" text-anchor="middle">{{ row.year }}</text>
          </svg>
          <details>
            <summary>연도별 수치 보기</summary>
            <table>
              <caption>연도별 이익 (조 원)</caption>
              <thead><tr><th scope="col">연도</th><th scope="col">영업이익</th><th scope="col">순이익</th></tr></thead>
              <tbody>
                <tr v-for="row in rows" :key="row.year">
                  <th scope="row">{{ row.year }}</th><td>{{ row.operating }}</td><td>{{ row.net }}</td>
                </tr>
              </tbody>
            </table>
          </details>
        </section>
      </div>
    </template>
  </section>
</template>

<style scoped>
.financials {
  margin-block: 24px;
}

h2, h3 {
  margin: 0;
}

h2 { font-size: 22px; }
h3 { font-size: 17px; }

.note {
  color: #52647b;
  font-size: 14px;
}

.financial-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
  gap: 16px;
}

.financial-panel {
  min-width: 0;
  padding: clamp(16px, 2.5vw, 28px);
  border: 1px solid #e2e8f0;
  border-radius: 9px;
  background: #fff;
}

.donut {
  display: grid;
  place-items: center;
  width: min(100%, 156px);
  aspect-ratio: 1;
  margin: 22px auto;
  border-radius: 50%;
  background: conic-gradient(#2563eb var(--share), #e2e8f0 0);
}

.donut div {
  display: grid;
  place-content: center;
  width: 75%;
  aspect-ratio: 1;
  border-radius: 50%;
  background: #fff;
  text-align: center;
}

.donut strong { font-size: 27px; }
.donut span { color: #52647b; font-size: 12px; }

.research-values {
  display: grid;
  gap: 10px;
  margin: 0;
}

.research-values div {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

dd { margin: 0; font-weight: 700; }

.metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 28px;
  padding: 0;
  list-style: none;
}

.metrics i {
  display: inline-block;
  width: 9px;
  height: 9px;
  margin-inline-end: 5px;
  border-radius: 50%;
}

.metrics small {
  display: block;
  margin: 4px 0 0 14px;
  color: #52647b;
}

svg {
  display: block;
  width: 100%;
  max-height: 290px;
}

svg text { fill: #52647b; font-size: 12px; }

details { margin-top: 14px; }
summary { cursor: pointer; }

table {
  width: 100%;
  margin-top: 10px;
  border-collapse: collapse;
  text-align: left;
}

caption { text-align: left; }
th, td { padding: 8px 4px; border-bottom: 1px solid #e2e8f0; }

@media (max-width: 760px) {
  .financial-grid { grid-template-columns: minmax(0, 1fr); }
}
</style>
