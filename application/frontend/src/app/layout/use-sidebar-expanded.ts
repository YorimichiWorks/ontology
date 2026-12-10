import { useCallback, useEffect, useState } from 'react'

const STORAGE_KEY = 'ontology.sidebar.expanded'

function loadExpanded(): boolean {
  return localStorage.getItem(STORAGE_KEY) !== 'false'
}

/** 文字を入力できる要素。ここでの Ctrl+B は太字などに使われるため奪わない。 */
const EDITABLE_SELECTOR =
  'input, textarea, select, [contenteditable]:not([contenteditable="false"])'

function isEditable(target: EventTarget | null): boolean {
  return target instanceof Element && target.closest(EDITABLE_SELECTOR) !== null
}

/**
 * サイドバーの開閉状態。リロードしても保つため localStorage に保存する。
 * Ctrl+B(macOS は ⌘+B)でも切り替えられる。入力欄の中と日本語の変換中は除く。
 */
export function useSidebarExpanded() {
  const [expanded, setExpanded] = useState(loadExpanded)

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, String(expanded))
  }, [expanded])

  const toggle = useCallback(() => setExpanded((current) => !current), [])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.isComposing || isEditable(event.target)) {
        return
      }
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
