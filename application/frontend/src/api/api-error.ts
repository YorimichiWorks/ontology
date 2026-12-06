/** REST API が返したエラー。HTTP ステータスの解釈は呼び出し側(画面)で行う。 */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}
