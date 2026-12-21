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
        <div>
          <strong>{{ company.name }}</strong>
          <small>{{ company.stock_code || company.corp_code }} · {{ company.collected_years?.length ? '공시 보유' : '공시 미수집' }}</small>
        </div>
        <button type="button" :disabled="disabled || company.id === selectedId || company.id === excludedId" @click="emit('select', company)">
          {{ company.id === selectedId ? '선택됨' : company.id === excludedId ? '다른 항목에 선택됨' : actionLabel }}
        </button>
      </li>
    </ul>
  </div>
</template>

<style scoped>
label { display: block; margin-bottom: 6px; font-weight: 600; }
.search-line, .search-results li { display: flex; align-items: center; gap: 10px; }
input { box-sizing: border-box; min-width: 0; flex: 1; padding: 8px 10px; min-height: 44px; border: 1px solid #c3d1e3; border-radius: 6px; font: inherit; }
button { flex-shrink: 0; min-height: 44px; padding: 8px 14px; border: 0; border-radius: 6px; background: #0b1f46; color: white; font: inherit; cursor: pointer; }
button:disabled { opacity: 0.55; cursor: default; }
.search-results { margin: 12px 0 0; padding: 0; list-style: none; }
.search-results li { justify-content: space-between; flex-wrap: wrap; border-top: 1px solid #e2e8f0; padding: 8px 0; }
.search-results small { display: block; margin-top: 3px; }
p, small { color: #475569; }
.error { color: #991b1b; }
</style>
