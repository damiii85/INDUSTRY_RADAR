import { test } from 'node:test'
import assert from 'node:assert/strict'
import { ANALYSIS_DISPLAY_MS, createMinimumDisplay } from '../../src/utils/minimumDisplay.js'

test('default presentation duration is 7500ms', () => {
  assert.equal(ANALYSIS_DISPLAY_MS, 7500)
})

test('fast success waits for the remaining duration and reuses one promise', async () => {
  const display = createMinimumDisplay(60)
  display.start()
  const started = performance.now()
  const result = display.finish()
  assert.equal(display.finish(), result)
  assert.equal(await result, true)
  assert.ok(performance.now() - started >= 45)
  display.cancel()
})

test('cancellation resolves old wait without publishing a result; restart works', async () => {
  const display = createMinimumDisplay(30)
  display.start()
  const oldResult = display.finish()
  display.start()
  assert.equal(await oldResult, false)
  assert.equal(await display.finish(), true)
  display.cancel()
  assert.equal(await display.finish(), false)
})

test('slow response needs no additional display timer', async () => {
  const display = createMinimumDisplay(1)
  display.start()
  await new Promise(resolve => setTimeout(resolve, 10))
  assert.equal(await display.finish(), true)
  display.cancel()
})
