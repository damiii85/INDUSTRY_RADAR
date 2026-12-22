<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { auth, authenticatedRequest } from '../auth'
import AnalysisLoading from './AnalysisLoading.vue'
import { preloadAnalysisImages } from './analysisLoadingSteps'

const props = defineProps({ candidate: { type: Object, required: true }, asOf: String, dataVersion: String, companyMode: Boolean })
const endpoint = computed(() => props.companyMode ? '/api/radar/company-chat/' : '/api/radar/chat/')
const years = computed(() => props.candidate.years || [...new Set([
  props.candidate.matched_year, ...(props.candidate.timeline || []).map(row => row.observed_year),
])].filter(Boolean).sort())
const selectedYears = ref([])
const draft = ref('')
const consent = ref(false)
const running = ref(false)
const messages = ref([])
const quota = ref(null)
const transcript = ref(null)
const loadError = ref('')
let sequence = 0
let messageId = 0
let controller
onMounted(preloadAnalysisImages)
const canSend = computed(() => auth.user && !running.value && consent.value && draft.value.trim().length >= 2 && selectedYears.value.length > 0 && selectedYears.value.length <= 3)
const examples = computed(() => props.companyMode ? [
  '매출액과 매출 증가율은 어떻게 변했나요?',
  '매출원가와 원가율을 알려주세요.',
  '주요 제품과 연구개발 활동은 무엇인가요?',
] : [
  `${props.candidate.expansion_business}의 실제 공급·양산 근거는 무엇인가요?`,
  '계획과 실제 실행이 어떻게 다른가요?',
  '이 자료에서 확인할 수 없는 내용은 무엇인가요?',
])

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
  const element = document.getElementById(`answer-sources-${id}`)
  if (element) { element.open = true; nextTick(() => element.scrollIntoView({ behavior: 'smooth', block: 'nearest' })) }
}

watch(() => [props.candidate.company_id, props.candidate.case_id, props.asOf, props.dataVersion, auth.user?.id], () => {
  selectedYears.value = years.value.slice(-3)
  resetConversation()
  refreshQuota()
}, { immediate: true })
watch(() => selectedYears.value.join(','), resetConversation)
onBeforeUnmount(() => { ++sequence; controller?.abort() })
</script>

<template>
  <div class="evidence-chat">
    <header class="chat-context">
      <div><span class="context-label">현재 검색 범위</span><strong>{{ candidate.company_name }} · {{ candidate.expansion_business }}</strong></div>
      <button class="clear-chat" type="button" :disabled="running || !messages.length" @click="resetConversation">새 대화</button>
    </header>
    <fieldset class="chat-years" :disabled="running"><legend>공시 사업연도 · 최대 3개</legend>
      <label v-for="year in years" :key="year" :class="{ selected: selectedYears.includes(year) }"><input v-model="selectedYears" type="checkbox" :value="year" /> {{ year }}년</label>
    </fieldset>
    <p class="chat-note">기준일 {{ asOf }} · {{ companyMode ? '선택 기업의 수집된 공시 본문과 검증된 재무 수치에서 검색합니다. 미수집 자료와 검증되지 않은 표는 제외합니다.' : '선택한 사례의 승인 발췌에서 검색합니다.' }}</p>
    <div ref="transcript" class="transcript" role="log" aria-label="공시 근거 대화" aria-live="polite" :aria-busy="running">
      <div v-if="!messages.length" class="chat-welcome">
        <span class="assistant-avatar" aria-hidden="true">IR</span><h4>공시에서 궁금한 점을 물어보세요</h4>
        <p>찾은 근거로 답하고, 확인할 수 없는 내용은 구분해 드립니다.</p>
        <div class="example-questions"><button v-for="example in examples" :key="example" type="button" @click="draft = example">{{ example }}</button></div>
      </div>
      <article v-for="message in messages" :key="message.id" class="chat-message" :class="message.role">
        <span class="message-speaker"><span v-if="message.role !== 'user'" class="speaker-icon" aria-hidden="true">IR</span>{{ message.role === 'user' ? '나' : 'INDUSTRY RADAR' }}</span>
        <div class="message-bubble">
          <p v-if="message.role === 'user'">{{ message.text }}</p>
          <p v-else-if="message.error" role="alert" class="chat-error">{{ message.error }}</p>
          <template v-else>
            <span v-if="message.result.unknown" class="answer-label">선택 범위에서 확인 불가</span>
            <p v-if="message.result.unknown">{{ message.result.answer }}</p>
            <div v-for="(claim, index) in message.result.claims" :key="index" class="chat-claim">
              <p>{{ claim.statement }} <button type="button" class="citation-reference" :aria-label="`답변 근거 ${sourceNumber(message.result, claim.citation)} 확인`" @click="revealSources(message.id)">[{{ sourceNumber(message.result, claim.citation) }}]</button></p>
            </div>
            <details v-if="sourcesFor(message.result).length" :id="`answer-sources-${message.id}`" class="chat-source answer-sources">
              <summary>답변 근거와 공시 출처 확인 <span class="source-count">{{ sourcesFor(message.result).length }}개</span></summary>
              <p class="source-guide">강조한 부분이 직접 근거예요. 공시 발췌와 재무 수치 요약을 구분해 표시합니다.</p>
              <article v-for="(source, sourceIndex) in sourcesFor(message.result)" :key="source.key" class="source-card">
                <div class="source-title">[{{ sourceIndex + 1 }}] {{ source.proof.fiscal_year }}년 공시</div>
                <p v-if="source.proof.source_kind === 'financial'" class="source-section">재무 수치 및 계산 지표 · 아래 내용은 원문 문장이 아닌 검증된 수치의 요약입니다.</p>
                <p v-if="source.proof.section_path?.length" class="source-section">{{ source.proof.section_path.join(' › ') }}</p>
                <blockquote><span v-if="source.proof.excerpt?.leading_omitted">… </span><template v-for="(segment, segmentIndex) in excerptSegments(source)" :key="segmentIndex"><mark v-if="segment.highlighted">{{ segment.text }}</mark><span v-else>{{ segment.text }}</span></template><span v-if="source.proof.excerpt?.trailing_omitted"> …</span></blockquote>
                <a :href="source.proof.source_url" target="_blank" rel="noopener noreferrer">공시 전체 보기 ↗</a>
              </article>
            </details>
            <p class="message-meta">관련 발췌 {{ message.result.retrieval.returned_chunks }}개 검색<span v-if="message.result.cache_hit"> · 저장된 답변</span></p>
            <div v-if="!running && message === messages[messages.length - 1] && !message.result.unknown" class="followup-prompts">
              <button type="button" @click="draft = '이 내용은 계획인가요, 실제 실행인가요?'">계획과 실제 실행 구분하기</button>
              <button type="button" @click="draft = '이 자료에서 더 확인해야 할 점은 무엇인가요?'">더 확인할 점 물어보기</button>
            </div>
          </template>
        </div>
      </article>
      <AnalysisLoading v-if="running" compact message="공시에서 답의 근거를 찾고 있어요" />
    </div>
    <template v-if="auth.user">
      <div class="composer">
        <label class="sr-only" :for="`chat-input-${candidate.case_id}`">공시에 질문하기</label>
        <textarea :id="`chat-input-${candidate.case_id}`" v-model="draft" :disabled="running" rows="2" maxlength="500" placeholder="공시에 대해 질문해 보세요" @keydown="composerKey"></textarea>
        <div class="composer-actions"><span>Enter 전송 · Shift+Enter 줄바꿈 <span class="draft-count">{{ draft.length }}/500</span></span><button type="button" class="send-chat" :disabled="!canSend" @click="send">{{ running ? '답변 중…' : '질문 보내기' }} <span aria-hidden="true">↑</span></button></div>
      </div>
      <label class="chat-consent"><input v-model="consent" type="checkbox" :disabled="running" /> 질문·최근 질문 최대 3개와 검색된 공개 공시 발췌를 외부 AI에 전송하는 데 동의합니다. 회원 회사 소개와 이전 AI 답변은 보내지 않습니다.</label>
      <p class="chat-note">대화는 현재 화면에서만 유지됩니다. 범위를 바꾸거나 새로고침하면 초기화됩니다. 이전 질문은 맥락 참고용이며 답변 근거는 매번 공시에서 찾습니다.</p>
      <p v-if="quota && quota.enabled !== false" class="chat-note">오늘 새 질문 {{ quota.used }} / {{ quota.limit }}회 · 동일 조건의 완료 답변은 재사용합니다. 실패한 호출도 횟수에 포함될 수 있습니다.</p>
      <p v-if="selectedYears.length > 3 || !selectedYears.length" role="alert">공시 연도를 1~3개 선택해 주세요.</p>
      <p v-if="loadError" role="alert">{{ loadError }} <button type="button" @click="refreshQuota">다시 확인</button></p>
    </template>
    <p v-else class="chat-note"><a href="/login">로그인</a> 후 질문할 수 있습니다.</p>
    <p class="chat-note">답변과 원문을 함께 확인해 주세요. 미래 실적·성공 확률은 예측하지 않으며 인용 검증이 의미 정확성을 보장하지는 않습니다.</p>
  </div>
</template>

<style scoped>
.evidence-chat { min-width: 0; color: #142846; }
.chat-context { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 18px 0; }
.chat-context strong { display: block; line-height: 1.7; font-size: 15px; }
.context-label { display: block; color: #5a7090; font-size: 12px; margin-bottom: 4px; }
.chat-years { display: flex; flex-wrap: wrap; gap: 8px; margin: 0; padding: 12px 0; border: 0; font-size: 13px; }
.chat-years legend { padding: 0; margin-bottom: 4px; color: #52647b; font-size: 12px; font-weight: 600; }
.chat-years label { display: inline-flex; align-items: center; gap: 7px; padding: 8px 12px; border: 1px solid #dce5ef; border-radius: 9px; background: white; color: #60738b; cursor: pointer; }
.chat-years label.selected { border-color: #93b0d3; background: #edf4fd; color: #173e6b; font-weight: 600; }
.chat-years input { margin: 0; accent-color: #244f82; }
.chat-years label:focus-within { outline: 2px solid #759dcc; outline-offset: 2px; }
.chat-note { font-size: 12px; line-height: 1.8; color: #5a7090; overflow-wrap: anywhere; }
.transcript { min-height: 300px; max-height: 560px; overflow-y: auto; padding: 24px; border: 1px solid #e5ebf3; border-radius: 16px; background: #f7f9fc; overscroll-behavior: contain; scrollbar-width: thin; scrollbar-color: #c4d1e1 transparent; }
.chat-welcome { padding: 16px 0; text-align: center; }.chat-welcome h4 { margin: 12px 0 8px; font-size: 20px; }.chat-welcome p { font-size: 14px; line-height: 1.8; color: #52647b; }
.assistant-avatar { display: inline-flex; width: 42px; height: 42px; align-items: center; justify-content: center; border-radius: 12px; background: #163a68; color: white; font-weight: 700; }
.example-questions { display: grid; gap: 8px; margin-top: 20px; }.example-questions button { text-align: left; line-height: 1.6; border: 1px solid #d8e2ef; background: white; color: #2b4c74; }
.chat-message { margin: 24px 0; max-width: min(88%, 760px); }.chat-message.user { width: fit-content; max-width: min(80%, 640px); margin-left: auto; }.message-speaker { display: flex; align-items: center; gap: 7px; margin: 0 2px 9px; font-size: 11px; font-weight: 700; color: #60738b; }.user .message-speaker { justify-content: flex-end; }
.speaker-icon { display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 24px; border-radius: 8px; background: #173e6b; color: white; font-size: 10px; }
.message-bubble { padding: 18px 20px; border-radius: 4px 16px 16px; border: 1px solid #e0e7f0; background: white; box-shadow: 0 2px 5px rgb(24 53 88 / 3%); font-size: 14px; }.user .message-bubble { background: #193f6d; color: white; border-color: #193f6d; border-radius: 16px 4px 16px 16px; }
.message-bubble p { margin: 0; line-height: 1.9; white-space: pre-wrap; overflow-wrap: anywhere; }.answer-label { font-size: 11px; color: #526f91; }.chat-claim { margin-top: 10px; }.message-bubble .message-meta { margin-top: 12px; color: #718299; font-size: 11px; }
.chat-source { margin-top: 10px; border: 1px solid #e0e7f0; border-radius: 6px; padding: 9px 12px; background: #f9fbfe; font-size: 13px; }.chat-source summary { cursor: pointer; }.chat-source blockquote { margin: 12px 0; padding-left: 12px; border-left: 3px solid #c4d4e9; line-height: 1.9; overflow-wrap: anywhere; }.chat-source a { color: #245a95; }
.composer { margin-top: 16px; border: 1px solid #c8d6e7; border-radius: 14px; background: white; padding: 14px 16px; box-shadow: 0 4px 16px rgb(24 53 88 / 4%); }.composer:focus-within { border-color: #759dcc; box-shadow: 0 0 0 3px #edf3fc; }.composer textarea { box-sizing: border-box; width: 100%; min-width: 0; min-height: 66px; max-height: 220px; border: 0; resize: vertical; padding: 4px 0; font: inherit; font-size: 14px; line-height: 1.8; color: inherit; background: transparent; }.composer textarea:focus { outline: none; }
.draft-count { margin-left: 10px; font-variant-numeric: tabular-nums; }
.send-chat span { display: inline-flex; justify-content: center; align-items: center; margin-left: 6px; font-size: 18px; }
.send-chat:hover:enabled { background: #244f84; }
.evidence-chat button:focus-visible { outline: 2px solid #759dcc; outline-offset: 3px; }
.composer-actions { display: flex; align-items: center; justify-content: space-between; gap: 10px; }.composer-actions > span { font-size: 11px; color: #6a7f99; }.send-chat { background: #123761; color: white; border: 0; }.clear-chat { background: white; color: #3f5877; border: 1px solid #d3dfec; white-space: nowrap; }
button { min-height: 40px; padding: 9px 13px; border-radius: 7px; font: inherit; cursor: pointer; }button:disabled { opacity: .45; cursor: not-allowed; }.chat-consent { display: flex; gap: 8px; align-items: flex-start; font-size: 12px; line-height: 1.9; color: #52647b; margin-top: 14px; }.chat-consent input { margin-top: 5px; }.thinking { padding: 12px; font-size: 13px; color: #52647b; }.chat-error { color: #93453e; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0,0,0,0); }
.citation-reference { display: inline; min-height: 0; padding: 0 3px; border: 0; border-radius: 3px; background: #eef4fc; color: #356394; font-size: 11px; vertical-align: super; line-height: 1.5; }
.chat-source.answer-sources { margin-top: 18px; padding: 12px; background: #f7f9fc; }.answer-sources > summary { line-height: 1.8; color: #385a80; font-size: 12px; }.source-count { white-space: nowrap; color: #73849b; margin-left: 4px; }.message-bubble .source-guide { margin: 12px 0; color: #657a93; font-size: 12px; line-height: 1.8; }
.source-card { padding: 13px 0; border-top: 1px solid #e0e7f0; }.source-title { font-size: 12px; font-weight: 700; color: #3e5d81; }.message-bubble .source-section { margin-top: 4px; font-size: 11px; color: #708198; }.source-card mark { background: #fff0b8; color: #2b405b; padding: 1px 0; box-decoration-break: clone; -webkit-box-decoration-break: clone; }.chat-source .source-card blockquote { margin: 12px 0; padding-left: 10px; color: #5d7089; font-size: 13px; }
.followup-prompts { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 14px; }.followup-prompts button { min-height: 34px; padding: 6px 10px; background: white; border: 1px solid #dbe4ef; color: #4c6d92; font-size: 11px; }
@media (max-width: 480px) { .transcript { padding: 14px; max-height: 460px; }.chat-message { max-width: 100%; }.chat-message.user { max-width: 90%; }.message-bubble { padding: 14px; }.chat-welcome h4 { font-size: 18px; }.composer { padding: 12px; }.composer-actions > span { max-width: 140px; line-height: 1.7; }.draft-count { display: block; margin-left: 0; }.chat-context strong { font-size: 14px; } }
</style>
