import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useRef } from 'react'
import { SIDEBAR_ID } from './Sidebar'
import { SidebarContent } from './SidebarContent'

/**
 * 狭い画面のサイドバー。本体の上に重なるドロワーとして開く。
 *
 * Radix の Dialog(shadcn/ui の Sheet)は、スクロールロック用に <style> 要素を挿入し、
 * 本番の CSP(style-src 'self')に拒否されるため使わない。本体を操作させないための
 * inert は AppShell が付ける。
 */
export function MobileSidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            key="overlay"
            aria-hidden
            data-testid="sidebar-overlay"
            className="fixed inset-0 z-40 bg-black/40 backdrop-blur-[2px]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            onClick={onClose}
          />
          <Drawer key="drawer" onClose={onClose} />
        </>
      )}
    </AnimatePresence>
  )
}

function Drawer({ onClose }: { onClose: () => void }) {
  const panel = useRef<HTMLDivElement>(null)

  // 開いたら先頭のリンクにフォーカスを移す。
  useEffect(() => {
    panel.current?.querySelector<HTMLElement>('a[href]')?.focus()
  }, [])

  // Esc で閉じる。メニューなどが先に Esc を処理した(defaultPrevented)ときは閉じない。
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !event.defaultPrevented) {
        onClose()
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  // 開いている間は、後ろの本体をスクロールさせない。
  useEffect(() => {
    const root = document.documentElement
    const previous = root.style.overflow
    root.style.overflow = 'hidden'
    return () => {
      root.style.overflow = previous
    }
  }, [])

  return (
    <motion.div
      ref={panel}
      id={SIDEBAR_ID}
      role="dialog"
      aria-modal="true"
      aria-label="メニュー"
      className="fixed inset-y-0 left-0 z-50 flex w-64 max-w-[85vw] flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground shadow-2xl"
      initial={{ x: '-100%' }}
      animate={{ x: 0 }}
      exit={{ x: '-100%' }}
      transition={{ type: 'spring', stiffness: 380, damping: 38 }}
    >
      <SidebarContent expanded onNavigate={onClose} onClose={onClose} />
    </motion.div>
  )
}
