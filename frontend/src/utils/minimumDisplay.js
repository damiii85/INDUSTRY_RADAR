export const ANALYSIS_DISPLAY_MS = 7500

// The request runs immediately. Only successful result presentation waits.
export function createMinimumDisplay(duration = ANALYSIS_DISPLAY_MS) {
  let startedAt = null
  let timer = null
  let pending = null
  let settle = null

  function cancel() {
    if (timer !== null) globalThis.clearTimeout(timer)
    settle?.(false)
    timer = null
    pending = null
    settle = null
    startedAt = null
  }

  function start() {
    cancel()
    startedAt = performance.now()
  }

  function finish() {
    if (startedAt === null) return Promise.resolve(false)
    if (pending) return pending
    const remaining = Math.max(0, duration - (performance.now() - startedAt))
    if (remaining === 0) return Promise.resolve(true)
    pending = new Promise(resolve => {
      settle = resolve
      timer = globalThis.setTimeout(() => {
        timer = null
        settle = null
        resolve(true)
      }, remaining)
    })
    return pending
  }

  return { start, finish, cancel }
}
