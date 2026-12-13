import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createGoogleDriveClient } from '@/features/screen-capture/drive/google-drive-client'

const SCOPE = 'https://www.googleapis.com/auth/drive.file'
const json = (body: unknown, headers?: Record<string, string>) =>
  new Response(JSON.stringify(body), { headers })

const initTokenClient = vi.fn()
const fetchMock = vi.fn<typeof fetch>()

function grant(scope = SCOPE) {
  initTokenClient.mockImplementation(({ callback }) => ({
    requestAccessToken: () => callback({ access_token: 'token', expires_in: 3600, scope }),
  }))
}

function driveApi(email: string, uploadStatus = 200) {
  let sessions = 0
  fetchMock.mockImplementation(async (input) => {
    const url = String(input)
    if (url.includes('/about')) return json({ user: { emailAddress: email } })
    if (url.includes('uploadType=resumable')) {
      const session = (sessions += 1)
      return json({}, { Location: `https://www.googleapis.com/upload/session/${session}` })
    }
    if (url.includes('/upload/session/')) return new Response('', { status: uploadStatus })
    return json({ id: 'new-folder', webViewLink: 'https://drive.google.com/new-folder' })
  })
}

const createClient = () =>
  createGoogleDriveClient({ clientId: '123-abc', apiKey: 'key', email: 'me@example.com' })
const files = [
  { name: 'slide-001.png', blob: new Blob(['1'], { type: 'image/png' }) },
  { name: 'slide-002.png', blob: new Blob(['2'], { type: 'image/png' }) },
]

describe('Google Drive クライアント', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', fetchMock)
    vi.stubGlobal('google', { accounts: { oauth2: { initTokenClient } } })
    grant()
    driveApi('Me@example.com')
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.resetAllMocks()
  })

  it('指定したフォルダの中にフォルダを作り、画像を保存する', async () => {
    const progress: number[] = []

    const url = await createClient().saveFiles('parent', '会議資料', files, (saved) =>
      progress.push(saved),
    )

    expect(url).toBe('https://drive.google.com/new-folder')
    expect(progress).toEqual([1, 2])
    const bodies = fetchMock.mock.calls
      .filter(([, init]) => init?.method === 'POST')
      .map(([, init]) => JSON.parse(String(init?.body)))
    expect(bodies).toEqual([
      { name: '会議資料', mimeType: 'application/vnd.google-apps.folder', parents: ['parent'] },
      { name: 'slide-001.png', parents: ['new-folder'] },
      { name: 'slide-002.png', parents: ['new-folder'] },
    ])
    expect(initTokenClient).toHaveBeenCalledWith(
      expect.objectContaining({ scope: SCOPE, login_hint: 'me@example.com' }),
    )
  })

  it('ログイン中と違うアカウントでは保存せず、次は選び直せる', async () => {
    driveApi('other@example.com')
    const client = createClient()

    await expect(client.saveFiles('parent', 'name', files, () => {})).rejects.toThrow(
      'me@example.com',
    )
    expect(fetchMock).toHaveBeenCalledTimes(1)

    await expect(client.saveFiles('parent', 'name', files, () => {})).rejects.toThrow()
    expect(initTokenClient.mock.lastCall?.[0]).toMatchObject({ prompt: 'select_account' })
    expect(initTokenClient.mock.lastCall?.[0]).not.toHaveProperty('login_hint')
  })

  it('Drive の権限が許可されなければ、API を呼ばない', async () => {
    grant('openid')

    await expect(createClient().saveFiles('parent', 'name', files, () => {})).rejects.toThrow(
      '許可されませんでした',
    )
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('アップロードの失敗を知らせる', async () => {
    driveApi('me@example.com', 403)
    const onProgress = vi.fn()

    await expect(createClient().saveFiles('parent', 'name', files, onProgress)).rejects.toThrow(
      '拒否されました',
    )
    expect(onProgress).not.toHaveBeenCalled()
  })

  const manyFiles = Array.from({ length: 10 }, (_, index) => ({
    name: `slide-${index}.png`,
    blob: new Blob([String(index)], { type: 'image/png' }),
  }))

  /** PUT だけを差し替える。number は何回目の PUT かを表す。 */
  function onUpload(upload: (number: number) => Promise<Response>) {
    const base = fetchMock.getMockImplementation()!
    let count = 0
    fetchMock.mockImplementation((input, init) =>
      init?.method === 'PUT' ? upload((count += 1)) : base(input, init),
    )
    return () => count
  }

  const rateLimit = () =>
    new Response(JSON.stringify({ error: { errors: [{ reason: 'userRateLimitExceeded' }] } }), {
      status: 403,
    })

  it('画像は同時に4枚まで送る', async () => {
    let active = 0
    let peak = 0
    onUpload(async () => {
      peak = Math.max(peak, (active += 1))
      await new Promise((resolve) => setTimeout(resolve, 5))
      active -= 1
      return new Response('')
    })
    const progress: number[] = []

    await createClient().saveFiles('parent', 'name', manyFiles, (saved) => progress.push(saved))

    expect(peak).toBe(4)
    expect(progress).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
  })

  it('失敗したら新しい送信を始めず、送信中の分を数えてから知らせる', async () => {
    const uploads = onUpload(async (number) => {
      if (number === 1) return new Response('', { status: 500 })
      await new Promise((resolve) => setTimeout(resolve, 5))
      return new Response('')
    })
    const onProgress = vi.fn()

    await expect(createClient().saveFiles('parent', 'name', manyFiles, onProgress)).rejects.toThrow(
      'HTTP 500',
    )

    expect(uploads()).toBe(4)
    expect(onProgress.mock.lastCall).toEqual([3])
  })

  it('レート制限で断られた場合は、間を置いてセッションを作り直して送る', async () => {
    vi.useFakeTimers()
    const uploads = onUpload(async (number) => (number === 1 ? rateLimit() : new Response('')))

    const saving = createClient().saveFiles('parent', 'name', files, () => {})
    await vi.runAllTimersAsync()

    await expect(saving).resolves.toBe('https://drive.google.com/new-folder')
    expect(uploads()).toBe(3)
    const urls = fetchMock.mock.calls
      .filter(([, init]) => init?.method === 'PUT')
      .map(([input]) => String(input))
    expect(new Set(urls).size).toBe(3)
    vi.useRealTimers()
  })

  it('送信先のセッションがない場合は、フォルダの問題とは表示しない', async () => {
    driveApi('me@example.com', 404)

    await expect(createClient().saveFiles('parent', 'name', files, () => {})).rejects.toThrow(
      'HTTP 404',
    )
  })

  it('レート制限が続く場合は、送り直しを打ち切る', async () => {
    vi.useFakeTimers()
    const uploads = onUpload(async () => rateLimit())

    const result = expect(
      createClient().saveFiles('parent', 'name', files.slice(0, 1), () => {}),
    ).rejects.toThrow('混み合っています')
    await vi.runAllTimersAsync()

    await result
    expect(uploads()).toBe(4)
    vi.useRealTimers()
  })
})
