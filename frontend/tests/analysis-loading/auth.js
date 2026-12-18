import { reactive } from 'vue'

export const auth = reactive({ ready: true, user: { id: 7 } })
export const requests = []
export const responses = { analysis: { delay: 1000 }, compare: { delay: 1000 }, rag: { delay: 1000 } }
const analysis = { status: 'not_started', can_run: true, profile_hash: 'test-profile', quota: { enabled: false }, limitations: [] }
const prepared = {
  member: { status: 'ready_for_comparison', analysis_id: 1, profile_hash: 'test-profile' },
  catalog: { collected_reports: 13, approved_snapshots: 7, approved_cases: 7 },
  eligible_company_count: 7, explanation_quota: { enabled: false }, result: null,
}

export async function authenticatedRequest(path, options = {}) {
  const mode = path.includes('/recommendations/') ? 'compare' : path.includes('/chat/') ? 'rag' : 'analysis'
  const request = { mode, method: options.method || 'GET', started: performance.now(), aborted: false }
  requests.push(request)
  if (options.method !== 'POST') return structuredClone(mode === 'analysis' ? analysis : mode === 'rag'
    ? { today: '2026-12-18', quota: { enabled: false }, cases: [{ case_id: 1, company_id: 1, company_name: '검증용 기업', expansion_business: '로봇 부품', years: [2024] }] } : prepared)
  return new Promise((resolve, reject) => {
    const abort = () => {
      request.aborted = true
      window.clearTimeout(timer)
      reject(new DOMException('Request aborted', 'AbortError'))
    }
    const timer = window.setTimeout(() => {
      options.signal?.removeEventListener('abort', abort)
      request.finished = performance.now()
      if (responses[mode].fail) return reject(new Error('검증용 요청 실패'))
      resolve(mode === 'rag' ? { unknown: true, answer: '선택한 공시에서 확인할 수 없어요.', claims: [], retrieval: { returned_chunks: 0 } } : mode === 'analysis'
        ? { ...analysis, status: 'ready_for_comparison', can_run: false, profile_summary: {} }
        : { query: { as_of: '2026-12-18', candidate_years: [2024] }, results: [], unknown_novelty_results: [],
          similar_companies: [], excluded: [], suitability_summary: { status: 'no_cases' }, warnings: [], risk_cases: [] })
    }, responses[mode].delay)
    options.signal?.addEventListener('abort', abort, { once: true })
    if (options.signal?.aborted) abort()
  })
}
