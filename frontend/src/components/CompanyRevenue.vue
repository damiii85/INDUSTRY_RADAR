<script setup>
import { ref, watch } from 'vue'
import { apiRequest } from '../api'
const props = defineProps({ companyId: { type: Number, required: true } })
const data = ref(null)
const error = ref('')
let requestId = 0
watch(() => props.companyId, async (id) => {
  const current = ++requestId
  data.value = null
  error.value = ''
  try {
    const result = await apiRequest(`/api/companies/${id}/revenue-structures/`)
    if (current === requestId) data.value = result
  } catch (problem) {
    if (current === requestId) error.value = problem.message
  }
}, { immediate: true })
</script>

<template>
  <section class="revenue" aria-labelledby="revenue-heading">
    <h2 id="revenue-heading">과거와 현재의 매출 구조</h2>
    <p>어떤 사업이 매출을 담당했는지, 확장한 사업이 실제 매출로 확인되는지 살펴보세요.</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-else-if="!data" role="status">매출 근거를 불러오고 있습니다.</p>
    <p v-else-if="!data.results.length">공시의 부문별 매출 근거를 정리·검토하고 있습니다. 전체 매출 증가를 신사업 성과로 대신 표시하지 않습니다.</p>
    <template v-else>
      <article v-for="row in data.results" :key="row.id">
        <h3>{{ row.period_start }} ~ {{ row.period_end }}</h3>
        <p>{{ row.accounting_scope === 'consolidated' ? '연결' : '별도' }} · {{ row.classification_basis }} · {{ row.currency }} × {{ row.unit_multiplier }}</p>
        <div class="table-scroll"><table>
          <thead><tr><th>사업·제품 부문</th><th>공시 매출액</th><th>계산 비중</th><th>공시 비중</th></tr></thead>
          <tbody><tr v-for="segment in row.segments" :key="segment.label">
            <th>{{ segment.label }}</th><td>{{ segment.amount_precision === 'approximate' ? '약 ' : '' }}{{ segment.revenue }}</td>
            <td>{{ segment.calculated_share === null ? '확인 불가' : `${segment.calculated_share}%` }}</td>
            <td>{{ segment.reported_share === null ? '미기재' : `${segment.reported_share}%` }}</td>
          </tr></tbody>
        </table></div>
        <p v-if="row.dominant_segment">해당 분류의 최대 매출 부문: {{ row.dominant_segment }}</p>
        <p v-else>공개된 일부 부문만으로 주력 사업을 단정할 수 없습니다.</p>
        <a :href="row.source_url" target="_blank" rel="noopener noreferrer">매출 근거 공시</a>
      </article>
      <article v-for="comparison in data.comparisons" :key="`${comparison.before_id}:${comparison.after_id}`">
        <h3>같은 기준의 매출 변화</h3>
        <p v-if="!comparison.comparable">부문 연결이나 비교 기준을 추가로 확인해야 합니다.</p>
        <p v-for="item in comparison.segments" :key="item.comparable_key">{{ item.before_label }} → {{ item.after_label }}: {{ item.change_percent === null ? '증감률 계산 불가' : `${item.change_percent}% 변화` }}</p>
      </article>
      <p>{{ data.warning }}</p>
    </template>
  </section>
</template>

<style scoped>
.revenue { margin: 24px 0; padding: 24px; background: white; border: 1px solid #dbe3ef; border-radius: 12px; }
article { margin-top: 20px; }
.table-scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; }
th, td { padding: 10px; text-align: left; border-bottom: 1px solid #dbe3ef; }
</style>
