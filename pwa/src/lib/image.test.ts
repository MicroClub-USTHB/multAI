import { describe, expect, it } from 'vitest'

import { createLimiter, fitWithin } from './image'

describe('fitWithin', () => {
  it('scales the longest side down and never up', () => {
    expect(fitWithin(4000, 3000, 480)).toEqual({ height: 360, width: 480 })
    expect(fitWithin(200, 100, 480)).toEqual({ height: 100, width: 200 })
  })
})

describe('createLimiter', () => {
  it('never runs more jobs at once than allowed, and runs them all', async () => {
    const schedule = createLimiter(2)
    let running = 0
    let peak = 0
    const job = (value: number) => async () => {
      running++
      peak = Math.max(peak, running)
      await new Promise((r) => setTimeout(r, 5))
      running--
      return value
    }
    const results = await Promise.all([1, 2, 3, 4, 5].map((v) => schedule(job(v))))
    expect(results).toEqual([1, 2, 3, 4, 5])
    expect(peak).toBe(2)
  })

  it('keeps going after a job fails', async () => {
    const schedule = createLimiter(1)
    const failed = schedule(() => Promise.reject(new Error('boom')))
    await expect(failed).rejects.toThrow('boom')
    await expect(schedule(() => Promise.resolve('ok'))).resolves.toBe('ok')
  })
})
