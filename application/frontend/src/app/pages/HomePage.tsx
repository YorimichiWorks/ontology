import { motion } from 'motion/react'
import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PageHeader } from '@/shared/ui'
import { navItems } from '../layout/nav-items'
import { useAuth } from '../providers'

const list = {
  hidden: {},
  show: { transition: { staggerChildren: 0.06, delayChildren: 0.05 } },
}
const card = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0, transition: { type: 'spring' as const, stiffness: 260, damping: 24 } },
}

export function HomePage() {
  const { session } = useAuth()
  const name = session?.name || session?.email
  const shortcuts = navItems.filter((item) => item.path !== '/')

  return (
    <div className="space-y-8">
      <div className="relative overflow-hidden rounded-2xl border bg-card p-8 shadow-xs">
        <div
          aria-hidden
          className="pointer-events-none absolute -top-24 -right-24 size-72 rounded-full bg-gradient-to-br from-brand-from/30 to-brand-to/20 blur-3xl"
        />
        <PageHeader
          title="ホーム"
          description={
            name ? `ようこそ、${name} さん。ナレッジグラフを探索しましょう。` : undefined
          }
        />
      </div>

      <motion.ul
        className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3"
        variants={list}
        initial="hidden"
        animate="show"
      >
        {shortcuts.map(({ path, label, description, icon: Icon }) => (
          <motion.li key={path} variants={card} whileHover={{ y: -3 }}>
            <Link
              to={path}
              className="group flex h-full flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs transition-colors outline-none hover:border-primary/30 focus-visible:ring-[3px] focus-visible:ring-ring/50"
            >
              <div className="flex size-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Icon className="size-5" />
              </div>
              <div className="space-y-1">
                <p className="flex items-center gap-1 font-medium">
                  {label}
                  <ArrowRight className="size-4 opacity-0 transition-all group-hover:translate-x-0.5 group-hover:opacity-100" />
                </p>
                <p className="text-sm text-muted-foreground">{description}</p>
              </div>
            </Link>
          </motion.li>
        ))}
      </motion.ul>
    </div>
  )
}
