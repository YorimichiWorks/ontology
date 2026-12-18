import 'fake-indexeddb/auto'
import { IDBFactory } from 'fake-indexeddb'
import {
  createIndexedDbResultStore,
  purgeExpiredResults,
} from '@/features/transcription/lib/result-store'

describe('createIndexedDbResultStore', () => {
  it('保存した本文を、同じキーで取り出せる。保存のないキーは返さない', async () => {
    const store = createIndexedDbResultStore('a', Infinity, new IDBFactory())

    await store.put('a|1|1', '一枚目')
    await store.put('b|2|2', '二枚目')
    const found = await store.getMany(['a|1|1', 'c|3|3'])

    expect([...found]).toEqual([['a|1|1', '一枚目']])
  })

  it('同じキーに保存し直すと上書きする', async () => {
    const store = createIndexedDbResultStore('a', Infinity, new IDBFactory())

    await store.put('k', '古い')
    await store.put('k', '新しい')

    expect((await store.getMany(['k'])).get('k')).toBe('新しい')
  })

  it('別のストアのインスタンスからも、同じデータベースの内容が見える', async () => {
    const factory = new IDBFactory()
    await createIndexedDbResultStore('a', Infinity, factory).put('k', '本文')

    const found = await createIndexedDbResultStore('a', Infinity, factory).getMany(['k'])

    expect(found.get('k')).toBe('本文')
  })

  it('clear ですべて消える', async () => {
    const store = createIndexedDbResultStore('a', Infinity, new IDBFactory())
    await store.put('k', '本文')

    await store.clear()

    expect((await store.getMany(['k'])).size).toBe(0)
  })
})

describe('保存範囲と期限', () => {
  it('同じ画像でも別セッションの本文を取得・削除できない', async () => {
    const db = new IDBFactory()
    const a = createIndexedDbResultStore('a', Infinity, db)
    const b = createIndexedDbResultStore('b', Infinity, db)
    await a.put('k', 'A')
    expect((await b.getMany(['k'])).size).toBe(0)
    await b.put('k', 'B')
    const duplicate = createIndexedDbResultStore('a', Infinity, db)
    await a.revoke()
    await duplicate.put('k', '複製タブ')
    await a.put('k', '遅れて完了')
    expect((await createIndexedDbResultStore('a', Infinity, db).getMany(['k'])).size).toBe(0)
    expect((await b.getMany(['k'])).get('k')).toBe('B')
  })

  it('期限ちょうどで読めなくなり、掃除後は時刻を戻しても復元されない', async () => {
    const db = new IDBFactory()
    const store = createIndexedDbResultStore('a', Infinity, db)
    const clock = vi.spyOn(Date, 'now').mockReturnValue(100)
    try {
      await store.put('k', '本文')
      clock.mockReturnValue(3600100)
      expect((await store.getMany(['k'])).size).toBe(0)
      await purgeExpiredResults(db)
      clock.mockReturnValue(100)
      expect((await store.getMany(['k'])).size).toBe(0)
    } finally {
      clock.mockRestore()
    }
  })

  it('起動時に旧形式の本文を物理削除する', async () => {
    const db = new IDBFactory()
    await new Promise<void>((resolve, reject) => {
      const req = db.open('ontology-transcription', 1)
      req.onupgradeneeded = () => req.result.createObjectStore('results').put('本文', 'a|1|1')
      req.onsuccess = () => {
        req.result.close()
        resolve()
      }
      req.onerror = () => reject(req.error)
    })
    await purgeExpiredResults(db)
    await new Promise<void>((resolve, reject) => {
      const req = db.open('ontology-transcription')
      req.onsuccess = () => {
        const count = req.result.transaction('results').objectStore('results').count()
        count.onsuccess = () => {
          req.result.close()
          if (count.result === 0) resolve()
          else reject(new Error('旧データが残っています'))
        }
      }
    })
  })
})
