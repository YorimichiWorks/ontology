import { ApiError } from './api-error'

export interface HttpClientOptions {
  baseUrl: string
  /** 認証トークンの取得。未ログインなら null を返す。 */
  getToken: () => string | null
  /** 401 を受け取ったときに呼ばれる(セッションの破棄など)。 */
  onUnauthorized?: () => void
  fetchImpl?: typeof fetch
}

export interface HttpClient {
  get<T>(path: string): Promise<T>
  post<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T>
  /** multipart/form-data で送る。Content-Type は境界の文字列つきでブラウザが付ける。 */
  postForm<T>(path: string, form: FormData): Promise<T>
  put<T>(path: string, body?: unknown): Promise<T>
  patch<T>(path: string, body?: unknown): Promise<T>
  delete<T>(path: string): Promise<T>
}

export function createHttpClient(options: HttpClientOptions): HttpClient {
  const { baseUrl, getToken, onUnauthorized } = options
  const fetchImpl = options.fetchImpl ?? ((...args) => fetch(...args))

  async function request<T>(
    method: string,
    path: string,
    body?: unknown,
    form?: FormData,
    signal?: AbortSignal,
  ): Promise<T> {
    const headers: Record<string, string> = { Accept: 'application/json' }
    const token = getToken()
    if (token !== null) {
      headers.Authorization = `Bearer ${token}`
    }
    if (body !== undefined) {
      headers['Content-Type'] = 'application/json'
    }
    let payload: BodyInit | undefined
    if (form !== undefined) {
      payload = form
    } else if (body !== undefined) {
      payload = JSON.stringify(body)
    }

    const response = await fetchImpl(`${baseUrl}${path}`, {
      method,
      headers,
      body: payload,
      signal,
    })

    if (!response.ok) {
      if (response.status === 401) {
        onUnauthorized?.()
      }
      throw new ApiError(
        response.status,
        await readErrorMessage(response),
        readRetryAfter(response),
      )
    }
    if (response.status === 204) {
      return undefined as T
    }
    return (await response.json()) as T
  }

  return {
    get: (path) => request('GET', path),
    post: (path, body, signal) => request('POST', path, body, undefined, signal),
    postForm: (path, form) => request('POST', path, undefined, form),
    put: (path, body) => request('PUT', path, body),
    patch: (path, body) => request('PATCH', path, body),
    delete: (path) => request('DELETE', path),
  }
}

/** エラー形式は docs/application/frontend/api-contract.md の `{ "message": string }`。 */
async function readErrorMessage(response: Response): Promise<string> {
  try {
    const data: unknown = await response.json()
    if (typeof data === 'object' && data !== null && 'message' in data) {
      const { message } = data
      if (typeof message === 'string') {
        return message
      }
    }
  } catch {
    // 本文が JSON でない場合は、ステータスの文言にフォールバックする。
  }
  return response.statusText || `HTTP ${response.status}`
}

/** `Retry-After` は秒数(整数)だけを扱う。日時の形式は使わない。 */
function readRetryAfter(response: Response): number | undefined {
  const value = response.headers.get('Retry-After')
  if (value === null || !/^\d+$/.test(value.trim())) {
    return undefined
  }
  return Number(value)
}
