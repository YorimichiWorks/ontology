import { AnimatePresence, motion } from 'motion/react'
import { ChevronsUpDown, LogOut, Moon, Sun, X } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { cn } from '@/shared/lib/utils'
import { Avatar, AvatarFallback } from '@/shared/ui/avatar'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/shared/ui/dropdown-menu'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'
import { useAuth, useTheme } from '../providers'
import { navItems } from './nav-items'
import type { NavSubItem } from './nav-items'

/** 展開時だけ表示する文字。折りたたむと、フェードしながら消える。 */
function Reveal({ show, children }: { show: boolean; children: ReactNode }) {
  return (
    <AnimatePresence initial={false}>
      {show && (
        <motion.span
          className="truncate"
          initial={{ opacity: 0, x: -6 }}
          animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: -6 }}
          transition={{ duration: 0.15 }}
        >
          {children}
        </motion.span>
      )}
    </AnimatePresence>
  )
}

/**
 * 折りたたみ時はラベルが見えないので、ツールチップで補う。展開時は出さない。
 * 見た目だけ隠すと、ツールチップが Esc を先に処理したり、読み上げが重複したりするため、
 * open を false に固定して開かないようにする。
 */
function WithTooltip({
  label,
  enabled,
  children,
}: {
  label: string
  enabled: boolean
  children: ReactNode
}) {
  return (
    <Tooltip open={enabled ? undefined : false}>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent side="right">{label}</TooltipContent>
    </Tooltip>
  )
}

/** 選択中の項目の背景。項目の間を移動するアニメーションのため、layoutId を共有する。 */
function ActiveIndicator() {
  return (
    <motion.span
      layoutId="sidebar-active"
      className="absolute inset-0 rounded-lg bg-sidebar-accent shadow-xs ring-1 ring-sidebar-border"
      transition={{ type: 'spring', stiffness: 420, damping: 34 }}
    >
      <span className="absolute top-2 bottom-2 left-0 w-[3px] rounded-full bg-gradient-to-b from-brand-from to-brand-to" />
    </motion.span>
  )
}

/** /knowledge と /knowledge/new のように重なるので、長く一致した項目を選ぶ。 */
function currentSubPath(items: NavSubItem[], pathname: string) {
  return items
    .map((item) => ({ path: item.path, match: item.match ?? item.path }))
    .filter(({ match }) => pathname === match || pathname.startsWith(`${match}/`))
    .sort((a, b) => b.match.length - a.match.length)[0]?.path
}

/** 親の項目の下に並べるリンク。展開時は小さな文字で、折りたたみ時はアイコンで出す。 */
function SubItems({
  items,
  search,
  current,
  expanded,
  onNavigate,
}: {
  items: NavSubItem[]
  /** 親の項目の画面にいるときの検索条件。それ以外は空。 */
  search: string
  current: string | undefined
  expanded: boolean
  onNavigate?: () => void
}) {
  return (
    <ul className="mt-1 space-y-0.5">
      {items.map(({ path, label, icon: Icon, keepSearch }) => (
        <li key={path}>
          <WithTooltip label={label} enabled={!expanded}>
            <Link
              to={keepSearch ? `${path}${search}` : path}
              aria-label={label}
              onClick={onNavigate}
              aria-current={path === current ? 'page' : undefined}
              className={cn(
                'relative flex items-center rounded-lg outline-none transition-colors hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-[current=page]:font-medium aria-[current=page]:text-sidebar-accent-foreground',
                expanded ? 'h-8 pr-3 pl-[42px] text-[13px]' : 'h-8 px-3',
              )}
            >
              {path === current && <ActiveIndicator />}
              {expanded ? (
                <span className="relative truncate">{label}</span>
              ) : (
                Icon && <Icon className="relative size-[18px] shrink-0" />
              )}
            </Link>
          </WithTooltip>
        </li>
      ))}
    </ul>
  )
}

const itemClass =
  'relative flex h-10 w-full items-center gap-3 rounded-lg px-3 text-sm font-medium outline-none transition-colors focus-visible:ring-[3px] focus-visible:ring-ring/50 [&_svg]:size-[18px] [&_svg]:shrink-0'

/**
 * サイドバーの中身(ロゴ、ナビゲーション、テーマ切り替え、ユーザーメニュー)。
 * 広い画面の Sidebar と、狭い画面の MobileSidebar が共通で使う。
 */
export function SidebarContent({
  expanded,
  onNavigate,
  onClose,
}: {
  expanded: boolean
  /** リンクを選んだとき。ドロワーを閉じるのに使う。 */
  onNavigate?: () => void
  /** 渡すと閉じるボタンを出す(ドロワー用)。 */
  onClose?: () => void
}) {
  const { pathname, search } = useLocation()
  const { session, signOut } = useAuth()
  const { resolvedTheme, setTheme } = useTheme()
  const nextTheme = resolvedTheme === 'dark' ? 'light' : 'dark'
  const themeLabel = nextTheme === 'dark' ? 'ダークモードにする' : 'ライトモードにする'
  const displayName = session?.name || session?.email || ''
  const initial = displayName.charAt(0).toUpperCase() || '?'
  // ドロワーは画面の左端にあり、右に出すと隠れるため上に出す。
  const isDrawer = onClose !== undefined

  return (
    <>
      <div className="flex h-16 shrink-0 items-center gap-3 px-4">
        <div className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand-from to-brand-to text-sm font-bold text-white shadow-md shadow-brand-from/25">
          O
        </div>
        <Reveal show={expanded}>
          <span className="text-base font-semibold tracking-tight text-sidebar-accent-foreground">
            ontology
          </span>
        </Reveal>
        {isDrawer && (
          <button
            type="button"
            aria-label="メニューを閉じる"
            onClick={onClose}
            className="ml-auto flex size-8 items-center justify-center rounded-lg text-muted-foreground outline-none hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50"
          >
            <X className="size-[18px]" />
          </button>
        )}
      </div>

      <nav aria-label="メイン" className="flex-1 overflow-x-hidden overflow-y-auto px-3 py-2">
        <ul className="space-y-1">
          {navItems.map(({ path, label, icon: Icon, children }) => {
            const subItems = expanded ? children : children?.filter((item) => item.icon)
            const current = currentSubPath(subItems ?? [], pathname)
            // 選択中のサブ項目が出ている間は、選択中の表示をそちらに任せる。
            const delegated = current !== undefined
            return (
              <li key={path}>
                <WithTooltip label={label} enabled={!expanded}>
                  <NavLink
                    to={path}
                    end={path === '/'}
                    aria-label={label}
                    aria-current={delegated ? 'false' : 'page'}
                    onClick={onNavigate}
                    // TooltipTrigger(asChild) が className を文字列結合するため、
                    // 関数ではなく文字列で渡し、選択中は aria-current で切り替える。
                    className={cn(
                      itemClass,
                      'hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground',
                      'aria-[current=page]:text-sidebar-accent-foreground aria-[current=page]:hover:bg-transparent',
                    )}
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && !delegated && <ActiveIndicator />}
                        <Icon className={cn('relative', isActive && 'text-primary')} />
                        <span className="relative flex min-w-0">
                          <Reveal show={expanded}>{label}</Reveal>
                        </span>
                      </>
                    )}
                  </NavLink>
                </WithTooltip>
                {subItems !== undefined && (
                  <SubItems
                    items={subItems}
                    // ほかの画面の検索条件は持ち込まない。
                    search={pathname.startsWith(`${path}/`) ? search : ''}
                    current={current}
                    expanded={expanded}
                    onNavigate={onNavigate}
                  />
                )}
              </li>
            )
          })}
        </ul>
      </nav>

      <div className="space-y-1 border-t border-sidebar-border p-3">
        <WithTooltip label={themeLabel} enabled={!expanded}>
          <button
            type="button"
            aria-label={themeLabel}
            onClick={() => setTheme(nextTheme)}
            className={cn(
              itemClass,
              'hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground',
            )}
          >
            <AnimatePresence mode="wait" initial={false}>
              <motion.span
                key={resolvedTheme}
                className="flex"
                initial={{ rotate: -90, opacity: 0 }}
                animate={{ rotate: 0, opacity: 1 }}
                exit={{ rotate: 90, opacity: 0 }}
                transition={{ duration: 0.15 }}
              >
                {resolvedTheme === 'dark' ? <Moon /> : <Sun />}
              </motion.span>
            </AnimatePresence>
            <Reveal show={expanded}>{resolvedTheme === 'dark' ? 'ダーク' : 'ライト'}</Reveal>
          </button>
        </WithTooltip>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button
              type="button"
              aria-label="ユーザーメニュー"
              className={cn(
                itemClass,
                'h-12 px-2 hover:bg-sidebar-accent/60 data-[state=open]:bg-sidebar-accent',
              )}
            >
              <Avatar className="size-8">
                <AvatarFallback className="bg-gradient-to-br from-brand-from/80 to-brand-to/80 text-xs font-semibold text-white">
                  {initial}
                </AvatarFallback>
              </Avatar>
              <Reveal show={expanded}>
                <span className="flex min-w-0 flex-col text-left leading-tight">
                  <span className="truncate text-sidebar-accent-foreground">
                    {session?.name || 'ユーザー'}
                  </span>
                  <span className="truncate text-xs text-muted-foreground">{session?.email}</span>
                </span>
              </Reveal>
              {expanded && <ChevronsUpDown className="ml-auto !size-4 text-muted-foreground" />}
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            side={isDrawer ? 'top' : 'right'}
            align={isDrawer ? 'start' : 'end'}
            sideOffset={isDrawer ? 8 : 12}
            className="w-56"
          >
            <DropdownMenuLabel className="font-normal">
              <p className="truncate font-medium">{session?.name || 'ユーザー'}</p>
              <p className="truncate text-xs text-muted-foreground">{session?.email}</p>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem variant="destructive" onSelect={signOut}>
              <LogOut />
              ログアウト
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </>
  )
}
