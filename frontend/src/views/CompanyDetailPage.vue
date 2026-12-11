<script setup>
import { computed, ref } from 'vue'
import CompanyFinancials from '../components/CompanyFinancials.vue'
import { sampleCompanies } from '../data/sampleCompanies'

const props = defineProps({
  companyId: { type: Number, required: true },
})

const company = sampleCompanies.find(({ id }) => id === props.companyId)
const years = company
  ? Array.from({ length: company.lastYear - company.firstYear + 1 }, (_, index) => company.lastYear - index)
  : []
const year = ref(years[0])
const sections = ['현재 유사 기업', '과거 유사 기업', '사업 변화 타임라인', '신사업 검토 후보']
const activeSection = ref('사업 변화 타임라인')

const sampleEvents = [
  { year: 2020, business: '전장(자동차 전자)', stage: '계획' },
  { year: 2021, business: '전장(자동차 전자)', stage: 'R&D' },
  { year: 2022, business: '전장(자동차 전자)', stage: '수주' },
  { year: 2023, business: '전장(자동차 전자)', stage: '양산' },
  { year: 2024, business: '전장(자동차 전자)', stage: '공급' },
]

const timeline = computed(() =>
  company?.stockCode === '005930' ? sampleEvents.filter((event) => event.year <= year.value) : [],
)

document.title = company ? `${company.name} 기업 상세 | Industry Radar` : '기업 상세 | Industry Radar'
</script>

<template>
  <div class="detail-page">
    <nav class="breadcrumbs" aria-label="현재 위치">
      <a href="/companies">기업 검색</a>
      <span aria-hidden="true">/</span>
      <span aria-current="page">{{ company?.name ?? '기업 상세' }}</span>
    </nav>

    <template v-if="company">
      <section class="panel company-summary" aria-labelledby="company-title">
        <div>
          <p class="sample-label">예시 데이터</p>
          <h1 id="company-title">{{ company.name }} <span>{{ company.stockCode }}</span></h1>
          <dl>
            <div><dt>산업 분류</dt><dd>{{ company.industry }}</dd></div>
            <div><dt>분석 가능 연도</dt><dd>{{ company.firstYear }}~{{ company.lastYear }}년</dd></div>
          </dl>
        </div>
        <label class="year-picker">
          기준 사업연도
          <select v-model="year">
            <option v-for="item in years" :key="item" :value="item">{{ item }}년</option>
          </select>
        </label>
      </section>

      <CompanyFinancials :company-id="company.id" :year="year" />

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
          <p v-if="activeSection === '사업 변화 타임라인'" class="description">
            {{ year }}년까지의 사업 변화 예시입니다.
          </p>
          <ol v-if="activeSection === '사업 변화 타임라인' && timeline.length" class="timeline">
            <li v-for="event in timeline" :key="event.year">
              <span class="event-year">{{ event.year }}년</span>
              <span>{{ event.business }}</span>
              <span class="stage">{{ event.stage }}</span>
            </li>
          </ol>
          <p v-else class="empty">
            {{ activeSection === '사업 변화 타임라인'
              ? '선택한 기업과 사업연도에 표시할 타임라인 예시가 없어요.'
              : '표시할 분석 데이터가 아직 없어요.' }}
          </p>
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
