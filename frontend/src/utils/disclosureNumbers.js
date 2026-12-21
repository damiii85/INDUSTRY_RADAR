const integerFormat = new Intl.NumberFormat('ko-KR')

export function formatDisclosureNumber(value) {
  if (value == null || value === '') return '—'
  const text = String(value)
  if (!/^-?\d+(\.\d+)?$/.test(text)) return '확인 불가'
  const [integer, fraction = ''] = text.split('.')
  const remainder = fraction.replace(/0+$/, '')
  const whole = BigInt(integer)
  const sign = integer.startsWith('-') && whole === 0n && remainder ? '-' : ''
  return sign + integerFormat.format(whole) + (remainder ? `.${remainder}` : '')
}
