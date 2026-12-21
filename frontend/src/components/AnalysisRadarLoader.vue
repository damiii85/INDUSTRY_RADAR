<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({
  mode: { type: String, default: 'analysis' },
  compact: Boolean,
  resultReady: Boolean,
})

const paused = ref(false)
const reducedMotion = ref(false)
const messageIndex = ref(0)
const messages = {
  analysis: {
    title: '우리 회사를 알아보고 있어요',
    status: '회사 특징을 분석하고 있어요.',
    lines: [
      '어떤 일을 잘하는 회사인지 살펴볼게요.',
      '지금 하는 일과 앞으로의 계획을 구분해 볼게요.',
      '사업 소개 속 작은 단서도 꼼꼼히 읽어볼게요.',
      '조금만 기다려 주세요. 차근차근 정리하고 있어요.',
    ],
  },
  compare: {
    title: 'AI 추천을 준비하고 있어요',
    status: '과거 기업과 확장 사례를 비교하고 있어요.',
    lines: [
      '우리 회사와 닮은 사업을 살펴볼게요.',
      '기업이 걸어온 길에서 참고할 단서를 찾아볼게요.',
      '작은 차이도 놓치지 않도록 꼼꼼히 살펴볼게요.',
      '조금만 기다려 주세요. 차근차근 정리하고 있어요.',
    ],
  },
  rag: {
    title: '공시에서 답을 찾고 있어요',
    status: '선택한 공시 근거로 답변을 준비하고 있어요.',
    lines: [
      '선택한 공시에서 답의 단서를 살펴볼게요.',
      '아는 건 근거와 함께, 모르는 건 솔직하게.',
      '계획과 실제 실행을 헷갈리지 않도록 살펴볼게요.',
      '조금만 기다려 주세요. 차근차근 정리하고 있어요.',
    ],
  },
}
const copy = computed(() => messages[props.mode] || messages.analysis)
const title = computed(() => props.resultReady
  ? (props.mode === 'compare' ? 'AI 추천 결과를 정리하고 있어요' : '회사 분석 결과를 정리하고 있어요')
  : copy.value.title)
const line = computed(() => props.resultReady ? '곧 결과를 보여드릴게요.' : copy.value.lines[messageIndex.value])
const status = computed(() => props.resultReady ? '결과가 도착해 화면을 준비하고 있어요.' : copy.value.status)
const still = computed(() => paused.value || reducedMotion.value)
let timer
let motionQuery

function updateMotion(event) {
  reducedMotion.value = event.matches
}

onMounted(() => {
  motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
  reducedMotion.value = motionQuery.matches
  motionQuery.addEventListener('change', updateMotion)
  timer = window.setInterval(() => {
    if (!still.value) messageIndex.value = (messageIndex.value + 1) % copy.value.lines.length
  }, 5500)
})

onBeforeUnmount(() => {
  window.clearInterval(timer)
  motionQuery?.removeEventListener('change', updateMotion)
})
</script>

<template>
  <div class="radar-loader" :class="{ 'is-still': still, 'is-compact': compact }">
    <div class="radar-scene" aria-hidden="true">
      <svg class="radar-illustration" viewBox="55 23 210 199" fill="none" focusable="false">
        <ellipse class="ground-shadow" cx="160" cy="211" rx="59" ry="8" fill="#D6EBE6" />
        <g class="radar-character">
          <path d="M135 187L131 204Q137 211 148 204L150 187M172 187L174 204Q184 211 190 203L185 186" fill="#7BD8C3" stroke="#245B59" stroke-width="3" stroke-linejoin="round" />
          <path class="antenna" d="M160 66V45" stroke="#245B59" stroke-width="4" stroke-linecap="round" />
          <circle cx="160" cy="37" r="7" fill="#F8CE72" stroke="#245B59" stroke-width="3" />
          <rect x="104" y="65" width="112" height="132" rx="46" fill="#91E5D1" stroke="#245B59" stroke-width="3" />
          <path d="M117 103C118 84 130 77 144 77" stroke="#CFF8EC" stroke-width="6" stroke-linecap="round" />
          <rect x="118" y="95" width="84" height="56" rx="24" fill="#F4FFFB" />
          <g class="radar-eyes" fill="#245B59">
            <ellipse cx="143" cy="118" rx="4.2" ry="6" />
            <ellipse cx="178" cy="118" rx="4.2" ry="6" />
          </g>
          <ellipse cx="132" cy="132" rx="7" ry="4" fill="#F6B6AF" opacity=".8" />
          <ellipse cx="190" cy="132" rx="7" ry="4" fill="#F6B6AF" opacity=".8" />
          <path d="M153 132Q160 139 167 132" stroke="#245B59" stroke-width="2.5" stroke-linecap="round" />
          <path d="M112 160Q94 154 92 143" stroke="#245B59" stroke-width="14" stroke-linecap="round" />
          <path d="M112 160Q94 154 92 143" stroke="#91E5D1" stroke-width="9" stroke-linecap="round" />
          <g class="held-document">
            <path d="M147 155L186 148Q192 147 193 153L200 185Q201 191 195 192L155 199Q150 200 149 194L143 162Q142 156 147 155Z" fill="#FFFEF8" stroke="#245B59" stroke-width="2.5" />
            <path d="M155 166L181 161M157 174L184 169M159 182L176 179" stroke="#AECDC3" stroke-width="3" stroke-linecap="round" />
            <path d="M181 149L185 165L190 161L195 163L192 150" fill="#F4CC77" />
          </g>
          <path d="M210 159Q220 178 200 182" stroke="#245B59" stroke-width="13" stroke-linecap="round" />
          <path d="M210 159Q220 178 200 182" stroke="#91E5D1" stroke-width="8" stroke-linecap="round" />
          <g class="magnifier">
            <path d="M100 137L111 150" stroke="#245B59" stroke-width="8" stroke-linecap="round" />
            <circle cx="91" cy="125" r="19" fill="#EFFCF8" fill-opacity=".92" stroke="#245B59" stroke-width="4" />
            <path d="M81 119Q84 114 90 114" stroke="white" stroke-width="4" stroke-linecap="round" />
          </g>
        </g>
      </svg>
    </div>

    <div class="radar-copy">
      <p class="radar-title">{{ title }}</p>
      <div class="message-space" aria-hidden="true">
        <Transition name="radar-message" mode="out-in">
          <p :key="resultReady ? 'result-ready' : `${mode}-${messageIndex}`" class="radar-message">{{ line }}</p>
        </Transition>
      </div>
      <span class="radar-status" role="status" aria-live="polite" aria-atomic="true">{{ status }}</span>
    </div>
    <button v-if="!reducedMotion" type="button" class="motion-control"
      :aria-pressed="paused" :aria-label="paused ? '레이더 애니메이션 다시 재생' : '레이더 애니메이션 일시 정지'"
      @click="paused = !paused">
      <svg v-if="!paused" viewBox="0 0 16 16" aria-hidden="true"><path d="M5 4V12M11 4V12" /></svg>
      <svg v-else viewBox="0 0 16 16" aria-hidden="true"><path d="M5 3L12 8L5 13Z" /></svg>
      <span>{{ paused ? '다시 재생' : '움직임 멈추기' }}</span>
    </button>
  </div>
</template>

<style scoped>
.radar-loader { position: relative; display: flex; flex-direction: column; align-items: center; gap: 0; overflow: hidden; margin: 20px 0; padding: 20px 24px 14px; border: 1px solid #e4eaf0; border-radius: 16px; background: #fbfcfd; color: #244e4a; text-align: center; }
.radar-scene { position: relative; width: 144px; max-width: 100%; flex-shrink: 0; margin-bottom: 12px; }
.radar-illustration { display: block; width: 100%; overflow: visible; }
.radar-character { animation: radar-bob 3.8s ease-in-out infinite; }
.radar-eyes { transform-box: fill-box; transform-origin: center; animation: radar-blink 6.4s infinite; }
.magnifier { transform-box: fill-box; transform-origin: 80% 90%; animation: radar-inspect 4.4s ease-in-out infinite; }
.radar-copy { min-width: 0; width: 100%; }
.radar-title { margin: 0; font-size: 18px; font-weight: 700; line-height: 1.5; letter-spacing: -.04em; text-wrap: balance; word-break: keep-all; overflow-wrap: anywhere; }
.message-space { display: grid; align-items: center; min-height: 44px; margin: 3px 0 0; }
.radar-message { margin: 0; font-size: 13px; line-height: 1.7; color: #5a766e; word-break: keep-all; overflow-wrap: anywhere; }
.radar-status { position: absolute; width: 1px; height: 1px; margin: -1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
.motion-control { display: inline-flex; align-items: center; justify-content: center; gap: 5px; min-height: 32px; margin: 7px 0 0; padding: 5px 9px; border: 1px solid transparent; border-radius: 8px; background: transparent; color: #52796e; font: inherit; font-size: 11px; cursor: pointer; }
.motion-control:hover { border-color: #c1ded2; background: #edf7f1; }
.motion-control:focus-visible { outline: 2px solid #245b59; outline-offset: 3px; }
.motion-control svg { width: 13px; height: 13px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round; }
.radar-message-enter-active, .radar-message-leave-active { transition: opacity .28s ease, transform .28s ease; }
.radar-message-enter-from { opacity: 0; transform: translateY(4px); }
.radar-message-leave-to { opacity: 0; transform: translateY(-4px); }
.is-compact { flex-direction: row; gap: 12px; padding: 12px 16px; border-radius: 16px; text-align: left; }
.is-compact .radar-scene { width: 64px; margin: 0; }
.is-compact .radar-title { font-size: 15px; }
.is-compact .radar-message { font-size: 12px; }
.is-compact .message-space { min-height: 42px; margin: 0 0 3px; }
.is-compact .motion-control { align-self: flex-start; flex-shrink: 0; min-width: 28px; margin: 0 -7px 0 0; padding: 5px; }
.is-compact .motion-control span { position: absolute; width: 1px; height: 1px; padding: 0; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
.is-still *, .is-still *::before, .is-still *::after { animation-play-state: paused !important; transition: none !important; }
@keyframes radar-bob { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-2px); } }
@keyframes radar-blink { 0%, 40%, 44%, 100% { transform: scaleY(1); } 42% { transform: scaleY(.1); } }
@keyframes radar-inspect { 0%, 100% { transform: rotate(-3deg); } 45%, 60% { transform: rotate(5deg) translate(1px, -1px); } }
@media (max-width: 480px) { .radar-loader { padding-inline: 16px; } .radar-scene { width: 128px; } .radar-title { font-size: 17px; } .is-compact { gap: 8px; padding: 12px; } .is-compact .radar-scene { width: 56px; } .is-compact .radar-copy { padding-right: 12px; } .is-compact .radar-title { font-size: 14px; } .is-compact .motion-control { position: absolute; top: 6px; right: 8px; margin: 0; } }
@media (prefers-reduced-motion: reduce) { .radar-loader *, .radar-loader *::before, .radar-loader *::after { animation: none !important; transition: none !important; } }
</style>
