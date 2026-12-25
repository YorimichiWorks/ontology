import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ApiError } from '@/api'
import type { HttpClient } from '@/api'
import { formatTranscript, transcribeImage } from '../api/transcription-api'
import { acceptFiles, contentKey } from '../lib/accept-files'
import { chooseDestination } from '../lib/download'
import { expandFiles, isPdf, toImageItem } from '../lib/expand-files'
import { CONCURRENCY } from '../lib/limits'
import { openPdf as openPdfDocument } from '../lib/open-pdf'
import type { OpenPdf } from '../lib/open-pdf'
import { runPool } from '../lib/run-pool'
import { withRetry } from '../lib/retry'
import type { RetryOptions } from '../lib/retry'
import type { ResultStore } from '../lib/result-store'
import type { ConversionProgress, ImageItem, RejectedFile, TranscriptFormat } from '../types'

export interface UseTranscriptionOptions {
  client: HttpClient
  store: ResultStore | null
  /** テストで待ち時間を差し替える。 */
  retry?: RetryOptions
  /** テストで PDF の変換を差し替える。 */
  openPdf?: OpenPdf
}

export interface Counts {
  waiting: number
  processing: number
  done: number
  failed: number
}

function messageOf(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message
  }
  return '通信に失敗しました。接続を確認してください。'
}

export function useTranscription({
  client,
  store,
  retry,
  openPdf = openPdfDocument,
}: UseTranscriptionOptions) {
  const [items, setItems] = useState<ImageItem[]>([])
  const [rejected, setRejected] = useState<RejectedFile[]>([])
  const [running, setRunning] = useState(false)
  const [restoring, setRestoring] = useState(0)
  const [converting, setConverting] = useState<ConversionProgress | null>(null)
  const [saving, setSaving] = useState(false)
  const [storageFailed, setStorageFailed] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)

  // 並列の処理から最新の一覧を読むために、参照も持つ。
  const cacheKeys = useRef(new WeakMap<File, string>())
  const itemsRef = useRef(items)
  const stopRef = useRef(false)
  const runningRef = useRef(false)
  const conversionRef = useRef<AbortController | null>(null)

  const commit = useCallback((next: ImageItem[]) => {
    itemsRef.current = next
    setItems(next)
  }, [])

  const patch = useCallback(
    (id: string, changes: Partial<ImageItem>) => {
      commit(itemsRef.current.map((item) => (item.id === id ? { ...item, ...changes } : item)))
    },
    [commit],
  )

  const addFiles = useCallback(
    async (files: readonly File[]) => {
      // 変換中に追加すると、枚数の上限と重複を正しく判定できない。
      if (conversionRef.current !== null) {
        return
      }
      const existing = itemsRef.current
      const existingIds = new Set(existing.map((item) => item.sourceId ?? item.id))
      const result = acceptFiles(files, existingIds, existing.length)
      setRejected(result.rejected)
      if (result.accepted.length === 0) {
        return
      }
      let added: ImageItem[]
      if (result.accepted.some(isPdf)) {
        const controller = new AbortController()
        conversionRef.current = controller
        try {
          const expanded = await expandFiles(result.accepted, existing.length, {
            openPdf,
            signal: controller.signal,
            onProgress: setConverting,
          })
          if (controller.signal.aborted) {
            return
          }
          added = expanded.items
          setRejected([...result.rejected, ...expanded.rejected])
        } finally {
          conversionRef.current = null
          setConverting(null)
        }
        if (added.length === 0) {
          return
        }
      } else {
        added = result.accepted.map(toImageItem)
      }
      commit([...itemsRef.current, ...added])

      if (!store) return
      // 最大 1000 枚を一度にメモリに展開しない。
      setRestoring((count) => count + 1)
      const keys = new Map<File, string>()
      try {
        await runPool(added, CONCURRENCY, async ({ file }) => {
          const key = await contentKey(file)
          keys.set(file, key)
          cacheKeys.current.set(file, key)
        })
        const stored = await store.getMany([...new Set(keys.values())])
        commit(
          itemsRef.current.map((item) => {
            const key = keys.get(item.file)
            const text = key && stored.get(key)
            return text !== undefined && item.status === 'waiting'
              ? { ...item, status: 'done', text }
              : item
          }),
        )
      } catch {
        setStorageFailed(true)
      } finally {
        setRestoring((count) => count - 1)
      }
    },
    [commit, openPdf, store],
  )

  /** PDF の変換をやめる。同時に選んだファイルも一覧に加えない。 */
  const cancelConversion = useCallback(() => conversionRef.current?.abort(), [])

  const move = useCallback(
    (id: string, delta: -1 | 1) => {
      const list = [...itemsRef.current]
      const from = list.findIndex((item) => item.id === id)
      const to = from + delta
      if (from < 0 || to < 0 || to >= list.length) {
        return
      }
      ;[list[from], list[to]] = [list[to]!, list[from]!]
      commit(list)
    },
    [commit],
  )

  const process = useCallback(
    async (targetStatus: 'waiting' | 'failed') => {
      if (runningRef.current) {
        return
      }
      const ids = itemsRef.current.filter((item) => item.status === targetStatus).map((i) => i.id)
      if (ids.length === 0) {
        return
      }
      runningRef.current = true
      stopRef.current = false
      setRunning(true)

      const worker = async (id: string) => {
        const item = itemsRef.current.find((candidate) => candidate.id === id)
        if (item === undefined) {
          return
        }
        patch(id, { status: 'processing', error: undefined })
        try {
          const { text } = await withRetry(() => transcribeImage(client, item.file), {
            ...retry,
            shouldStop: () => stopRef.current,
          })
          patch(id, { status: 'done', text })
          try {
            if (store) {
              const key = cacheKeys.current.get(item.file) ?? (await contentKey(item.file))
              await store.put(key, text)
            }
          } catch {
            setStorageFailed(true)
          }
        } catch (error) {
          if (error instanceof ApiError && error.status === 401) {
            // ログインし直すまで続けられない。残りは処理しない。
            stopRef.current = true
            patch(id, { status: 'waiting' })
            return
          }
          patch(id, { status: 'failed', error: messageOf(error) })
        }
      }

      try {
        await runPool(ids, CONCURRENCY, worker, () => stopRef.current)
      } finally {
        runningRef.current = false
        setRunning(false)
      }
    },
    [client, patch, retry, store],
  )

  const start = useCallback(() => process('waiting'), [process])
  const retryFailed = useCallback(() => process('failed'), [process])
  const stop = useCallback(() => {
    stopRef.current = true
  }, [])

  const clearList = useCallback(() => {
    if (runningRef.current || conversionRef.current !== null) {
      return
    }
    commit([])
    setRejected([])
    setSaveError(null)
  }, [commit])

  const clearStored = useCallback(async () => {
    try {
      await store?.clear()
    } catch {
      setStorageFailed(true)
    }
  }, [store])

  /** 全ページを整形して保存する。確認が必要で、利用者が断った場合は false を返す。 */
  const saveTranscript = useCallback(
    async (
      confirmIncomplete: (count: number) => boolean,
      format: TranscriptFormat = 'text',
    ): Promise<boolean> => {
      const current = itemsRef.current
      const incomplete = current.filter((item) => item.status !== 'done').length
      if (incomplete > 0 && !confirmIncomplete(incomplete)) {
        return false
      }
      setSaving(true)
      setSaveError(null)
      let formatting = false
      try {
        const write = await chooseDestination(format)
        if (!write) return false
        const pages = current.map((item) =>
          item.status === 'done'
            ? { text: item.text ?? '', failed: false }
            : { text: '', failed: true },
        )
        formatting = true
        const result = await formatTranscript(client, pages, format)
        formatting = false
        await write(result.text)
        return true
      } catch (error) {
        setSaveError(
          formatting
            ? messageOf(error)
            : '保存先の空き容量や書き込み権限を確認して、もう一度お試しください。',
        )
        return false
      } finally {
        setSaving(false)
      }
    },
    [client],
  )

  // 画面を離れたら、新しい画像を送らない。処理中の分は完了を待ち、保存が有効なら結果を保存する。
  useEffect(
    () => () => {
      stopRef.current = true
      conversionRef.current?.abort()
    },
    [],
  )

  // 処理中にタブを閉じると、サーバーに状態がないため、進行中の分が失われる。
  useEffect(() => {
    if (!running) {
      return
    }
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', onBeforeUnload)
    return () => window.removeEventListener('beforeunload', onBeforeUnload)
  }, [running])

  const counts = useMemo<Counts>(() => {
    const result = { waiting: 0, processing: 0, done: 0, failed: 0 }
    for (const item of items) {
      result[item.status]++
    }
    return result
  }, [items])

  return {
    items,
    rejected,
    restoring: restoring > 0,
    converting,
    running,
    saving,
    storageFailed,
    saveError,
    counts,
    addFiles,
    cancelConversion,
    move,
    start,
    retryFailed,
    stop,
    clearList,
    clearStored,
    saveTranscript,
  }
}
