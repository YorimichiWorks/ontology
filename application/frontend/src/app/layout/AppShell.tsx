import { AnimatePresence, motion } from 'motion/react'
import { Menu, PanelLeft, PanelLeftClose } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useLocation, useOutlet } from 'react-router-dom'
import { Button } from '@/shared/ui/button'
import { Separator } from '@/shared/ui/separator'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'
import { MobileSidebar } from './MobileSidebar'
import { navItems } from './nav-items'
import { SIDEBAR_ID, Sidebar } from './Sidebar'
import { useSidebar } from './use-sidebar'

const isMac = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform)
const shortcut = isMac ? '⌘B' : 'Ctrl+B'

/**
 * ページを作り直す単位。ナレッジの一覧と詳細は、項目を選んでも同じページのままにして、
 * 一覧のスクロール位置を保つ。
 */
function pageKey(pathname: string): string {
  return /^\/knowledge\/(notes|sources|tags)(?=\/|$)/.exec(pathname)?.[0] ?? pathname
}

/**
 * ログイン後の画面全体。左にサイドバー、右に選んだページを表示する。
 * 狭い画面では、サイドバーを隠し、上部バーのボタンからドロワーとして開く。
 */
export function AppShell() {
  const { isMobile, expanded, mobileOpen, toggle, closeMobile } = useSidebar()
  const location = useLocation()
  const outlet = useOutlet()
  const current = navItems.find((item) => item.path === location.pathname)
  const toggleButton = useRef<HTMLButtonElement>(null)
  const [lastPath, setLastPath] = useState(location.pathname)

  // 戻るボタンなど、ドロワーのリンク以外でページが変わったときも閉じる。
  if (lastPath !== location.pathname) {
    setLastPath(location.pathname)
    closeMobile()
  }

  // ドロワーを閉じたら、フォーカスを開閉ボタンに戻す。
  const wasOpen = useRef(false)
  useEffect(() => {
    if (wasOpen.current && !mobileOpen) {
      toggleButton.current?.focus()
    }
    wasOpen.current = mobileOpen
  }, [mobileOpen])

  const open = isMobile ? mobileOpen : expanded
  const toggleLabel = isMobile
    ? mobileOpen
      ? 'メニューを閉じる'
      : 'メニューを開く'
    : expanded
      ? 'サイドバーを閉じる'
      : 'サイドバーを開く'
  const ToggleIcon = isMobile ? Menu : expanded ? PanelLeftClose : PanelLeft

  return (
    <div className="flex min-h-svh bg-background">
      {isMobile ? (
        <MobileSidebar open={mobileOpen} onClose={closeMobile} />
      ) : (
        <Sidebar expanded={expanded} />
      )}

      {/* ドロワーを開いている間は、本体をフォーカスやクリックの対象から外す。 */}
      <div className="flex min-w-0 flex-1 flex-col" inert={isMobile && mobileOpen}>
        <header className="sticky top-0 z-10 flex h-16 shrink-0 items-center gap-3 border-b bg-background/75 px-4 backdrop-blur-md sm:px-6">
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                ref={toggleButton}
                variant="ghost"
                size="icon"
                aria-label={toggleLabel}
                aria-expanded={open}
                aria-controls={SIDEBAR_ID}
                onClick={toggle}
                className="-ml-1 size-8 text-muted-foreground"
              >
                <ToggleIcon />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="bottom">
              {toggleLabel}
              <kbd className="ml-2 font-sans opacity-60">{shortcut}</kbd>
            </TooltipContent>
          </Tooltip>
          <Separator orientation="vertical" className="!h-5" />
          <span className="truncate text-sm font-medium text-muted-foreground">
            {current?.label ?? 'ontology'}
          </span>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-8 sm:py-8 lg:px-12">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={pageKey(location.pathname)}
              className="mx-auto w-full max-w-6xl"
              initial={{ opacity: 0, y: 10, filter: 'blur(4px)' }}
              animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
              exit={{ opacity: 0, y: -6, filter: 'blur(4px)' }}
              transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
            >
              {outlet}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  )
}
