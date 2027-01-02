import { MergeView, goToNextChunk, goToPreviousChunk } from '@codemirror/merge'
import { EditorView, keymap, lineNumbers } from '@codemirror/view'
import { EditorState } from '@codemirror/state'
import { defaultKeymap, history, historyKeymap } from '@codemirror/commands'
import { useEffect, useRef } from 'react'
import { Button } from '@/shared/ui/button'

export function Comparison({
  original,
  initial,
  onEdit,
}: {
  original: string
  initial: string
  onEdit: (text: string) => void
}) {
  const host = useRef<HTMLDivElement>(null)
  const view = useRef<MergeView | null>(null)
  useEffect(() => {
    const nonce = document.querySelector<HTMLMetaElement>('meta[name="style-nonce"]')?.nonce
    const shared = [
      EditorView.cspNonce.of(nonce ?? ''),
      EditorView.lineWrapping,
      lineNumbers(),
      EditorView.theme({
        '.cm-content': { fontFamily: 'inherit', caretColor: 'currentColor' },
        '.cm-scroller': { fontSize: '14px', lineHeight: '1.8' },
        '.cm-gutters': { backgroundColor: 'var(--muted)', color: 'var(--muted-foreground)' },
        '&.cm-merge-a .cm-changedLine': { backgroundColor: 'rgba(244,63,94,.14)' },
        '&.cm-merge-b .cm-changedLine': { backgroundColor: 'rgba(16,185,129,.16)' },
        '&.cm-merge-a .cm-changedText': { background: 'rgba(244,63,94,.27)' },
        '&.cm-merge-b .cm-changedText': { background: 'rgba(16,185,129,.29)' },
      }),
    ]
    const newline = initial.match(/\r\n|\r|\n/)?.[0] ?? '\n'
    const merge = new MergeView({
      parent: host.current!,
      a: {
        doc: original,
        extensions: [
          shared,
          EditorView.editable.of(false),
          EditorState.readOnly.of(true),
          EditorView.contentAttributes.of({ 'aria-label': '原文', tabindex: '0' }),
        ],
      },
      b: {
        doc: initial,
        extensions: [
          shared,
          history(),
          keymap.of([...defaultKeymap, ...historyKeymap]),
          EditorView.contentAttributes.of({ 'aria-label': 'Markdownを編集' }),
          EditorView.updateListener.of((update) => {
            if (update.docChanged) onEdit(update.state.doc.sliceString(0, undefined, newline))
          }),
        ],
      },
      diffConfig: { scanLimit: 1000, timeout: 500 },
    })
    view.current = merge
    return () => {
      merge.destroy()
      view.current = null
    }
  }, [original, initial, onEdit])

  return (
    <>
      <div className="flex gap-2 justify-end">
        <Button
          variant="outline"
          size="sm"
          onClick={() => view.current && goToPreviousChunk(view.current.b)}
        >
          前の差分
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => view.current && goToNextChunk(view.current.b)}
        >
          次の差分
        </Button>
      </div>
      <div className="overflow-x-auto rounded-lg border">
        <div className="min-w-[580px]">
          <div className="grid grid-cols-2 divide-x bg-muted text-sm font-semibold">
            <div className="p-3">
              原文 <span className="ml-2 text-rose-700 dark:text-rose-300">− 削除</span>
            </div>
            <div className="p-3">
              Markdown（編集可）
              <span className="ml-2 text-emerald-700 dark:text-emerald-300">＋ 追加</span>
            </div>
          </div>
          <div
            ref={host}
            className="[&_.cm-mergeView]:h-[60vh] [&_.cm-mergeView]:overflow-auto [&_.cm-mergeViewEditors]:divide-x"
          />
        </div>
      </div>
    </>
  )
}
