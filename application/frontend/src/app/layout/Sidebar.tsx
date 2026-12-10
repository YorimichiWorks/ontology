import { AnimatePresence, motion } from 'motion/react'
import { ChevronsUpDown, LogOut, Moon, Sun } from 'lucide-react'
import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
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

export const SIDEBAR_ID = 'app-sidebar'
const EXPANDED_WIDTH = 256
const COLLAPSED_WIDTH = 68

const widthTransition = { type: 'spring', stiffness: 380, damping: 36 } as const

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

/** 折りたたみ時はラベルが見えないので、ツールチップで補う。展開時は出さない。 */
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
    <Tooltip>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent side="right" hidden={!enabled}>
        {label}
      </TooltipContent>
    </Tooltip>
  )
}

const itemClass =
  'relative flex h-10 w-full items-center gap-3 rounded-lg px-3 text-sm font-medium outline-none transition-colors focus-visible:ring-[3px] focus-visible:ring-ring/50 [&_svg]:size-[18px] [&_svg]:shrink-0'

export function Sidebar({ expanded }: { expanded: boolean }) {
  const { session, signOut } = useAuth()
  const { resolvedTheme, setTheme } = useTheme()
  const nextTheme = resolvedTheme === 'dark' ? 'light' : 'dark'
  const themeLabel = nextTheme === 'dark' ? 'ダークモードにする' : 'ライトモードにする'
  const displayName = session?.name || session?.email || ''
  const initial = displayName.charAt(0).toUpperCase() || '?'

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
      <div className="flex h-16 items-center gap-3 px-4">
        <div className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand-from to-brand-to text-sm font-bold text-white shadow-md shadow-brand-from/25">
          O
        </div>
        <Reveal show={expanded}>
          <span className="text-base font-semibold tracking-tight text-sidebar-accent-foreground">
            ontology
          </span>
        </Reveal>
      </div>

      <nav aria-label="メイン" className="flex-1 overflow-x-hidden overflow-y-auto px-3 py-2">
        <ul className="space-y-1">
          {navItems.map(({ path, label, icon: Icon }) => (
            <li key={path}>
              <WithTooltip label={label} enabled={!expanded}>
                <NavLink
                  to={path}
                  end={path === '/'}
                  aria-label={label}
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
                      {isActive && (
                        <motion.span
                          layoutId="sidebar-active"
                          className="absolute inset-0 rounded-lg bg-sidebar-accent shadow-xs ring-1 ring-sidebar-border"
                          transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                        >
                          <span className="absolute top-2 bottom-2 left-0 w-[3px] rounded-full bg-gradient-to-b from-brand-from to-brand-to" />
                        </motion.span>
                      )}
                      <Icon className={cn('relative', isActive && 'text-primary')} />
                      <span className="relative flex min-w-0">
                        <Reveal show={expanded}>{label}</Reveal>
                      </span>
                    </>
                  )}
                </NavLink>
              </WithTooltip>
            </li>
          ))}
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
          <DropdownMenuContent side="right" align="end" sideOffset={12} className="w-56">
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
    </motion.aside>
  )
}
