import { loadConfig } from '@/config'

describe('loadConfig', () => {
  it('未設定ならモックで動く', () => {
    expect(loadConfig({})).toEqual({
      apiMode: 'mock',
      apiBaseUrl: '',
      authMode: 'mock',
      googleClientId: '',
      googleApiKey: '',
    })
  })

  it('real と google の正しい組み合わせを受け付ける', () => {
    const config = loadConfig({
      PROD: true,
      VITE_API_MODE: 'real',
      VITE_API_BASE_URL: 'https://api.example.com',
      VITE_AUTH_MODE: 'google',
      VITE_GOOGLE_CLIENT_ID: 'client-id',
      VITE_GOOGLE_API_KEY: 'api-key',
    })
    expect(config).toEqual({
      apiMode: 'real',
      apiBaseUrl: 'https://api.example.com',
      authMode: 'google',
      googleClientId: 'client-id',
      googleApiKey: 'api-key',
    })
  })

  it('未知の認証モード(typo)を拒否する', () => {
    const env = { VITE_AUTH_MODE: 'goggle' } as unknown as Partial<ImportMetaEnv>
    expect(() => loadConfig(env)).toThrow('VITE_AUTH_MODE')
  })

  it('未知の API モードを拒否する', () => {
    const env = { VITE_API_MODE: 'rael' } as unknown as Partial<ImportMetaEnv>
    expect(() => loadConfig(env)).toThrow('VITE_API_MODE')
  })

  it.each([undefined, '', '/api', 'ftp://example.com', 'not a url'])(
    'real で VITE_API_BASE_URL が %j のときは拒否する',
    (url) => {
      expect(() => loadConfig({ VITE_API_MODE: 'real', VITE_API_BASE_URL: url })).toThrow(
        'VITE_API_BASE_URL',
      )
    },
  )

  it('google で client ID が空なら拒否する', () => {
    expect(() => loadConfig({ VITE_AUTH_MODE: 'google' })).toThrow('VITE_GOOGLE_CLIENT_ID')
  })

  it('本番ビルドでは mock を拒否する', () => {
    expect(() => loadConfig({ PROD: true })).toThrow('mock')
    expect(() =>
      loadConfig({
        PROD: true,
        VITE_API_MODE: 'real',
        VITE_API_BASE_URL: 'https://api.example.com',
      }),
    ).toThrow('mock')
  })
})
