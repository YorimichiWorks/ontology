import { useCallback, useSyncExternalStore } from 'react'

function matches(query: string): boolean {
  // jsdom など matchMedia がない環境では、どの条件にも当てはまらないとみなす。
  return typeof window.matchMedia === 'function' && window.matchMedia(query).matches
}

/** メディアクエリに当てはまるか。画面幅などが変わると再描画する。 */
export function useMediaQuery(query: string): boolean {
  const subscribe = useCallback(
    (onChange: () => void) => {
      if (typeof window.matchMedia !== 'function') {
        return () => {}
      }
      const list = window.matchMedia(query)
      list.addEventListener('change', onChange)
      return () => list.removeEventListener('change', onChange)
    },
    [query],
  )
  return useSyncExternalStore(subscribe, () => matches(query))
}
