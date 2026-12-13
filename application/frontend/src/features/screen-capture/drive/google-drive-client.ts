import { loadScript } from '@/shared/lib/load-script'
import type { DriveClient, DriveFile, DriveFolder } from './drive-client'

const GSI_SCRIPT_URL = 'https://accounts.google.com/gsi/client'
const GAPI_SCRIPT_URL = 'https://apis.google.com/js/api.js'
/** アプリが作ったファイルと、利用者が Picker で選んだものだけを扱える権限。 */
const SCOPE = 'https://www.googleapis.com/auth/drive.file'
const API_URL = 'https://www.googleapis.com/drive/v3'
const UPLOAD_URL = 'https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable'
const FOLDER_MIME_TYPE = 'application/vnd.google-apps.folder'
/** 期限切れの直前のトークンは使わない。 */
const EXPIRY_MARGIN_MS = 60_000
/** 同時に送る画像の数。増やすと Drive のレート制限に当たりやすくなる。 */
const UPLOAD_CONCURRENCY = 4
/** レート制限で断られたときに、送り直す回数の上限。 */
const MAX_RETRIES = 3
const RETRY_BASE_DELAY_MS = 1000

interface TokenResponse {
  access_token?: string
  expires_in?: number | string
  scope?: string
  error?: string
}

interface TokenClientConfig {
  client_id: string
  scope: string
  prompt: string
  login_hint?: string
  callback: (response: TokenResponse) => void
  error_callback: (error: { type: string }) => void
}

interface PickerData {
  action: string
  docs?: DriveFolder[]
}

interface DocsView {
  setParent(parentId: string): DocsView
  setIncludeFolders(included: boolean): DocsView
  setSelectFolderEnabled(enabled: boolean): DocsView
  setMimeTypes(mimeTypes: string): DocsView
}

interface PickerBuilder {
  addView(view: DocsView): PickerBuilder
  setOAuthToken(token: string): PickerBuilder
  setDeveloperKey(key: string): PickerBuilder
  setAppId(appId: string): PickerBuilder
  setOrigin(origin: string): PickerBuilder
  setCallback(callback: (data: PickerData) => void): PickerBuilder
  build(): { setVisible(visible: boolean): void; dispose?(): void }
}

interface GoogleGlobals {
  google?: {
    accounts?: {
      oauth2?: { initTokenClient(config: TokenClientConfig): { requestAccessToken(): void } }
    }
    picker?: {
      ViewId: { FOLDERS: string }
      DocsView: new (viewId: string) => DocsView
      PickerBuilder: new () => PickerBuilder
    }
  }
  gapi?: { load(name: string, options: { callback: () => void; onerror: () => void }): void }
}

const globals = () => window as unknown as GoogleGlobals

async function loadTokenApi() {
  if (!globals().google?.accounts?.oauth2) {
    await loadScript(GSI_SCRIPT_URL)
  }
  const oauth2 = globals().google?.accounts?.oauth2
  if (!oauth2) {
    throw new Error('Google の認可機能を読み込めません。')
  }
  return oauth2
}

async function loadPickerApi() {
  if (!globals().google?.picker) {
    await loadScript(GAPI_SCRIPT_URL)
    await new Promise<void>((resolve, reject) => {
      const onerror = () => reject(new Error('フォルダの選択画面を読み込めません。'))
      const gapi = globals().gapi
      if (gapi) gapi.load('picker', { callback: resolve, onerror })
      else onerror()
    })
  }
  const picker = globals().google?.picker
  if (!picker) {
    throw new Error('フォルダの選択画面を読み込めません。')
  }
  return picker
}

/** Drive はレート制限を 429 か、理由を添えた 403 で返す。 */
async function isRateLimited(response: Response): Promise<boolean> {
  if (response.status === 429) return true
  if (response.status !== 403) return false
  try {
    const body = (await response.json()) as { error?: { errors?: { reason?: string }[] } }
    return (body.error?.errors ?? []).some(
      ({ reason }) => reason === 'rateLimitExceeded' || reason === 'userRateLimitExceeded',
    )
  } catch {
    return false
  }
}

/** 同時に送り直さないよう、待ち時間をばらつかせながら倍に延ばす。 */
const waitBeforeRetry = (retried: number) =>
  new Promise((resolve) =>
    setTimeout(resolve, RETRY_BASE_DELAY_MS * (2 ** retried + Math.random())),
  )

class RateLimitError extends Error {
  constructor() {
    super('Drive が混み合っています。時間をおいてやり直してください。')
  }
}

/** レート制限で断られた場合は、間を置いて operation を最初からやり直す。 */
async function withRetry<T>(operation: () => Promise<T>): Promise<T> {
  for (let retried = 0; ; retried += 1) {
    try {
      return await operation()
    } catch (error) {
      if (!(error instanceof RateLimitError) || retried === MAX_RETRIES) throw error
      await waitBeforeRetry(retried)
    }
  }
}

const failureMessage = (status: number) => `Drive への保存に失敗しました(HTTP ${status})。`

function errorMessage(status: number): string {
  if (status === 401) return 'Drive の認可が切れました。もう一度実行してください。'
  if (status === 404) return '保存先のフォルダが見つかりません。選び直してください。'
  if (status === 403)
    return 'Drive への書き込みが拒否されました。権限と空き容量を確認してください。'
  return failureMessage(status)
}

/** 送信先がセッション URL の場合、404 は保存先のフォルダではなくセッションの失効を表す。 */
const uploadErrorMessage = (status: number) =>
  status === 404 ? failureMessage(status) : errorMessage(status)

/**
 * ブラウザから Google Drive API を直接呼ぶ。backend は経由しない。
 * アクセストークンはメモリにだけ持つ。
 */
export function createGoogleDriveClient({
  clientId,
  apiKey,
  email,
}: {
  clientId: string
  apiKey: string
  email: string
}): DriveClient {
  let cached: { value: string; expiresAt: number } | null = null
  // 違うアカウントが使われた後は、アカウントを選び直せるようにする。
  let selectAccount = false

  /** 1回だけ送る。送り直す単位は呼び出し側が withRetry で決める。 */
  const call = async (
    token: string,
    url: string,
    init: RequestInit = {},
    toMessage = errorMessage,
  ): Promise<Response> => {
    const headers = new Headers(init.headers)
    headers.set('Authorization', `Bearer ${token}`)
    const response = await fetch(url, { ...init, headers })
    if (response.ok) return response
    if (response.status === 401) cached = null
    if (await isRateLimited(response)) throw new RateLimitError()
    throw new Error(toMessage(response.status))
  }

  const requestToken = async (): Promise<TokenResponse> => {
    const oauth2 = await loadTokenApi()
    return new Promise((resolve, reject) => {
      oauth2
        .initTokenClient({
          client_id: clientId,
          scope: SCOPE,
          prompt: selectAccount ? 'select_account' : '',
          ...(selectAccount ? {} : { login_hint: email }),
          callback: resolve,
          error_callback: ({ type }) =>
            reject(
              new Error(
                type === 'popup_failed_to_open'
                  ? '同意画面を開けません。ポップアップを許可してください。'
                  : 'Drive の利用が許可されませんでした。',
              ),
            ),
        })
        .requestAccessToken()
    })
  }

  const getToken = async (): Promise<string> => {
    if (cached !== null && cached.expiresAt > Date.now()) {
      return cached.value
    }
    const response = await requestToken()
    const value = response.access_token
    if (!value || !response.scope?.split(' ').includes(SCOPE)) {
      throw new Error('Drive の利用が許可されませんでした。')
    }
    const about = await withRetry(() => call(value, `${API_URL}/about?fields=user(emailAddress)`))
    const { user } = (await about.json()) as { user?: { emailAddress?: string } }
    if (user?.emailAddress?.toLowerCase() !== email.toLowerCase()) {
      selectAccount = true
      throw new Error(`ログイン中のアカウント(${email})を選んでください。`)
    }
    selectAccount = false
    cached = {
      value,
      expiresAt: Date.now() + Number(response.expires_in ?? 0) * 1000 - EXPIRY_MARGIN_MS,
    }
    return value
  }

  const createFolder = async (token: string, parentId: string, name: string) => {
    const response = await withRetry(() =>
      call(token, `${API_URL}/files?fields=id,webViewLink`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, mimeType: FOLDER_MIME_TYPE, parents: [parentId] }),
      }),
    )
    return (await response.json()) as { id: string; webViewLink: string }
  }

  // PNG は multipart の上限(5MB)を超えることがあるため、resumable で送る。
  // Drive は 4xx を返したセッションを使い回せないため、毎回セッション作成から行う。
  const uploadOnce = async (token: string, parentId: string, name: string, blob: Blob) => {
    const session = await call(token, UPLOAD_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json; charset=UTF-8' },
      body: JSON.stringify({ name, parents: [parentId] }),
    })
    const location = session.headers.get('Location')
    if (location === null) {
      throw new Error('Drive への保存を開始できませんでした。')
    }
    await call(
      token,
      location,
      { method: 'PUT', headers: { 'Content-Type': blob.type }, body: blob },
      uploadErrorMessage,
    )
  }

  const uploadFile = (token: string, parentId: string, name: string, blob: Blob) =>
    withRetry(() => uploadOnce(token, parentId, name, blob))

  // 1件でも失敗したら新しい送信を始めず、送信中の分が終わってから知らせる。
  // 呼び出し側が、保存できた枚数を正しく表示できるようにするため。
  const uploadFiles = async (
    token: string,
    parentId: string,
    files: DriveFile[],
    onProgress: (saved: number) => void,
  ) => {
    const queue = files.values()
    let saved = 0
    let failure: { error: unknown } | null = null
    const worker = async () => {
      for (const file of queue) {
        try {
          await uploadFile(token, parentId, file.name, file.blob)
          saved += 1
          onProgress(saved)
        } catch (error) {
          failure ??= { error }
        }
        if (failure !== null) return
      }
    }
    await Promise.all(Array.from({ length: UPLOAD_CONCURRENCY }, worker))
    // TypeScript は worker 内の代入を追えないため、型を指定し直す。
    const failed = failure as { error: unknown } | null
    if (failed !== null) throw failed.error
  }

  return {
    account: email,

    async prepare() {
      await Promise.all([loadTokenApi(), loadPickerApi()])
    },

    async pickFolder() {
      const token = await getToken()
      const api = await loadPickerApi()
      return new Promise((resolve) => {
        const view = new api.DocsView(api.ViewId.FOLDERS)
          .setParent('root')
          .setIncludeFolders(true)
          .setSelectFolderEnabled(true)
          .setMimeTypes(FOLDER_MIME_TYPE)
        const picker = new api.PickerBuilder()
          .addView(view)
          .setOAuthToken(token)
          .setDeveloperKey(apiKey)
          // Cloud プロジェクト番号。クライアント ID の先頭の数字と同じ。
          .setAppId(clientId.split('-')[0] ?? '')
          .setOrigin(window.location.origin)
          .setCallback(({ action, docs }) => {
            if (action !== 'picked' && action !== 'cancel') return
            const folder = action === 'picked' ? docs?.[0] : undefined
            picker.dispose?.()
            resolve(folder ? { id: folder.id, name: folder.name } : null)
          })
          .build()
        picker.setVisible(true)
      })
    },

    async saveFiles(parentId, folderName, files, onProgress) {
      const token = await getToken()
      const folder = await createFolder(token, parentId, folderName)
      await uploadFiles(token, folder.id, files, onProgress)
      return folder.webViewLink
    },
  }
}
