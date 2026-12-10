import { motion } from 'motion/react'
import { Monitor, Moon, Sun } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { cn } from '@/shared/lib/utils'
import { PageHeader } from '@/shared/ui'
import { useTheme } from '../providers'
import type { Theme } from '../providers'

const themeOptions: { value: Theme; label: string; icon: LucideIcon }[] = [
  { value: 'light', label: 'ライト', icon: Sun },
  { value: 'dark', label: 'ダーク', icon: Moon },
  { value: 'system', label: 'システム', icon: Monitor },
]

export function SettingsPage() {
  const { theme, setTheme } = useTheme()

  return (
    <div className="space-y-8">
      <PageHeader title="設定" description="表示に関する設定を変更します。" />
      <section className="space-y-4 rounded-xl border bg-card p-6 shadow-xs">
        <div className="space-y-1">
          <h2 className="font-medium">テーマ</h2>
          <p className="text-sm text-muted-foreground">
            「システム」を選ぶと、OS の設定に合わせて切り替わります。
          </p>
        </div>
        <div
          role="radiogroup"
          aria-label="テーマ"
          className="inline-flex rounded-lg border bg-muted/50 p-1"
        >
          {themeOptions.map(({ value, label, icon: Icon }) => {
            const selected = theme === value
            return (
              <button
                key={value}
                type="button"
                role="radio"
                aria-checked={selected}
                onClick={() => setTheme(value)}
                className={cn(
                  'relative flex items-center gap-2 rounded-md px-4 py-1.5 text-sm font-medium transition-colors outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50',
                  selected ? 'text-foreground' : 'text-muted-foreground hover:text-foreground',
                )}
              >
                {selected && (
                  <motion.span
                    layoutId="theme-option"
                    className="absolute inset-0 rounded-md bg-background shadow-sm"
                    transition={{ type: 'spring', stiffness: 400, damping: 32 }}
                  />
                )}
                <Icon className="relative size-4" />
                <span className="relative">{label}</span>
              </button>
            )
          })}
        </div>
      </section>
    </div>
  )
}
