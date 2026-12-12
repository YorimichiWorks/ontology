/** REST API が返したエラー。HTTP ステータスの解釈は呼び出し側(画面)で行う。 */
export class ApiError extends Error {
  readonly status: number
  /** `Retry-After` ヘッダー(秒)。ないか、秒数として読めない場合は undefined。 */
  readonly retryAfterSeconds?: number

  constructor(status: number, message: string, retryAfterSeconds?: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.retryAfterSeconds = retryAfterSeconds
  }
}
