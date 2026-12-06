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
  post<T>(path: string, body?: unknown): Promise<T>
  put<T>(path: string, body?: unknown): Promise<T>
  delete<T>(path: string): Promise<T>
}

export function createHttpClient(options: HttpClientOptions): HttpClient {
  const { baseUrl, getToken, onUnauthorized } = options
  const fetchImpl = options.fetchImpl ?? ((...args) => fetch(...args))

  async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const headers: Record<string, string> = { Accept: 'application/json' }
    const token = getToken()
    if (token !== null) {
      headers.Authorization = `Bearer ${token}`
    }
    if (body !== undefined) {
      headers['Content-Type'] = 'application/json'
    }

    const response = await fetchImpl(`${baseUrl}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })

    if (!response.ok) {
      if (response.status === 401) {
        onUnauthorized?.()
      }
      throw new ApiError(response.status, await readErrorMessage(response))
    }
    if (response.status === 204) {
      return undefined as T
    }
    return (await response.json()) as T
  }

  return {
    get: (path) => request('GET', path),
    post: (path, body) => request('POST', path, body),
    put: (path, body) => request('PUT', path, body),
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
