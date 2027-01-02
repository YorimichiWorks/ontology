import { openDB, type IDBPDatabase, type DBSchema } from 'idb'

export interface Book {
  id: string
  name: string
  history: { saved: number; restoredFrom?: number }[]
}
export interface DocumentState {
  book: Book
  original: string
  markdown: string
}

interface Library extends DBSchema {
  books: { key: string; value: Book }
  originals: { key: string; value: string }
  versions: { key: [string, number]; value: string }
}

async function access<T>(owner: string, run: (db: IDBPDatabase<Library>) => Promise<T>) {
  const db = await openDB<Library>('markdown-history:' + owner, 1, {
    upgrade(db) {
      db.createObjectStore('books')
      db.createObjectStore('originals')
      db.createObjectStore('versions')
    },
  })
  try {
    return await run(db)
  } finally {
    db.close()
  }
}

export function listBooks(owner: string) {
  return access(owner, async (db) =>
    (await db.getAll('books')).sort((a, b) => b.history.at(-1)!.saved - a.history.at(-1)!.saved),
  )
}

export function readBook(owner: string, id: string, version?: number) {
  return access(owner, async (db) => {
    const tx = db.transaction(['books', 'originals', 'versions'])
    const book = await tx.objectStore('books').get(id)
    if (!book) throw new Error('履歴がありません')
    const markdown = await tx.objectStore('versions').get([id, version ?? book.history.length])
    const original = await tx.objectStore('originals').get(id)
    if (markdown === undefined || original === undefined) throw new Error('本文がありません')
    return { book, markdown, original }
  })
}

export class VersionConflict extends Error {}

export function saveVersion(owner: string, doc: DocumentState, restoredFrom?: number) {
  return access(owner, async (db) => {
    const { book, original, markdown } = doc
    const tx = db.transaction(['books', 'originals', 'versions'], 'readwrite')
    const books = tx.objectStore('books')
    const current = await books.get(book.id)
    const base = book.history.length
    if ((current?.history.length ?? 0) !== base) throw new VersionConflict()
    const next = { ...book, history: [...book.history, { saved: Date.now(), restoredFrom }] }
    await Promise.all([
      !base && tx.objectStore('originals').add(original, book.id),
      tx.objectStore('versions').add(markdown, [book.id, base + 1]),
      books.put(next, book.id),
      tx.done,
    ])
    return next
  })
}
