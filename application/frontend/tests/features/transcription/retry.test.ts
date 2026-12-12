import { ApiError } from '@/api'
import { isRetryable, retryDelayMs, withRetry } from '@/features/transcription/lib/retry'

describe('isRetryable', () => {
  it.each([429, 502])('%i は再試行する', (status) => {
    expect(isRetryable(new ApiError(status, 'x'))).toBe(true)
  })

  it.each([400, 401, 413, 415, 422, 500])('%i は再試行しない', (status) => {
    expect(isRetryable(new ApiError(status, 'x'))).toBe(false)
  })

  it('ネットワークの失敗は再試行する。中断は再試行しない', () => {
    expect(isRetryable(new TypeError('Failed to fetch'))).toBe(true)
    expect(isRetryable(new DOMException('aborted', 'AbortError'))).toBe(false)
  })
})

describe('retryDelayMs', () => {
  it('指数バックオフで、上限を超えない', () => {
    const error = new ApiError(502, 'x')

    expect([0, 1, 2].map((n) => retryDelayMs(error, n))).toEqual([2000, 4000, 8000])
    expect(retryDelayMs(error, 20)).toBe(60_000)
  })

  it('Retry-After があれば、それに従う', () => {
    expect(retryDelayMs(new ApiError(429, 'x', 7), 0)).toBe(7000)
    expect(retryDelayMs(new ApiError(429, 'x', 3600), 0)).toBe(60_000)
  })
})

describe('withRetry', () => {
  it('成功するまで最大 3 回再試行する', async () => {
    const sleep = vi.fn().mockResolvedValue(undefined)
    const task = vi
      .fn()
      .mockRejectedValueOnce(new ApiError(429, 'x', 5))
      .mockRejectedValueOnce(new ApiError(502, 'x'))
      .mockResolvedValue('ok')

    await expect(withRetry(task, { sleep })).resolves.toBe('ok')

    expect(task).toHaveBeenCalledTimes(3)
    expect(sleep.mock.calls.map(([ms]) => ms)).toEqual([5000, 4000])
  })

  it('3 回の再試行のあとも失敗したら、最後のエラーを投げる', async () => {
    const task = vi.fn().mockRejectedValue(new ApiError(502, 'x'))

    await expect(withRetry(task, { sleep: async () => {} })).rejects.toMatchObject({ status: 502 })

    expect(task).toHaveBeenCalledTimes(4)
  })

  it('429 以外の 4xx は再試行しない', async () => {
    const sleep = vi.fn()
    const task = vi.fn().mockRejectedValue(new ApiError(415, 'x'))

    await expect(withRetry(task, { sleep })).rejects.toMatchObject({ status: 415 })

    expect(task).toHaveBeenCalledOnce()
    expect(sleep).not.toHaveBeenCalled()
  })

  it('中止の指示があれば、待たずに終える', async () => {
    const sleep = vi.fn()
    const task = vi.fn().mockRejectedValue(new ApiError(429, 'x'))

    await expect(withRetry(task, { sleep, shouldStop: () => true })).rejects.toBeInstanceOf(
      ApiError,
    )

    expect(sleep).not.toHaveBeenCalled()
  })
})
