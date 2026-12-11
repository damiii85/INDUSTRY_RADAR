<script setup>
import { computed, ref } from 'vue'
import { sampleCompanies } from '../data/sampleCompanies'

const search = ref('')
const submittedQuery = ref('')
const industry = ref('')
const year = ref('')
const industries = [...new Set(sampleCompanies.map((company) => company.industry))]
const years = [2024, 2023, 2022, 2021, 2020, 2019, 2018]

const companies = computed(() => {
  const query = submittedQuery.value.toLowerCase()
  if (!query) return []
  return sampleCompanies.filter((company) => {
    const matchesQuery = company.name.toLowerCase().includes(query) || company.stockCode.includes(query)
    const matchesIndustry = !industry.value || company.industry === industry.value
    const matchesYear = !year.value || (company.firstYear <= year.value && year.value <= company.lastYear)
    return matchesQuery && matchesIndustry && matchesYear
  })
})

function submitSearch() {
  submittedQuery.value = search.value.trim()
}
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
        <form class="search-form" role="search" @submit.prevent="submitSearch">
          <span class="search-icon" aria-hidden="true"></span>
          <input
            v-model="search"
            type="search"
            aria-label="기업명 또는 종목코드"
            placeholder="기업명 또는 종목코드를 입력하세요."
            maxlength="100"
            required
            @input="submittedQuery = ''"
          />
          <button type="submit" :disabled="!search.trim()">검색</button>
        </form>
        <details class="search-guide">
          <summary>검색 가이드</summary>
          <p>기업명의 일부 또는 종목코드를 입력하세요. 예를 들어 ‘삼성’이나 ‘005930’으로 검색할 수 있어요.</p>
        </details>
      </div>
    </section>

    <section v-if="submittedQuery" class="results content-width" aria-labelledby="results-title">
      <div class="results-heading">
        <div>
          <h2 id="results-title">검색 결과 <span role="status">({{ companies.length }}건)</span></h2>
          <p class="sample-label">예시 데이터</p>
        </div>
        <div class="result-filters">
          <select v-model="industry" aria-label="산업 분류">
            <option value="">업종 전체</option>
            <option v-for="name in industries" :key="name" :value="name">{{ name }}</option>
          </select>
          <select v-model="year" aria-label="사업연도">
            <option value="">사업연도 전체</option>
            <option v-for="item in years" :key="item" :value="item">{{ item }}년</option>
          </select>
        </div>
      </div>
      <table v-if="companies.length" aria-labelledby="results-title">
        <thead>
          <tr>
            <th scope="col">기업명 (종목코드)</th>
            <th scope="col">산업 분류</th>
            <th scope="col">분석 가능한 사업연도</th>
            <th scope="col" class="detail-column"><span class="sr-only">상세</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="company in companies" :key="company.stockCode">
            <th scope="row">
              <a class="company-name" :href="`/companies/${company.id}`">
                <span class="company-icon" aria-hidden="true">▥</span>
                <span>{{ company.name }} <span class="stock-code">({{ company.stockCode }})</span></span>
              </a>
            </th>
            <td>{{ company.industry }}</td>
            <td><span class="mobile-label">사업연도</span> {{ company.firstYear }}~{{ company.lastYear }}</td>
            <td class="detail-column" aria-hidden="true">→</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="empty">검색 조건에 맞는 기업이 없어요.</p>
    </section>
  </div>
</template>

<style scoped>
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

.search-guide p {
  margin: 8px 0 0;
  font-size: 14px;
}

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
