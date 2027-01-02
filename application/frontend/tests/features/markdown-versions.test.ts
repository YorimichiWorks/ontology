import 'fake-indexeddb/auto'
import {
  listBooks,
  readBook,
  saveVersion,
  VersionConflict,
} from '@/features/markdown-conversion/versions'

const doc = {
  book: { id: 'one', name: 'テキスト.md', history: [] },
  original: '第1章',
  markdown: '## 第1章',
}

test('同名の別書籍や別ユーザーの版を混ぜず、復元前の版も保持する', async () => {
  const owner = 'reader'
  const first = await saveVersion(owner, doc)
  const second = await saveVersion(owner, { ...doc, book: first, markdown: '編集後' })
  const old = await readBook(owner, 'one', 1)
  await saveVersion(owner, old, 1)
  const current = await readBook(owner, 'one')
  expect(current.markdown).toBe(doc.markdown)
  expect(current.original).toBe(doc.original)
  expect(current.book.history).toHaveLength(3)
  expect(current.book.history[2]?.restoredFrom).toBe(1)
  expect((await readBook(owner, 'one', second.history.length)).markdown).toBe('編集後')
  await saveVersion(owner, { ...doc, book: { ...doc.book, id: 'two' } })
  expect(await listBooks(owner)).toHaveLength(2)
  expect(await listBooks('another')).toEqual([])
})

test('同じ版を開いた2タブが同時に保存しても先に保存した版を上書きしない', async () => {
  const owner = 'tabs'
  const book = await saveVersion(owner, doc)
  const writes = await Promise.allSettled(
    ['a', 'b'].map((markdown) => saveVersion(owner, { ...doc, book, markdown })),
  )
  expect(writes.filter((r) => r.status === 'fulfilled')).toHaveLength(1)
  expect(writes.find((r) => r.status === 'rejected')?.reason).toBeInstanceOf(VersionConflict)
  expect((await readBook(owner, 'one')).book.history).toHaveLength(2)
})
