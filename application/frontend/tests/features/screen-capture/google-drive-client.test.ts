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
  fetchMock.mockImplementation(async (input) => {
    const url = String(input)
    if (url.includes('/about')) return json({ user: { emailAddress: email } })
    if (url.includes('uploadType=resumable')) {
      return json({}, { Location: 'https://www.googleapis.com/upload/session' })
    }
    if (url.endsWith('/upload/session')) return new Response('', { status: uploadStatus })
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

  it('指定したフォルダの中にフォルダを作り、順に保存する', async () => {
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
})
