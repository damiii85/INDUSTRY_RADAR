import { createApp, h, ref } from 'vue'
import Analysis from '../../src/components/MemberAnalysisPanel.vue'
import Recommendations from '../../src/components/CompanyRecommendations.vue'
import Loading from '../../src/components/AnalysisLoading.vue'
import RagChatPanel from '../../src/components/RagChatPanel.vue'
import { auth, requests, responses } from './auth'

window.__timers = new Set()
const schedule = window.setTimeout.bind(window)
const cancel = window.clearTimeout.bind(window)
window.setTimeout = (callback, delay, ...args) => {
  const timer = schedule(() => { window.__timers.delete(timer); callback(...args) }, delay)
  window.__timers.add(timer)
  return timer
}
window.clearTimeout = timer => { window.__timers.delete(timer); cancel(timer) }
const visible = ref(true)
const profile = ref({ version: 1 })
const company = ref(1)
window.__test = {
  auth, requests, responses,
  unmount: () => { visible.value = false },
  changeProfile: () => { profile.value = { version: 2 } },
  changeCompany: () => { company.value = 2 },
}
const standalone = new URLSearchParams(location.search).has('standalone')
createApp({ render: () => h('main', { style: 'max-width:900px;margin:auto;padding:16px' }, [
  h('h1', 'INDUSTRY RADAR'),
  standalone ? (visible.value ? h(Loading) : null) : (visible.value ? [
    h(Analysis, { profileVersion: profile.value }),
    h(Recommendations, { companyId: company.value }),
    h(RagChatPanel, { companyId: company.value }),
  ] : h('p', '페이지를 이동했어요.')),
]) }).mount('#app')
