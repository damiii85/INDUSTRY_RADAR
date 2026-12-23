<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import { auth, authenticatedRequest } from '../auth'
import AnalysisLoading from './AnalysisLoading.vue'
import { preloadAnalysisImages } from './analysisLoadingSteps'

const props = defineProps({
  candidate: { type: Object, required: true },
  asOf: String,
  maxAsOf: String,
  dataVersion: String,
  companyMode: Boolean,
  peer: Object,
  initialYear: Number,
})
const emit = defineEmits(['update:asOf'])
const chatId = useId()
const endpoint = computed(() => props.companyMode ? '/api/radar/company-chat/' : '/api/radar/chat/')
const years = computed(() => [...new Set(props.candidate.years || [
  props.candidate.matched_year, ...(props.candidate.timeline || []).map(row => row.observed_year),
])].filter(Boolean).sort((left, right) => left - right))
const selectedYears = ref([])
const selectedYearLabel = computed(() => {
  const chosen = [...selectedYears.value].sort((left, right) => left - right)
  if (chosen.length < 2) return chosen[0] || '선택'
  if (chosen.every((year, index) => year === chosen[0] + index)) return `${chosen[0]}–${chosen.at(-1)}`
  return chosen.join(', ')
})
const draft = ref('')
const consent = ref(false)
const running = ref(false)
const messages = ref([])
const quota = ref(null)
const quotaEnabled = computed(() => quota.value && quota.value.enabled !== false)
const transcript = ref(null)
const composerInput = ref(null)
const yearDetails = ref(null)
const loadError = ref('')
let sequence = 0
let messageId = 0
let controller
onMounted(preloadAnalysisImages)
const canSend = computed(() => auth.user && !running.value && consent.value && draft.value.trim().length >= 2 && selectedYears.value.length > 0 && selectedYears.value.length <= 3)
const companyExamples = ref([])
let exampleSequence = 0
const examples = computed(() => props.companyMode ? companyExamples.value : [
  `${props.candidate.expansion_business}의 실제 공급·양산 근거는 무엇인가요?`,
  '계획과 실제 실행이 어떻게 다른가요?',
  '이 자료에서 확인할 수 없는 내용은 무엇인가요?',
])

watch(() => [props.companyMode, props.candidate.company_id, props.peer?.company_id, selectedYears.value.join(','), props.asOf, props.dataVersion, auth.user?.id], async () => {
  const current = ++exampleSequence
  companyExamples.value = []
  if (!props.companyMode || !auth.user || !selectedYears.value.length || selectedYears.value.length > 3) return
  try {
    const params = new URLSearchParams({ company_id: props.candidate.company_id, years: selectedYears.value.join(',') })
    if (props.peer) params.set('peer_id', props.peer.company_id)
    if (props.asOf) params.set('as_of', props.asOf)
    const result = await authenticatedRequest(`/api/radar/company-chat/?${params}`)
    if (current === exampleSequence) companyExamples.value = result.suggested_questions || []
  } catch {
    // Hide suggestions when evidence availability could not be checked.
  }
}, { immediate: true })

function fillDraft(question) {
  draft.value = question
  composerInput.value?.focus()
}

function openYearSelector() {
  yearDetails.value.open = true
  yearDetails.value.querySelector('summary').focus()
}

function closeYearSelector(event) {
  if (!yearDetails.value.open) return
  event.stopPropagation()
  yearDetails.value.open = false
  yearDetails.value.querySelector('summary').focus()
}

function updateAsOf(event) {
  const { value, validity } = event.target
  if (value && validity.valid) emit('update:asOf', value)
  else event.target.value = props.asOf
}

async function scrollToLatest() {
  await nextTick()
  if (transcript.value) transcript.value.scrollTop = transcript.value.scrollHeight
}

async function refreshQuota() {
  const owner = auth.user?.id
  if (!owner) return
  try {
    const status = await authenticatedRequest('/api/radar/chat/')
    if (auth.user?.id === owner) { quota.value = status.quota; loadError.value = '' }
  } catch { if (auth.user?.id === owner) loadError.value = '질문 이용 상태를 불러오지 못했습니다.' }
}

function resetConversation() {
  ++sequence
  controller?.abort()
  messages.value = []
  draft.value = ''
  consent.value = false
  running.value = false
  if (transcript.value) transcript.value.scrollTop = 0
}

async function send() {
  if (!canSend.value) return
  const current = ++sequence
  controller = new AbortController()
  const question = draft.value.trim()
  const previousQuestions = messages.value.filter(message => message.role === 'user').slice(-3).map(message => message.text)
  messages.value.push({ id: ++messageId, role: 'user', text: question })
  draft.value = ''
  running.value = true
  scrollToLatest()
  try {
    const result = await authenticatedRequest(endpoint.value, { method: 'POST', signal: controller.signal, body: {
      company_id: props.candidate.company_id,
      ...(props.peer ? { peer_id: props.peer.company_id } : {}),
      ...(!props.companyMode ? { case_id: props.candidate.case_id } : {}),
      years: [...selectedYears.value].sort(), as_of: props.asOf,
      question, previous_questions: previousQuestions, external_ai_consent: consent.value,
    } })
    if (current === sequence) messages.value.push({ id: ++messageId, role: 'assistant', result })
  } catch (failure) {
    if (current === sequence && failure.name !== 'AbortError') messages.value.push({ id: ++messageId, role: 'assistant', error: failure.message || '답변을 확인하지 못했습니다. 자동 재시도하지 않습니다.' })
  } finally {
    if (current === sequence) { running.value = false; await scrollToLatest(); refreshQuota() }
  }
}

function composerKey(event) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); send() }
}

function sourceKey(proof) {
  return `${proof.source_id ?? proof.source_block_id}:${proof.excerpt?.start ?? proof.start}:${proof.excerpt?.end ?? proof.end}`
}

function sourcesFor(result) {
  const sources = []
  for (const claim of result.claims || []) {
    const key = sourceKey(claim.citation)
    let source = sources.find(item => item.key === key)
    if (!source) { source = { key, proof: claim.citation, quotes: [] }; sources.push(source) }
    if (!source.quotes.includes(claim.citation.quote)) source.quotes.push(claim.citation.quote)
  }
  return sources
}

function sourceNumber(result, proof) {
  return sourcesFor(result).findIndex(source => source.key === sourceKey(proof)) + 1
}

function excerptSegments(source) {
  const excerpt = source.proof.excerpt
  const text = excerpt ? excerpt.before + excerpt.highlight + excerpt.after : source.proof.quote
  const intervals = source.quotes.map(quote => {
    const start = text.indexOf(quote)
    return { start, end: start + quote.length }
  }).filter(item => item.start >= 0).sort((a, b) => a.start - b.start)
  const merged = []
  for (const interval of intervals) {
    const previous = merged[merged.length - 1]
    if (previous && interval.start <= previous.end) previous.end = Math.max(previous.end, interval.end)
    else merged.push({ ...interval })
  }
  const segments = []
  let offset = 0
  for (const interval of merged) {
    if (interval.start > offset) segments.push({ text: text.slice(offset, interval.start), highlighted: false })
    segments.push({ text: text.slice(interval.start, interval.end), highlighted: true })
    offset = interval.end
  }
  if (offset < text.length) segments.push({ text: text.slice(offset), highlighted: false })
  return segments
}

function revealSources(id) {
  const element = document.getElementById(`${chatId}-sources-${id}`)
  if (element) { element.open = true; nextTick(() => element.scrollIntoView({ behavior: 'smooth', block: 'nearest' })) }
}

watch(() => [props.candidate.company_id, props.peer?.company_id, props.candidate.case_id, props.dataVersion, auth.user?.id], () => {
  selectedYears.value = props.initialYear && years.value.includes(props.initialYear) ? [props.initialYear] : years.value.slice(-3)
  resetConversation()
  refreshQuota()
}, { immediate: true })
watch(() => [props.asOf, selectedYears.value.join(',')], resetConversation)
onBeforeUnmount(() => { ++sequence; controller?.abort() })
</script>

<template>
  <div class="evidence-chat">
    <header class="chat-context">
      <div class="chat-scope-summary" aria-label="현재 AI 검색 범위">
        <div class="scope-mode-line">
          <span class="scope-mode-badge" :class="{ comparison: peer }">{{ peer ? '두 기업 비교' : companyMode ? '단일 기업 조회' : '선택 사례 조회' }}</span>
          <p>{{ peer ? '아래 두 기업의 공시·재무 자료를 함께 검색합니다.' : companyMode ? '아래 기업 한 곳의 공시·재무 자료를 검색합니다.' : '선택한 사례에 연결된 공시 근거를 검색합니다.' }}</p>
        </div>
        <div class="scope-companies" :class="{ paired: peer }">
          <div class="scope-company">
            <span>{{ peer ? '우리 기업 · 비교 기준' : '검색 대상 기업' }}</span>
            <strong>{{ candidate.company_name }}</strong>
          </div>
          <span v-if="peer" class="scope-pair-arrow" aria-hidden="true">↔</span>
          <div v-if="peer" class="scope-company">
            <span>분석 대상 기업</span>
            <strong>{{ peer.company_name }}</strong>
          </div>
        </div>
        <p v-if="!companyMode" class="scope-case-name">선택 사례 · {{ candidate.expansion_business }}</p>
      </div>
      <slot name="scope-control" />
      <details ref="yearDetails" class="year-picker" @keydown.esc="closeYearSelector">
        <summary class="scope-control">사업연도 {{ selectedYearLabel }}</summary>
        <fieldset class="chat-years" :disabled="running">
          <legend>공시 사업연도 · 최대 3개</legend>
          <label v-for="year in years" :key="year">
            <input v-model="selectedYears" type="checkbox" :value="year" :disabled="selectedYears.length >= 3 && !selectedYears.includes(year)" />
            {{ year }}년
          </label>
        </fieldset>
      </details>
      <label v-if="maxAsOf" class="scope-control date-control">
        기준일 <input :value="asOf" type="date" :max="maxAsOf" :disabled="running" required @change="updateAsOf" />
      </label>
      <span v-else class="scope-control">기준일 {{ asOf }}</span>
      <button class="clear-chat" type="button" :disabled="running || !messages.length" @click="resetConversation">새 대화</button>
    </header>
    <div ref="transcript" class="transcript">
      <div class="chat-welcome">
        <span class="message-speaker">Industry Radar</span>
        <div class="message-bubble">
          <p v-if="peer">{{ candidate.company_name }}와 {{ peer.company_name }}의 공시·재무 자료를 각각 검색해 비교해 드려요. ‘우리 기업’은 {{ candidate.company_name }}를 뜻해요. 같은 연도·회계 기준인지 확인하고, 한쪽 근거가 부족하면 구분해 알려드려요.</p>
          <p v-else-if="companyMode">안녕하세요. {{ candidate.company_name }}의 공시와 재무 자료에서 답을 찾아드려요.</p>
          <p v-else>안녕하세요. {{ candidate.company_name }}의 ‘{{ candidate.expansion_business }}’ 공시 근거에서 답을 찾아드려요.</p>
          <dl class="chat-guide">
            <div><dt>외부 전송</dt><dd>질문, 최근 질문 최대 3개, 검색된 공시 발췌를 외부 AI에 보내요. 회원 회사 소개와 이전 AI 답변은 보내지 않아요.</dd></div>
            <div><dt>검색 범위</dt><dd>{{ peer ? '선택한 연도·기준일에서 기업별 최대 5개, 총 10개 근거를 검색해요. 한쪽 자료가 없으면 전체 비교를 완료하지 않아요.' : companyMode ? '수집된 공시 본문과 검증된 재무 수치를 검색해요.' : '선택한 사례에 연결된 승인 공시 발췌를 검색해요.' }}</dd></div>
            <div><dt>답변 확인</dt><dd>답변은 공시 원문과 함께 확인해 주세요. 미래 실적이나 성공 확률은 예측하지 않아요.</dd></div>
            <div><dt>대화 보관</dt><dd>검색 범위를 바꾸거나 새로고침하면 대화가 지워져요.</dd></div>
          </dl>
          <label v-if="auth.user" class="chat-consent">
            <input v-model="consent" type="checkbox" :disabled="running" />
            질문과 관련 공시 발췌의 외부 AI 전송에 동의합니다.
          </label>
        </div>
        <div v-if="auth.user" class="example-questions">
          <button v-for="example in examples" :key="example" type="button" :disabled="running" @click="fillDraft(example)">{{ example }}</button>
        </div>
      </div>
      <div class="conversation" role="log" aria-label="공시 근거 대화" :aria-busy="running">
        <article v-for="message in messages" :key="message.id" class="chat-message" :class="message.role">
          <span :class="message.role === 'user' ? 'sr-only' : 'message-speaker'">{{ message.role === 'user' ? '나' : 'Industry Radar' }}</span>
          <div class="message-bubble">
            <p v-if="message.role === 'user'">{{ message.text }}</p>
            <p v-else-if="message.error" role="alert" class="chat-error">{{ message.error }}</p>
            <template v-else>
              <p v-if="message.result.unknown" class="answer-label">{{ message.result.answer }}</p>
              <p v-for="missing in message.result.missing_data || []" :key="missing" class="source-guide" role="status">{{ missing }}</p>
              <p v-for="note in message.result.comparison_notes || []" :key="note" class="source-guide">비교 기준 안내 · {{ note }}</p>
              <div v-for="(claim, index) in message.result.claims" :key="index" class="chat-claim">
                <p>{{ claim.statement }} <button type="button" class="citation-reference" :aria-label="`답변 근거 ${sourceNumber(message.result, claim.citation)} 확인`" @click="revealSources(message.id)">[{{ sourceNumber(message.result, claim.citation) }}]</button></p>
              </div>
              <details v-if="sourcesFor(message.result).length" :id="`${chatId}-sources-${message.id}`" class="chat-source answer-sources">
                <summary>답변 근거와 공시 출처 확인 <span class="source-count">{{ sourcesFor(message.result).length }}개</span></summary>
                <p class="source-guide">강조한 부분이 직접 근거예요. 공시 발췌와 재무 수치 요약을 구분해 표시합니다.</p>
                <article v-for="(source, sourceIndex) in sourcesFor(message.result)" :key="source.key" class="source-card">
                  <div class="source-title">[{{ sourceIndex + 1 }}] {{ source.proof.company_name || candidate.company_name }} · {{ source.proof.fiscal_year }}년 공시</div>
                  <p v-if="source.proof.source_kind === 'financial'" class="source-section">재무 수치 및 계산 지표 · 아래 내용은 원문 문장이 아닌 검증된 수치의 요약입니다.</p>
                  <p v-if="source.proof.source_kind === 'operating'" class="source-section">공시 표의 검증 지표 · 원문 표에서 확인한 항목·금액·단위·산정 범위의 요약입니다.</p>
                  <p v-if="source.proof.section_path?.length" class="source-section">{{ source.proof.section_path.join(' › ') }}</p>
                  <blockquote><span v-if="source.proof.excerpt?.leading_omitted">… </span><template v-for="(segment, segmentIndex) in excerptSegments(source)" :key="segmentIndex"><mark v-if="segment.highlighted">{{ segment.text }}</mark><span v-else>{{ segment.text }}</span></template><span v-if="source.proof.excerpt?.trailing_omitted"> …</span></blockquote>
                  <a :href="source.proof.source_url" target="_blank" rel="noopener noreferrer">공시 전체 보기 ↗</a>
                </article>
              </details>
              <p class="message-meta">관련 발췌 {{ message.result.retrieval.returned_chunks }}개 검색<span v-if="message.result.cache_hit"> · 저장된 답변</span></p>
              <p v-for="item in message.result.retrieval.per_company || []" :key="item.company_id" class="message-meta">{{ item.company_name }}: 관련 발췌 {{ item.returned_chunks }}개</p>
              <div v-if="!running && message === messages[messages.length - 1]" class="followup-prompts">
                <button v-if="message.result.unknown" type="button" @click="openYearSelector">검색 연도 변경</button>
                <template v-else>
                  <button type="button" @click="fillDraft('이 내용은 계획인가요, 실제 실행인가요?')">계획과 실제 실행 구분하기</button>
                  <button type="button" @click="fillDraft('이 자료에서 더 확인해야 할 점은 무엇인가요?')">더 확인할 점 물어보기</button>
                </template>
              </div>
            </template>
          </div>
        </article>
        <AnalysisLoading v-if="running" compact message="공시에서 답의 근거를 찾고 있어요" />
      </div>
    </div>
    <div v-if="auth.user" class="chat-footer">
      <div v-if="quotaEnabled || !selectedYears.length || loadError" class="composer-status">
        <p v-if="quotaEnabled">오늘 새 질문 {{ quota.used }} / {{ quota.limit }}회</p>
        <p v-if="!selectedYears.length" role="status">공시 연도를 1~3개 선택해 주세요.</p>
        <p v-if="loadError" role="alert">{{ loadError }} <button type="button" @click="refreshQuota">다시 확인</button></p>
      </div>
      <form class="composer" @submit.prevent="send">
        <label class="sr-only" :for="`${chatId}-input`">공시에 질문하기</label>
        <textarea :id="`${chatId}-input`" ref="composerInput" v-model="draft" :disabled="running" rows="2" maxlength="500" placeholder="궁금한 점을 입력하세요" @keydown="composerKey"></textarea>
        <button type="submit" class="send-chat" :disabled="!canSend">{{ running ? '답변 중…' : '보내기' }}</button>
      </form>
    </div>
    <p v-else class="chat-footer"><a href="/login">로그인</a> 후 질문할 수 있습니다.</p>
  </div>
</template>

<style scoped>
.evidence-chat {
  --chat-border: #d6e0ed;
  --chat-accent: #214f88;
  --chat-muted: #596d89;
  --chat-padding: clamp(14px, 3vw, 28px);
  min-width: 0;
  border: 1px solid var(--chat-border);
  border-radius: 17px;
  background: #fff;
  color: #142846;
}

.chat-context {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: clamp(12px, 2vw, 18px) var(--chat-padding);
  border-bottom: 1px solid #e2e8f1;
}

.chat-scope-summary { flex-basis: 100%; min-width: 0; }
.scope-mode-line { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin-bottom: 12px; }
.scope-mode-line p, .scope-case-name { margin: 0; color: #52647b; font-size: 13px; line-height: 1.6; }
.scope-mode-badge { padding: 4px 10px; border-radius: 6px; background: #edf1f6; color: #415471; font-size: 13px; font-weight: 700; }
.scope-mode-badge.comparison { background: #214f88; color: white; }
.scope-companies { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; }
.scope-companies.paired { grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); }
.scope-company { min-width: 0; padding: 12px 14px; border: 1px solid #d8e3f1; border-radius: 9px; background: #f7faff; }
.scope-company span { display: block; margin-bottom: 5px; color: #52647b; font-size: 12px; }
.scope-company strong { display: block; overflow-wrap: anywhere; line-height: 1.5; font-size: 15px; }
.scope-pair-arrow { align-self: center; color: #52647b; }
.scope-case-name { margin-top: 8px; }

.scope-control,
.chat-context :deep(.chat-scope-select) {
  box-sizing: border-box;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 42px;
  min-width: 0;
  max-width: 100%;
  padding: 8px 12px;
  border: 1px solid #c5d3e5;
  border-radius: 8px;
  background: #fff;
  color: inherit;
  font: inherit;
  font-size: 14px;
  line-height: 1.4;
}

strong.scope-control,
.chat-context :deep(.chat-scope-select) { font-weight: 700; }
strong.scope-control { overflow-wrap: anywhere; }
.chat-context :deep(.chat-scope-select) { width: auto; }
.date-control { white-space: nowrap; }
.date-control input {
  min-width: 0;
  padding: 0;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
}

.year-picker { position: relative; min-width: 0; max-width: 100%; }
.year-picker summary { cursor: pointer; list-style: none; }
.year-picker summary::-webkit-details-marker { display: none; }
.year-picker summary::after {
  content: '';
  width: 6px;
  height: 6px;
  margin-top: -3px;
  border: solid currentColor;
  border-width: 0 1.5px 1.5px 0;
  transform: rotate(45deg);
}

.chat-years {
  position: absolute;
  inset: calc(100% + 8px) auto auto 0;
  z-index: 2;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 2px 10px;
  box-sizing: border-box;
  width: min(212px, calc(100vw - 44px));
  max-height: 240px;
  overflow-y: auto;
  min-inline-size: 0;
  margin: 0;
  padding: 4px 12px 10px;
  border: 1px solid var(--chat-border);
  border-radius: 8px;
  background: white;
  box-shadow: 0 8px 20px rgb(22 45 74 / 12%);
  font-size: 13px;
}

.chat-years legend { padding: 0 4px; background: white; color: var(--chat-muted); }
.chat-years label { display: flex; align-items: center; gap: 5px; min-height: 36px; white-space: nowrap; }
.chat-years input, .chat-consent input { accent-color: var(--chat-accent); }
.clear-chat { margin-inline-start: auto; padding-inline: 8px; border: 0; color: var(--chat-accent); font-weight: 700; }

.transcript {
  box-sizing: border-box;
  max-height: min(700px, 72vh);
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: var(--chat-padding);
  background: #f4f7fb;
  scrollbar-color: #b8c8dc transparent;
}

.chat-welcome, .chat-message.assistant { width: min(85%, 920px); }
.conversation { display: grid; gap: clamp(18px, 3vw, 26px); }
.conversation:not(:empty) { margin-top: clamp(18px, 3vw, 26px); }
.chat-message { min-width: 0; }
.chat-message.user { justify-self: end; max-width: 80%; }
.message-speaker {
  display: block;
  margin-bottom: 7px;
  color: var(--chat-muted);
  font-size: 13px;
  font-weight: 700;
}

.message-bubble {
  padding: clamp(13px, 2.4vw, 22px);
  border: 1px solid var(--chat-border);
  border-radius: 4px 17px 17px 17px;
  background: white;
  line-height: 1.7;
  overflow-wrap: anywhere;
}

.user .message-bubble {
  border-color: var(--chat-accent);
  border-radius: 17px 4px 17px 17px;
  background: var(--chat-accent);
  color: #fff;
}

.message-bubble p { margin: 0; white-space: pre-wrap; }
.answer-label { font-weight: 700; }
.chat-claim + .chat-claim { margin-top: 10px; }
.chat-error { color: #873d35; }
.message-bubble .message-meta { margin-top: 10px; color: var(--chat-muted); font-size: 13px; }

.chat-guide { margin: 14px 0 0; }
.chat-guide > div {
  display: grid;
  grid-template-columns: minmax(5em, 0.19fr) 1fr;
  gap: 8px;
  padding-block: 10px;
  border-top: 1px solid #e2e8f1;
  font-size: 14px;
}

.chat-guide dt { font-weight: 700; }
.chat-guide dd { margin: 0; }
.chat-consent {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px solid #e2e8f1;
  color: var(--chat-accent);
  font-size: 14px;
  font-weight: 700;
}
.chat-consent input { flex: 0 0 auto; margin: 5px 0 0; }

button { min-height: 38px; padding: 7px 12px; border-radius: 8px; background: white; font: inherit; cursor: pointer; }
button:disabled { opacity: .5; cursor: not-allowed; }
button:focus-visible, summary:focus-visible, input:focus-visible, a:focus-visible,
.chat-context :deep(select:focus-visible) { outline: 2px solid #5682b8; outline-offset: 2px; }

.example-questions, .followup-prompts { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.example-questions button, .followup-prompts button {
  max-width: 100%;
  border: 1px solid #a7bfdd;
  border-radius: 999px;
  color: var(--chat-accent);
  font-size: 14px;
  overflow-wrap: anywhere;
  text-align: left;
}
.example-questions button:hover:enabled, .followup-prompts button:hover:enabled, .clear-chat:hover:enabled { background: #edf4fc; }

.chat-footer { margin: 0; padding: 14px var(--chat-padding); }
.composer-status { margin-bottom: 8px; color: var(--chat-muted); font-size: 13px; }
.composer-status p { margin: 0 0 4px; }
.composer-status button { min-height: 28px; padding: 2px 6px; border: 0; color: var(--chat-accent); text-decoration: underline; }
.composer {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  margin: 0;
  padding: 8px;
  border: 2px solid var(--chat-accent);
  border-radius: 12px;
}
.composer:focus-within { outline: 2px solid #c0d6f0; outline-offset: 2px; }
.composer textarea {
  box-sizing: border-box;
  flex: 1;
  min-width: 0;
  min-height: 42px;
  padding: 9px 4px;
  border: 0;
  resize: vertical;
  outline: 0;
  background: white;
  color: inherit;
  font: inherit;
  line-height: 1.45;
}
.composer textarea::placeholder { color: #657a95; }
.send-chat {
  flex-shrink: 0;
  min-height: 42px;
  padding-inline: clamp(10px, 2vw, 17px);
  border: 0;
  background: var(--chat-accent);
  color: #fff;
  font-weight: 700;
  white-space: nowrap;
}

.answer-sources {
  margin-top: 14px;
  padding: 10px 12px;
  border: 1px solid var(--chat-border);
  border-radius: 8px;
  background: #f7faff;
  font-size: 13px;
}
.answer-sources summary { color: var(--chat-accent); cursor: pointer; }
.source-count, .message-bubble .source-guide, .message-bubble .source-section { color: var(--chat-muted); }
.source-count { margin-left: 4px; white-space: nowrap; }
.message-bubble .source-guide { margin: 8px 0; }
.source-card { padding: 10px 0; border-top: 1px solid var(--chat-border); }
.source-title { font-weight: 700; }
.source-card blockquote { margin: 10px 0; padding-left: 10px; border-left: 2px solid #aac2e0; }
.source-card a { color: var(--chat-accent); }
.source-card mark { background: #fff0b8; color: inherit; }
.citation-reference {
  min-height: 0;
  padding: 0 3px;
  border: 0;
  background: #eaf2fc;
  color: var(--chat-accent);
  font-size: 12px;
  vertical-align: super;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

@media (max-width: 600px) {
  .transcript { max-height: min(570px, 70vh); }
  .chat-welcome, .chat-message.assistant { width: 100%; }
  .chat-message.user { max-width: 90%; }
  .chat-guide > div { grid-template-columns: minmax(4.5em, auto) 1fr; }
  .chat-context { position: relative; gap: 6px; }
  .scope-control, .chat-context :deep(.chat-scope-select) { padding-inline: 8px; font-size: 13px; }
  .year-picker { position: static; }
  .chat-years { inset: calc(100% - 3px) auto auto var(--chat-padding); }
}

@media (max-width: 380px) {
  .chat-guide > div { grid-template-columns: 1fr; gap: 2px; }
}
</style>
