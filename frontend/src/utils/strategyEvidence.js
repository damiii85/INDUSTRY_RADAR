import { formatDisclosureNumber } from './disclosureNumbers.js'

const financialFields = [
  ['scope', '회계 범위'], ['revenue', '매출액'], ['previous_revenue', '전기 매출액'],
  ['revenue_growth_percent', '전년 대비 매출'], ['cost_of_sales', '매출원가'],
  ['cost_ratio_percent', '매출원가율'], ['previous_cost_ratio_percent', '전기 매출원가율'],
  ['cost_ratio_change_pp', '원가율 변화'],
]

export function strategyEvidence(source, quote) {
  if (!source?.id?.endsWith('-financial')) return { rows: [], quote }
  let data
  try { data = JSON.parse(source.text) } catch { return { rows: [], quote: '재무 수치는 아래 공시 원문에서 확인할 수 있어요.' } }
  const rows = financialFields.filter(([key]) => data[key] != null).map(([key, label]) => {
    let value = formatDisclosureNumber(data[key])
    if (key === 'scope') value = data[key] === 'CFS' ? '연결' : data[key] === 'OFS' ? '별도' : '확인 필요'
    else if (key.endsWith('_percent')) value += '%'
    else if (key.endsWith('_pp')) value += '%p'
    else value += ` ${data.currency === 'KRW' ? '원' : data.currency || ''}`
    return { key, label, value }
  })
  return { rows, quote: '' }
}
