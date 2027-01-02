import { Chunk } from '@codemirror/merge'
import { Text } from '@codemirror/state'
import { describe, expect, it } from 'vitest'
import { DIFF_CONFIG } from '@/features/markdown-conversion/diff-config'

describe('DIFF_CONFIG', () => {
  it('長い文書の離れた変更を、変更した行だけの差分にする', () => {
    const original = Array.from({ length: 10000 }, (_, i) => `段落${i} これは本文の文章です。`)
    const changed = (i: number) => i % 1000 === 5
    const converted = original.map((line, i) => (changed(i) ? `## ${line}` : line))

    const chunks = Chunk.build(Text.of(original), Text.of(converted), DIFF_CONFIG)

    const b = Text.of(converted)
    expect(chunks.map((chunk) => b.lineAt(chunk.fromB).number - 1)).toEqual(
      converted.flatMap((_, i) => (changed(i) ? [i] : [])),
    )
  })
})
