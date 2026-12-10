import { motion } from 'motion/react'
import { SidebarContent } from './SidebarContent'

/** サイドバーの要素 ID。開閉ボタンの aria-controls が指す。広い画面と狭い画面で共通。 */
export const SIDEBAR_ID = 'app-sidebar'
const EXPANDED_WIDTH = 256
const COLLAPSED_WIDTH = 68

const widthTransition = { type: 'spring', stiffness: 380, damping: 36 } as const

/** 広い画面のサイドバー。展開とアイコンだけの列を、幅のアニメーションで切り替える。 */
export function Sidebar({ expanded }: { expanded: boolean }) {
  return (
    <motion.aside
      id={SIDEBAR_ID}
      aria-label="サイドバー"
      data-state={expanded ? 'expanded' : 'collapsed'}
      initial={false}
      animate={{ width: expanded ? EXPANDED_WIDTH : COLLAPSED_WIDTH }}
      transition={widthTransition}
      className="sticky top-0 flex h-svh shrink-0 flex-col overflow-hidden border-r border-sidebar-border bg-sidebar text-sidebar-foreground"
    >
      <SidebarContent expanded={expanded} />
    </motion.aside>
  )
}
