import { useCallback, useEffect, useState } from 'react'
import { useMediaQuery } from './use-media-query'

const STORAGE_KEY = 'ontology.sidebar.expanded'

/** これより狭い画面では、サイドバーを重ねて表示するドロワーにする(Tailwind の md 未満)。 */
export const MOBILE_QUERY = '(max-width: 767.98px)'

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
 * サイドバーの表示状態。
 *
 * - 広い画面: 展開とアイコンだけの列を切り替える。リロードしても保つため localStorage に保存する。
 * - 狭い画面: 普段は隠し、ドロワーとして開閉する。開閉は保存せず、毎回閉じた状態から始める。
 *
 * Ctrl+B(macOS は ⌘+B)でも切り替えられる。入力欄の中と日本語の変換中は除く。
 */
export function useSidebar() {
  const isMobile = useMediaQuery(MOBILE_QUERY)
  const [expanded, setExpanded] = useState(loadExpanded)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [wasMobile, setWasMobile] = useState(isMobile)

  // 画面幅が切り替わったら、ドロワーは閉じた状態に戻す。
  if (wasMobile !== isMobile) {
    setWasMobile(isMobile)
    setMobileOpen(false)
  }

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, String(expanded))
  }, [expanded])

  const toggle = useCallback(() => {
    if (isMobile) {
      setMobileOpen((current) => !current)
    } else {
      setExpanded((current) => !current)
    }
  }, [isMobile])

  const closeMobile = useCallback(() => setMobileOpen(false), [])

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

  return { isMobile, expanded, mobileOpen, toggle, closeMobile }
}
