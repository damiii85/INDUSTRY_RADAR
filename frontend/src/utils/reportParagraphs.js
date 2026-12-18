// Split Korean prose for reading without summarizing, deleting or rewriting facts.
export function reportParagraphs(text) {
  if (typeof text !== 'string') return []
  return text.split(/\n+/).flatMap(block => block.split(/(?<=[가-힣][.!?。])\s*/u))
    .map(block => block.trim()).filter(Boolean).map(text => {
      let heading = '사업 내용'
      if (/사업.{0,12}(구분|구성)/u.test(text)) heading = '사업 구성'
      else if (/부문.*(판매|수행|생산|공급|제공|운영)/u.test(text)) heading = '부문별 주요 활동'
      return { heading, text }
    })
}
