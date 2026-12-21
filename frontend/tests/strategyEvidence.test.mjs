import assert from 'node:assert/strict'
import test from 'node:test'
import { strategyEvidence } from '../src/utils/strategyEvidence.js'

test('partial JSON citations display labeled financial source values', () => {
  const source = { id: 'company-financial', text: JSON.stringify({
    scope: 'OFS', currency: 'KRW', revenue: '276963932884',
    cost_ratio_change_pp: '-2.71', cost_of_sales: null,
  }) }
  const evidence = strategyEvidence(source, '"scope": "OFS", "currency": "KRW"')
  assert.equal(evidence.quote, '')
  assert.equal(evidence.rows.find(row => row.key === 'scope').value, '별도')
  assert.equal(evidence.rows.find(row => row.key === 'revenue').value, '276,963,932,884 원')
  assert.equal(evidence.rows.find(row => row.key === 'cost_ratio_change_pp').value, '-2.71%p')
  assert.ok(!evidence.rows.some(row => row.key === 'cost_of_sales'))
})

test('ordinary filing quotes retain literal text and malformed metrics stay hidden', () => {
  const quote = '반도체 제조 및 판매를 영위합니다.'
  assert.deepEqual(strategyEvidence({ id: 'company-overview' }, quote), { rows: [], quote })
  const malformed = strategyEvidence({ id: 'peer-financial', text: '{bad' }, '{bad')
  assert.ok(!malformed.quote.includes('{bad'))
})
