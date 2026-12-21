<script setup>
import { onUnmounted, ref, watch } from 'vue'
import { apiRequest } from '../api'

const props = defineProps({
  inputId: { type: String, required: true },
  label: { type: String, default: '기업명 또는 종목코드' },
  actionLabel: { type: String, default: '선택' },
  selectedId: Number,
  excludedId: Number,
  disabled: Boolean,
  reportsOnly: Boolean,
})
const emit = defineEmits(['select'])

const query = ref('')
const results = ref([])
const searched = ref(false)
const searching = ref(false)
const error = ref('')
let controller

function clearSearch() {
  controller?.abort()
  results.value = []
  searched.value = false
  searching.value = false
  error.value = ''
}

watch(() => props.selectedId, clearSearch)
onUnmounted(() => controller?.abort())

async function search() {
  const term = query.value.trim()
  if (!term || props.disabled) return
  clearSearch()
  const current = new AbortController()
  controller = current
  searching.value = true
  try {
    const params = new URLSearchParams({ q: term, page_size: '10' })
    if (props.reportsOnly) params.set('has_reports', 'true')
    const data = await apiRequest(`/api/companies/?${params}`, { signal: current.signal })
    if (!current.signal.aborted) {
      results.value = data.results
      searched.value = true
    }
  } catch (failure) {
    if (!current.signal.aborted) error.value = '기업 검색 결과를 불러오지 못했어요.'
  } finally {
    if (controller === current) searching.value = false
  }
}
</script>

<template>
  <div class="dart-search">
    <form @submit.prevent="search">
      <label :for="inputId">{{ label }}</label>
      <div class="search-line">
        <input :id="inputId" v-model="query" type="search" maxlength="100"
          placeholder="기업명, 종목코드 또는 DART 고유번호" :disabled="disabled" />
        <button :disabled="disabled || !query.trim() || searching">검색</button>
      </div>
    </form>
    <p v-if="searching" role="status">기업을 검색하고 있어요.</p>
    <p v-else-if="searched && !results.length" role="status">DART 기업 검색 결과가 없어요.</p>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <ul v-if="results.length" class="search-results">
      <li v-for="company in results" :key="company.id">
        <button class="company-result" type="button"
          :aria-label="company.id === selectedId ? `${company.name}, 선택됨` : company.id === excludedId ? `${company.name}, 다른 항목에 선택됨` : `${company.name}, ${actionLabel}`"
          :disabled="disabled || company.id === selectedId || company.id === excludedId" @click="emit('select', company)">
          <span class="result-info">
            <strong>{{ company.name }}</strong>
            <small>{{ company.stock_code || company.corp_code }} · {{ company.collected_years?.length ? '공시 보유' : '공시 미수집' }}</small>
          </span>
          <small v-if="company.id === selectedId || company.id === excludedId" class="result-status">
            {{ company.id === selectedId ? '선택됨' : '다른 항목에 선택됨' }}
          </small>
        </button>
      </li>
    </ul>
  </div>
</template>

<style scoped>
label { display: block; margin-bottom: 6px; font-weight: 600; }
.search-line { display: flex; align-items: center; gap: 10px; }
input { box-sizing: border-box; min-width: 0; flex: 1; padding: 8px 10px; min-height: 44px; border: 1px solid #c3d1e3; border-radius: 6px; font: inherit; }
button { flex-shrink: 0; min-height: 44px; padding: 8px 14px; border: 0; border-radius: 6px; background: #0b1f46; color: white; font: inherit; cursor: pointer; }
button:disabled { opacity: 0.55; cursor: default; }
.search-results { margin: 12px 0 0; padding: 0; list-style: none; }
.search-results li { border-top: 1px solid #e2e8f0; }
.company-result { display: flex; width: 100%; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 8px; background: transparent; color: inherit; text-align: start; }
.company-result:hover:enabled { background: #edf4ff; color: #153b70; }
.company-result:focus-visible { outline: 2px solid #315d91; outline-offset: -2px; }
.company-result:disabled { opacity: 1; }
.result-info { min-width: 0; overflow-wrap: anywhere; }
.search-results small { display: block; margin-top: 3px; }
.search-results .result-status { flex-shrink: 0; margin: 0; color: #315d91; font-weight: 600; }
p, small { color: #475569; }
.error { color: #991b1b; }
</style>
