<script setup>
import { formatDisclosureNumber } from '../utils/disclosureNumbers'

defineProps({ company: { type: Object, required: true }, readOnly: Boolean })
defineEmits(['ask'])

const stages = {
  planned: '계획', research: '연구', development: '개발', commercialized: '상용화',
  production_supply: '양산·공급', revenue_generating: '매출 발생', expanding: '확장',
  withdrawn: '철수·중단', unknown: '단계 미확인',
}

const coverageLabels = { reviewed_change: '검토된 변화 있음', report_only: '공시 보유', no_report: '공시 미수집' }
</script>

<template>
  <article class="evidence-card" :aria-labelledby="`evidence-company-${company.id}`">
    <h3 :id="`evidence-company-${company.id}`">{{ company.name }}</h3>
    <p v-if="company.industry_code" class="muted">DART 업종코드 {{ company.industry_code }}</p>
    <a v-if="company.report" :href="company.report.source_url" target="_blank" rel="noopener noreferrer">
      {{ company.report.year }}년 공시 원문
    </a>
    <p v-else class="muted">선택한 연도의 사업보고서를 아직 수집하지 않았어요.</p>

    <details v-if="company.overview">
      <summary>기존 사업 개요</summary>
      <p class="overview">{{ company.overview.text }}{{ company.overview.truncated ? '…' : '' }}</p>
      <a :href="company.overview.source_url" target="_blank" rel="noopener noreferrer">공시 원문에서 확인</a>
    </details>

    <h4>사업부·제품별 공시 매출</h4>
    <p v-if="!company.revenue_structures.length" class="muted">검토된 부문·제품별 자료가 없어요.</p>
    <details v-for="structure in company.revenue_structures" :key="structure.id">
      <summary>
        {{ structure.accounting_scope === 'consolidated' ? '연결' : '별도' }} · {{ structure.period_start }} ~ {{ structure.period_end }}
        <span v-if="structure.coverage_status === 'partial'"> · 일부 공개</span>
      </summary>
      <ul class="facts">
        <li v-for="segment in structure.segments" :key="segment.label">
          <span>{{ segment.label }}</span>
          <strong>{{ segment.amount_precision === 'approximate' ? '약 ' : '' }}{{ formatDisclosureNumber(segment.revenue_base_units) }} {{ structure.currency === 'KRW' ? '원' : structure.currency }}</strong>
          <small v-if="segment.reported_share != null">공시 비중 {{ formatDisclosureNumber(segment.reported_share) }}%</small>
        </li>
      </ul>
      <a :href="structure.source_url" target="_blank" rel="noopener noreferrer">부문 매출 출처</a>
    </details>

    <h4>연구개발·생산·설비</h4>
    <p v-if="!company.operations.length" class="muted">선택 연도에 검증된 운영 지표가 없어요.</p>
    <ul v-else class="facts">
      <li v-for="fact in company.operations" :key="fact.key">
        <span>{{ fact.label }}</span>
        <strong>{{ fact.value }}{{ fact.unit && fact.unit !== '%' ? ` ${fact.unit}` : '' }}</strong>
        <small v-if="fact.scope">{{ fact.scope }}</small>
        <a :href="fact.source.url" target="_blank" rel="noopener noreferrer">출처</a>
      </li>
    </ul>

    <h4>최근 5개 사업연도 변화</h4>
    <ul v-if="company.coverage.length" class="coverage">
      <li v-for="row in company.coverage" :key="row.year" :class="row.status">
        <strong>{{ row.year }}</strong>
        <a v-if="row.source_url" :href="row.source_url" target="_blank" rel="noopener noreferrer">{{ coverageLabels[row.status] }}</a>
        <span v-else>{{ coverageLabels[row.status] }}</span>
      </li>
    </ul>
    <p v-if="!company.changes.length" class="muted">이 범위에 검토된 사업 변화 근거가 없어요.</p>
    <details v-for="change in company.changes" :key="change.observation_id">
      <summary>{{ change.fiscal_year }}년 공시 · {{ stages[change.stage] }} · {{ change.title }}</summary>
      <p v-if="change.event_date" class="muted">공시에 기재된 사건 시점 {{ change.event_date.value }}</p>
      <p>{{ change.summary }}</p>
      <blockquote v-for="citation in change.citations" :key="`${citation.source_block_id}-${citation.start}`">{{ citation.quote }}</blockquote>
      <div class="case-actions">
        <a :href="change.source_url" target="_blank" rel="noopener noreferrer">공시 원문</a>
        <button v-if="!readOnly" type="button" @click="$emit('ask', change)">이 사례에 질문</button>
      </div>
    </details>
  </article>
</template>

<style scoped>
.evidence-card { border: 1px solid #dbe4ef; background: #fff; border-radius: 12px; padding: clamp(14px, 3vw, 24px); min-width: 0; overflow-wrap: anywhere; }
h3 { margin: 0; font-size: 1.25rem; }
h4 { font-size: 1rem; margin: 22px 0 8px; }
a { color: #17487d; }
.muted, small { color: #516278; font-size: 0.875rem; }
.overview { line-height: 1.65; }
details { margin-top: 8px; border-top: 1px solid #e2e8f0; padding: 9px 0; }
summary { cursor: pointer; font-weight: 600; }
blockquote { margin: 8px 0; padding: 8px 10px; border-left: 3px solid #8ba9c5; background: #f4f8fc; }
.facts, .coverage { padding: 0; margin: 0; list-style: none; }
.facts li { display: flex; align-items: baseline; flex-wrap: wrap; gap: 6px 10px; padding: 7px 0; border-bottom: 1px solid #edf2f7; }
.coverage { display: grid; grid-template-columns: repeat(auto-fit, minmax(85px, 1fr)); gap: 5px; }
.coverage li { display: grid; gap: 5px; padding: 7px; font-size: 0.75rem; border: 1px solid #dbe4ef; border-radius: 7px; background: #f8fafc; }
.coverage .reviewed_change { background: #ecfdf5; }
.coverage .no_report { color: #64748b; }
.case-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
button { color: #14365a; background: #fff; border: 1px solid #b9cde0; border-radius: 6px; padding: 8px 12px; font: inherit; cursor: pointer; }
</style>
