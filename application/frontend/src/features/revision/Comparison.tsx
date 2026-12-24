import { diffChars, diffLines } from 'diff'
import { useMemo, useRef } from 'react'

export function Comparison({
  before,
  after,
  locked,
  edit,
}: {
  before: string
  after: string
  locked: boolean
  edit: (text: string) => void
}) {
  const layer = useRef<HTMLDivElement>(null)
  const changes = useMemo(
    () =>
      diffChars(before, after, { timeout: 80, maxEditLength: 3000 }) ??
      diffLines(before, after, { timeout: 50 }),
    [before, after],
  )
  const style =
    'whitespace-pre-wrap [scrollbar-gutter:stable] [overflow-wrap:anywhere] p-4 text-base leading-8 h-[45vh] w-full overflow-auto'
  return (
    <div className="grid divide-y md:grid-cols-2 md:divide-x md:divide-y-0">
      <section className="min-w-0">
        <h2 className="bg-muted/50 px-4 py-3 text-sm font-medium">
          修正前 <span className="text-red-600 dark:text-red-400">− 削除</span>
        </h2>
        <div className={style}>
          {changes
            ? changes.map((c, i) =>
                c.added ? null : c.removed ? (
                  <del className="bg-red-400/25" key={i}>
                    {c.value}
                  </del>
                ) : (
                  c.value
                ),
              )
            : before}
        </div>
      </section>
      <section className="min-w-0">
        <h2 className="bg-muted/50 px-4 py-3 text-sm font-medium">
          修正後 · 直接編集 <span className="text-emerald-700 dark:text-emerald-400">＋ 追加</span>
        </h2>
        <div className="relative">
          <div
            aria-hidden
            ref={layer}
            className={
              style +
              ' pointer-events-none absolute inset-0 text-transparent [&::-webkit-scrollbar]:invisible'
            }
          >
            {changes?.map((c, i) =>
              c.removed ? null : c.added ? (
                <span className="bg-emerald-400/30" key={i}>
                  {c.value}
                </span>
              ) : (
                c.value
              ),
            )}
            {'\n'}
          </div>
          <textarea
            aria-label="修正後"
            className={style + ' relative block resize-none bg-transparent focus:outline-primary'}
            value={after}
            readOnly={locked}
            onChange={(e) => edit(e.target.value)}
            onScroll={(e) => {
              if (layer.current) layer.current.scrollTop = e.currentTarget.scrollTop
            }}
          />
        </div>
      </section>
      {!changes && (
        <p role="status" className="p-3 text-sm">
          変更が多いため色分けを省略しました。
        </p>
      )}
    </div>
  )
}
