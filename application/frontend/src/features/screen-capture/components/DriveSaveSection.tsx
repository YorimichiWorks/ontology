import { useEffect, useId, useState } from 'react'
import { CloudUpload, FolderOpen } from 'lucide-react'
import { Button } from '@/shared/ui/button'
import type { DriveClient, DriveFolder } from '../drive/drive-client'
import { captureName, slideFileName } from '../zip'
import type { CapturedImage } from '../types'

const storageKey = (account: string) => `ontology.capture.drive-folder:${account}`

function loadFolder(account: string): DriveFolder | null {
  try {
    const value = JSON.parse(localStorage.getItem(storageKey(account)) ?? 'null') as unknown
    const folder = value as Partial<DriveFolder> | null
    return typeof folder?.id === 'string' && typeof folder.name === 'string'
      ? { id: folder.id, name: folder.name }
      : null
  } catch {
    return null
  }
}

const messageOf = (error: unknown) =>
  error instanceof Error ? error.message : 'Drive への保存に失敗しました。'

/** 撮影した画像を、Drive の指定したフォルダの中の新しいフォルダに保存する。 */
export function DriveSaveSection({
  client,
  images,
}: {
  client: DriveClient
  images: CapturedImage[]
}) {
  const nameInputId = useId()
  const [folder, setFolder] = useState(() => loadFolder(client.account))
  const [folderName, setFolderName] = useState('')
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')
  const [savedUrl, setSavedUrl] = useState('')

  useEffect(() => {
    // 失敗しても、ボタンを押したときに読み直してエラーを表示する。
    client.prepare().catch(() => {})
  }, [client])

  const run = async (action: () => Promise<void>) => {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (caught) {
      setError(messageOf(caught))
    } finally {
      setBusy(false)
    }
  }

  const choose = () =>
    run(async () => {
      const picked = await client.pickFolder()
      if (picked === null) return
      localStorage.setItem(storageKey(client.account), JSON.stringify(picked))
      setFolder(picked)
    })

  const save = (parent: DriveFolder) =>
    run(async () => {
      const name = folderName.trim() || captureName(new Date())
      const files = images.map((image, index) => ({
        name: slideFileName(index),
        blob: image.blob,
      }))
      let saved = 0
      const report = () => `${files.length}枚中${saved}枚を保存`
      setSavedUrl('')
      setStatus(`「${name}」に${report()}しています。`)
      try {
        const url = await client.saveFiles(parent.id, name, files, (count) => {
          saved = count
          setStatus(`「${name}」に${report()}しています。`)
        })
        setSavedUrl(url)
        setStatus(`「${parent.name}」の「${name}」に${files.length}枚を保存しました。`)
      } catch (caught) {
        setStatus(saved > 0 ? `「${name}」には${report()}した時点で中断しました。` : '')
        throw caught
      }
    })

  return (
    <div className="space-y-3 rounded-xl border bg-card p-6 shadow-xs">
      <h3 className="font-medium">Google Drive に保存</h3>
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-sm">保存先：{folder?.name ?? '未選択'}</span>
        <Button variant="outline" onClick={() => void choose()} disabled={busy}>
          <FolderOpen />
          保存先フォルダを選ぶ
        </Button>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor={nameInputId} className="text-sm">
          新しいフォルダ名
        </label>
        <input
          id={nameInputId}
          type="text"
          value={folderName}
          disabled={busy}
          placeholder="空欄なら capture-日時"
          onChange={(event) => setFolderName(event.target.value)}
          className="h-9 min-w-64 rounded-md border bg-background px-3 text-sm disabled:opacity-50"
        />
        <Button
          onClick={() => folder && void save(folder)}
          disabled={busy || folder === null || images.length === 0}
        >
          <CloudUpload />
          Drive に保存
        </Button>
      </div>
      <p role="status" className="text-sm text-muted-foreground empty:hidden">
        {status}
      </p>
      {savedUrl !== '' && (
        <a href={savedUrl} target="_blank" rel="noreferrer" className="text-sm underline">
          保存したフォルダを開く
        </a>
      )}
      {error !== '' && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}
