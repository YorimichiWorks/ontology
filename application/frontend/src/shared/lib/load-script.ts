const cache = new Map<string, Promise<void>>()

/** 外部のスクリプトを1回だけ読み込む。失敗した場合は、次の呼び出しで読み直す。 */
export function loadScript(src: string): Promise<void> {
  const cached = cache.get(src)
  if (cached !== undefined) {
    return cached
  }
  const promise = new Promise<void>((resolve, reject) => {
    const script = document.createElement('script')
    script.src = src
    script.async = true
    script.onload = () => resolve()
    script.onerror = () => {
      cache.delete(src)
      script.remove()
      reject(new Error('Google の機能を読み込めません。通信の状態を確認してください。'))
    }
    document.head.append(script)
  })
  cache.set(src, promise)
  return promise
}
