import 'fake-indexeddb/auto'
import { IDBFactory } from 'fake-indexeddb'
import { createIndexedDbResultStore } from '@/features/transcription/lib/result-store'

describe('createIndexedDbResultStore', () => {
  it('保存した本文を、同じキーで取り出せる。保存のないキーは返さない', async () => {
    const store = createIndexedDbResultStore(new IDBFactory())

    await store.put('a|1|1', '一枚目')
    await store.put('b|2|2', '二枚目')
    const found = await store.getMany(['a|1|1', 'c|3|3'])

    expect([...found]).toEqual([['a|1|1', '一枚目']])
  })

  it('同じキーに保存し直すと上書きする', async () => {
    const store = createIndexedDbResultStore(new IDBFactory())

    await store.put('k', '古い')
    await store.put('k', '新しい')

    expect((await store.getMany(['k'])).get('k')).toBe('新しい')
  })

  it('別のストアのインスタンスからも、同じデータベースの内容が見える', async () => {
    const factory = new IDBFactory()
    await createIndexedDbResultStore(factory).put('k', '本文')

    const found = await createIndexedDbResultStore(factory).getMany(['k'])

    expect(found.get('k')).toBe('本文')
  })

  it('clear ですべて消える', async () => {
    const store = createIndexedDbResultStore(new IDBFactory())
    await store.put('k', '本文')

    await store.clear()

    expect((await store.getMany(['k'])).size).toBe(0)
  })
})
