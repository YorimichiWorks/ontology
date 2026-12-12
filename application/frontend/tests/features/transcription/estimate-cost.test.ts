import { estimateCost } from '@/features/transcription/lib/estimate-cost'

describe('概算の料金', () => {
  it.each([
    [1, '$0.0015'],
    [120, '$0.18'],
    [1000, '$1.50'],
  ])('%i 枚は %s', (count, expected) => {
    expect(estimateCost(count)).toBe(expected)
  })
})
