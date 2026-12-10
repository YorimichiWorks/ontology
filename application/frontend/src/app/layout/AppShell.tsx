import { AnimatePresence, motion } from 'motion/react'
import { PanelLeft, PanelLeftClose } from 'lucide-react'
import { useLocation, useOutlet } from 'react-router-dom'
import { Button } from '@/shared/ui/button'
import { Separator } from '@/shared/ui/separator'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'
import { navItems } from './nav-items'
import { SIDEBAR_ID, Sidebar } from './Sidebar'
import { useSidebarExpanded } from './use-sidebar-expanded'

const isMac = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform)
const shortcut = isMac ? '⌘B' : 'Ctrl+B'

/** ログイン後の画面全体。左にサイドバー、右に選んだページを表示する。 */
export function AppShell() {
  const { expanded, toggle } = useSidebarExpanded()
  const location = useLocation()
  const outlet = useOutlet()
  const current = navItems.find((item) => item.path === location.pathname)
  const toggleLabel = expanded ? 'サイドバーを閉じる' : 'サイドバーを開く'

  return (
    <div className="flex min-h-svh bg-background">
      <Sidebar expanded={expanded} />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex h-16 shrink-0 items-center gap-3 border-b bg-background/75 px-4 backdrop-blur-md sm:px-6">
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                aria-label={toggleLabel}
                aria-expanded={expanded}
                aria-controls={SIDEBAR_ID}
                onClick={toggle}
                className="-ml-1 size-8 text-muted-foreground"
              >
                {expanded ? <PanelLeftClose /> : <PanelLeft />}
              </Button>
            </TooltipTrigger>
            <TooltipContent side="bottom">
              {toggleLabel}
              <kbd className="ml-2 font-sans opacity-60">{shortcut}</kbd>
            </TooltipContent>
          </Tooltip>
          <Separator orientation="vertical" className="!h-5" />
          <span className="text-sm font-medium text-muted-foreground">
            {current?.label ?? 'ontology'}
          </span>
        </header>

        <main className="flex-1 px-4 py-8 sm:px-8 lg:px-12">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={location.pathname}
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
