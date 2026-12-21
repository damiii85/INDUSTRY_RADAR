import report from '../assets/analysis-loading/step-01-report.webp'
import analysis from '../assets/analysis-loading/step-02-analysis.webp'
import radar from '../assets/analysis-loading/step-03-radar.webp'
import transition from '../assets/analysis-loading/step-04-transition.webp'
import ai from '../assets/analysis-loading/step-05-ai.webp'

export const analysisLoadingSteps = [
  { image: report, message: '기업의 발자취를 살펴보고 있어요', motion: 'report', duration: 1500 },
  { image: analysis, message: '기업의 핵심 사업을 분석하고 있어요', motion: 'analysis', duration: 1500 },
  { image: radar, message: '우리 기업과 닮은 기업을 찾고 있어요', motion: 'radar', duration: 1500 },
  { image: transition, message: '유사 기업의 사업 변화를 살펴보고 있어요', motion: 'transition', duration: 1500 },
  { image: ai, message: '새로운 사업 가능성을 찾고 있어요', motion: 'ai', duration: 1500 },
]

let preloading
export function preloadAnalysisImages() {
  if (typeof Image === 'undefined') return Promise.resolve([])
  if (!preloading) {
    preloading = Promise.allSettled(analysisLoadingSteps.map(({ image }) => {
      const resource = new Image()
      resource.src = image
      return resource.decode()
    }))
  }
  return preloading
}
