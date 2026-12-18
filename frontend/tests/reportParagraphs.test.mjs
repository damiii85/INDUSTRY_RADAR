import { test } from 'node:test'
import assert from 'node:assert/strict'
import { reportParagraphs } from '../src/utils/reportParagraphs.js'

test('separates joined Korean sentences and retains every non-space character', () => {
  const source = '회사는 조선해양부문, 토건부문으로 사업을 구분하고 있습니다.조선해양부문은 선박을 판매하고 있으며, 토건부문은 공사를 수행하고 있습니다.'
  const paragraphs = reportParagraphs(source)
  assert.equal(paragraphs.length, 2)
  assert.deepEqual(paragraphs.map(item => item.heading), ['사업 구성', '부문별 주요 활동'])
  assert.equal(paragraphs.map(item => item.text).join('').replace(/\s/g, ''), source.replace(/\s/g, ''))
})

test('preserves numerical decimals, labels and product names', () => {
  const source = '1. 사업 내용\nLNG-FPSO 매출은 1,234.56억원입니다. 비중은 3.5%입니다.'
  const paragraphs = reportParagraphs(source)
  assert.equal(paragraphs.length, 3)
  assert.ok(paragraphs[1].text.includes('1,234.56억원'))
  assert.ok(paragraphs[2].text.includes('3.5%'))
})

test('keeps literal markup and handles missing or unpunctuated text', () => {
  assert.deepEqual(reportParagraphs(null), [])
  assert.deepEqual(reportParagraphs('   '), [])
  assert.equal(reportParagraphs('<script>untrusted</script> 원문')[0].text, '<script>untrusted</script> 원문')
})
