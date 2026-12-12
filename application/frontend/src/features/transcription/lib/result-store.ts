/** 認識済みの本文の保存先。リロードや切断のあとに、未処理の画像だけを再処理するために使う。 */
export interface ResultStore {
  /** keys のうち、保存済みのものを返す。 */
  getMany(keys: readonly string[]): Promise<Map<string, string>>
  put(key: string, text: string): Promise<void>
  clear(): Promise<void>
}

const DB_NAME = 'ontology-transcription'
const STORE_NAME = 'results'

function request<T>(req: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}

function done(tx: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
    tx.onabort = () => reject(tx.error)
  })
}

export function createIndexedDbResultStore(factory?: IDBFactory): ResultStore {
  let opened: Promise<IDBDatabase> | null = null
  const open = () => {
    opened ??= new Promise<IDBDatabase>((resolve, reject) => {
      // IndexedDB が使えない環境では、ここで例外になり、呼び出し側が保存の失敗として扱う。
      const req = (factory ?? indexedDB).open(DB_NAME, 1)
      req.onupgradeneeded = () => req.result.createObjectStore(STORE_NAME)
      req.onsuccess = () => resolve(req.result)
      req.onerror = () => {
        opened = null
        reject(req.error)
      }
    })
    return opened
  }

  return {
    async getMany(keys) {
      const tx = (await open()).transaction(STORE_NAME, 'readonly')
      const store = tx.objectStore(STORE_NAME)
      const found = new Map<string, string>()
      await Promise.all(
        keys.map(async (key) => {
          const value: unknown = await request(store.get(key))
          if (typeof value === 'string') {
            found.set(key, value)
          }
        }),
      )
      return found
    },
    async put(key, text) {
      const tx = (await open()).transaction(STORE_NAME, 'readwrite')
      tx.objectStore(STORE_NAME).put(text, key)
      await done(tx)
    },
    async clear() {
      const tx = (await open()).transaction(STORE_NAME, 'readwrite')
      tx.objectStore(STORE_NAME).clear()
      await done(tx)
    },
  }
}
