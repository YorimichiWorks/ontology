import { useCallback, useEffect, useState } from 'react'

const STORAGE_KEY = 'ontology.sidebar.expanded'

function loadExpanded(): boolean {
  return localStorage.getItem(STORAGE_KEY) !== 'false'
}

/**
 * サイドバーの開閉状態。リロードしても保つため localStorage に保存する。
 * Ctrl+B(macOS は ⌘+B)でも切り替えられる。
 */
export function useSidebarExpanded() {
  const [expanded, setExpanded] = useState(loadExpanded)

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, String(expanded))
  }, [expanded])

  const toggle = useCallback(() => setExpanded((current) => !current), [])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() === 'b' && (event.metaKey || event.ctrlKey) && !event.altKey) {
        event.preventDefault()
        toggle()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [toggle])

  return { expanded, toggle }
}
