import { ApiError } from '@/api'
import { MAX_RETRIES } from './limits'

const BASE_DELAY_MS = 2000
const MAX_DELAY_MS = 60_000

/** 待てば成功する可能性があるものだけ再試行する(429、502、ネットワーク断)。 */
export function isRetryable(error: unknown): boolean {
  if (error instanceof ApiError) {
    return error.status === 429 || error.status === 502
  }
  // fetch が通信の失敗で投げる TypeError など。
  return !(error instanceof DOMException && error.name === 'AbortError')
}

/** 指数バックオフ。Retry-After があれば、それを優先する。 */
export function retryDelayMs(error: unknown, attempt: number): number {
  if (error instanceof ApiError && error.retryAfterSeconds !== undefined) {
    return Math.min(error.retryAfterSeconds * 1000, MAX_DELAY_MS)
  }
  return Math.min(BASE_DELAY_MS * 2 ** attempt, MAX_DELAY_MS)
}

export interface RetryOptions {
  maxRetries?: number
  sleep?: (ms: number) => Promise<void>
  /** true を返したら、待たずに最後のエラーで終わる。 */
  shouldStop?: () => boolean
}

const defaultSleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms))

export async function withRetry<T>(task: () => Promise<T>, options: RetryOptions = {}): Promise<T> {
  const { maxRetries = MAX_RETRIES, sleep = defaultSleep, shouldStop } = options
  for (let attempt = 0; ; attempt++) {
    try {
      return await task()
    } catch (error) {
      if (attempt >= maxRetries || !isRetryable(error) || shouldStop?.() === true) {
        throw error
      }
      await sleep(retryDelayMs(error, attempt))
    }
  }
}
