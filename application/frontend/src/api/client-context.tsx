import { createContext, useContext } from 'react'
import type { HttpClient } from './http-client'

export const ApiClientContext = createContext<HttpClient | null>(null)

/** 機能の API 呼び出しは、このフックで HTTP クライアントを受け取る。 */
export function useApiClient(): HttpClient {
  const client = useContext(ApiClientContext)
  if (client === null) {
    throw new Error('useApiClient は ApiProvider の内側で使う')
  }
  return client
}
