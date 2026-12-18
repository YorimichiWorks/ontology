/** 認識済みの本文の保存先。リロードや切断のあとに、未処理の画像だけを再処理するために使う。 */
export interface ResultStore {
  /** keys のうち、保存済みのものを返す。 */
  getMany(keys: readonly string[]): Promise<Map<string, string>>
  put(key: string, text: string): Promise<void>
  clear(): Promise<void>
}

const DB_NAME = 'ontology-transcription'
const STORE_NAME = 'results'

function done(tx: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
    tx.onabort = () => reject(tx.error)
  })
}

const HOUR = 60 * 60 * 1000

async function open(factory: IDBFactory) {
  const req = factory.open(DB_NAME, 2)
  req.onupgradeneeded = () => {
    const db = req.result
    // v1 の本文は所有者を特定できないため移行しない。
    if (db.objectStoreNames.contains(STORE_NAME)) db.deleteObjectStore(STORE_NAME)
    db.createObjectStore(STORE_NAME).createIndex('expiry', 'expiresAt')
  }
  return new Promise<IDBDatabase>((resolve, reject) => {
    let blocked = false
    req.onblocked = () => {
      blocked = true
      reject(new Error('古いタブを閉じてください'))
    }
    req.onerror = () => reject(req.error)
    req.onsuccess = () => {
      if (blocked) req.result.close()
      else resolve(req.result)
    }
  })
}

async function transaction(
  factory: IDBFactory,
  mode: IDBTransactionMode,
  run: (store: IDBObjectStore) => void,
) {
  const db = await open(factory)
  try {
    const tx = db.transaction(STORE_NAME, mode)
    run(tx.objectStore(STORE_NAME))
    await done(tx)
  } finally {
    db.close()
  }
}

export async function purgeExpiredResults(factory = indexedDB) {
  await transaction(factory, 'readwrite', (store) => {
    const req = store.index('expiry').openKeyCursor(IDBKeyRange.upperBound(Date.now()))
    req.onsuccess = () => {
      const cursor = req.result
      if (cursor) {
        store.delete(cursor.primaryKey)
        cursor.continue()
      }
    }
  })
}

export function createIndexedDbResultStore(
  scope: string,
  sessionEnd: number,
  factory?: IDBFactory,
) {
  let active = true
  let generation = 0
  return {
    async getMany(keys: readonly string[]) {
      const found = new Map<string, string>()
      const current = generation
      await transaction(factory ?? indexedDB, 'readonly', (store) => {
        for (const key of keys) {
          const req = store.get([scope, key])
          req.onsuccess = () => {
            const record = req.result
            if (record?.expiresAt > Date.now() && typeof record.text === 'string') {
              found.set(key, record.text)
            }
          }
        }
      })
      return active && current === generation && Date.now() < sessionEnd
        ? found
        : new Map<string, string>()
    },
    async put(key: string, text: string) {
      const current = generation
      await transaction(factory ?? indexedDB, 'readwrite', (store) => {
        if (!active || current !== generation || Date.now() >= sessionEnd) return
        // 複製タブは sessionStorage を引き継ぐため、失効の確認と保存を同一トランザクションで行う。
        const revoked = store.get([scope])
        revoked.onsuccess = () => {
          if (revoked.result || !active || current !== generation || Date.now() >= sessionEnd)
            return
          store.put({ text, expiresAt: Math.min(sessionEnd, Date.now() + HOUR) }, [scope, key])
        }
      })
    },
    async clear() {
      generation++
      await transaction(factory ?? indexedDB, 'readwrite', (store) => {
        store.delete(IDBKeyRange.bound([scope], [scope, []], true))
        if (!active && sessionEnd > Date.now()) store.put({ expiresAt: sessionEnd }, [scope])
      })
    },
    revoke() {
      active = false
      return this.clear()
    },
  }
}
