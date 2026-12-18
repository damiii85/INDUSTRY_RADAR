<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ANALYSIS_DISPLAY_MS } from '../utils/minimumDisplay'
import { analysisLoadingSteps, preloadAnalysisImages } from './analysisLoadingSteps'

const props = defineProps({
  minimumDuration: { type: Number, default: ANALYSIS_DISPLAY_MS },
  compact: Boolean,
  message: { type: String, default: '' },
})
const stepIndex = ref(0)
const paused = ref(false)
const step = computed(() => props.compact ? analysisLoadingSteps.at(-1) : analysisLoadingSteps[stepIndex.value])
const timelineDuration = analysisLoadingSteps.reduce((total, item) => total + item.duration, 0)
let startedAt = 0
let timer = null

function updateScene() {
  window.clearTimeout(timer)
  if (props.compact) return
  const elapsed = performance.now() - startedAt
  const scale = Math.max(1, props.minimumDuration) / timelineDuration
  let boundary = 0
  for (let index = 0; index < analysisLoadingSteps.length; index++) {
    boundary += analysisLoadingSteps[index].duration * scale
    if (elapsed < boundary || index === analysisLoadingSteps.length - 1) {
      stepIndex.value = index
      // Keep the final robot scene for requests that take longer than the timeline.
      timer = index < analysisLoadingSteps.length - 1
        ? window.setTimeout(updateScene, Math.max(0, boundary - elapsed)) : null
      return
    }
  }
}

function resumeScene() {
  if (!document.hidden) updateScene()
}

onMounted(() => {
  startedAt = performance.now()
  preloadAnalysisImages()
  updateScene()
  document.addEventListener('visibilitychange', resumeScene)
})
onBeforeUnmount(() => {
  window.clearTimeout(timer)
  document.removeEventListener('visibilitychange', resumeScene)
})
</script>

<template>
  <div class="analysis-loading" :class="{ 'is-paused': paused, 'is-compact': compact }" :data-scene="step.motion">
    <p class="sr-only" role="status">AI 분석 결과를 준비하고 있어요. 잠시만 기다려 주세요.</p>
    <div class="scene-stack">
      <Transition name="analysis-scene">
        <div :key="step.motion" class="analysis-scene">
          <div class="graphic-frame" aria-hidden="true">
            <img :src="step.image" alt="" width="512" height="512" decoding="async"
              class="scene-graphic" :class="`motion-${step.motion}`" />
          </div>
          <p class="scene-message">{{ message || step.message }}</p>
        </div>
      </Transition>
    </div>
    <div class="loading-dots" aria-hidden="true"><span></span><span></span><span></span></div>
    <button type="button" class="motion-control" :aria-pressed="paused" @click="paused = !paused">
      {{ paused ? '움직임 다시 켜기' : '움직임 멈추기' }}
    </button>
  </div>
</template>

<style scoped>
.analysis-loading { display: flex; flex-direction: column; align-items: center; padding: 36px 16px 24px; color: #142846; text-align: center; }
.scene-stack { display: grid; width: 100%; }
.analysis-scene { grid-area: 1 / 1; display: flex; flex-direction: column; align-items: center; gap: 20px; min-width: 0; }
.graphic-frame { display: grid; place-items: center; width: 264px; height: 264px; max-width: 100%; }
.scene-graphic { display: block; width: 100%; height: 100%; object-fit: contain; transform-origin: center; }
.scene-message { display: flex; align-items: center; justify-content: center; width: 100%; max-width: 400px; min-height: 64px; margin: 0; font-size: 22px; font-weight: 700; line-height: 1.5; letter-spacing: -.045em; word-break: keep-all; overflow-wrap: anywhere; }
.loading-dots { display: flex; gap: 6px; margin-top: 20px; height: 8px; }
.loading-dots span { width: 6px; height: 6px; border-radius: 50%; background: #6299eb; animation: loading-dot 1.2s ease-in-out infinite; }
.loading-dots span:nth-child(2) { animation-delay: .15s; }
.loading-dots span:nth-child(3) { animation-delay: .3s; }
.motion-control { margin-top: 18px; border: 0; padding: 6px 10px; background: transparent; color: #62738b; font: inherit; font-size: 12px; cursor: pointer; }
.motion-control:focus-visible { outline: 2px solid var(--header-navy, #0b1f46); outline-offset: 3px; border-radius: 4px; }
.analysis-scene-enter-active, .analysis-scene-leave-active { transition: opacity 250ms ease, transform 250ms ease; }
.analysis-scene-enter-from { opacity: 0; transform: translateY(7px) scale(.98); }
.analysis-scene-leave-to { opacity: 0; transform: translateY(-4px); }
.motion-report { animation: report-float 2.8s ease-in-out infinite; }
.motion-analysis { animation: analysis-search 3s ease-in-out infinite; }
.motion-radar { animation: radar-search 3.4s ease-in-out infinite; }
.motion-transition { animation: transition-grow 3s ease-in-out infinite; }
.motion-ai { animation: ai-bounce 2.4s ease-in-out infinite; }
@keyframes report-float { 0%,100% { transform: translateY(3px); } 50% { transform: translateY(-5px); } }
@keyframes analysis-search { 0%,100% { transform: translateX(-3px) scale(.985); } 50% { transform: translateX(3px) scale(1); } }
@keyframes radar-search { 0%,100% { transform: rotate(-2deg) scale(.985); } 50% { transform: rotate(2deg) scale(1); } }
@keyframes transition-grow { 0%,100% { transform: translateY(4px); } 50% { transform: translateY(-5px); } }
@keyframes ai-bounce { 0%,100% { transform: translateY(2px) scale(.99); } 50% { transform: translateY(-5px) scale(1.01); } }
@keyframes loading-dot { 0%,100% { opacity: .35; transform: translateY(0); } 50% { opacity: 1; transform: translateY(-2px); } }
.is-paused .scene-graphic, .is-paused .loading-dots span { animation-play-state: paused; }
.is-paused .analysis-scene { transition: none; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
.analysis-loading.is-compact { padding: 16px 8px; }
.is-compact .analysis-scene { gap: 4px; }
.is-compact .graphic-frame { width: 112px; height: 112px; }
.is-compact .scene-message { min-height: 44px; font-size: 15px; }
.is-compact .loading-dots { margin-top: 8px; }
.is-compact .motion-control { margin-top: 8px; }
@media (max-width: 560px) {
  .analysis-loading { padding: 28px 8px 20px; }
  .graphic-frame { width: 224px; height: 224px; }
  .analysis-scene { gap: 16px; }
  .scene-message { font-size: 19px; min-height: 60px; }
}
@media (prefers-reduced-motion: reduce) {
  .scene-graphic, .loading-dots span { animation: none; }
  .analysis-scene-enter-active, .analysis-scene-leave-active { transition: none; }
}
</style>
