import { ApiError, createHttpClient } from '@/api'

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

describe('createHttpClient', () => {
  it('ログイン中は Bearer トークンを付ける', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({ ok: true }))
    const client = createHttpClient({ baseUrl: 'http://api', getToken: () => 't', fetchImpl })

    await expect(client.get('/api/v1/x')).resolves.toEqual({ ok: true })

    const [url, init] = fetchImpl.mock.calls[0]!
    expect(url).toBe('http://api/api/v1/x')
    expect(init.headers.Authorization).toBe('Bearer t')
  })

  it('PATCH は JSON の本文を送る', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({ ok: true }))
    const client = createHttpClient({ baseUrl: '', getToken: () => 't', fetchImpl })

    await client.patch('/x', { title: '新' })

    const init = fetchImpl.mock.calls[0]![1]
    expect(init.method).toBe('PATCH')
    expect(init.body).toBe('{"title":"新"}')
    expect(init.headers['Content-Type']).toBe('application/json')
  })

  it('未ログインなら Authorization を付けない', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({}))
    const client = createHttpClient({ baseUrl: '', getToken: () => null, fetchImpl })

    await client.get('/x')

    expect(fetchImpl.mock.calls[0]![1].headers.Authorization).toBeUndefined()
  })

  it('本文を JSON で送る', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({}))
    const client = createHttpClient({ baseUrl: '', getToken: () => null, fetchImpl })

    await client.post('/x', { a: 1 })

    const init = fetchImpl.mock.calls[0]![1]
    expect(init.method).toBe('POST')
    expect(init.body).toBe('{"a":1}')
    expect(init.headers['Content-Type']).toBe('application/json')
  })

  it('エラー応答を ApiError に変換する', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({ message: '見つかりません' }, 404))
    const client = createHttpClient({ baseUrl: '', getToken: () => null, fetchImpl })

    await expect(client.get('/x')).rejects.toMatchObject({
      name: 'ApiError',
      status: 404,
      message: '見つかりません',
    })
  })

  it('本文が JSON でないエラーでも ApiError にする', async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValue(new Response('boom', { status: 502, statusText: 'Bad Gateway' }))
    const client = createHttpClient({ baseUrl: '', getToken: () => null, fetchImpl })

    const error = await client.get('/x').catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).message).toBe('Bad Gateway')
  })

  it('401 のとき onUnauthorized を呼ぶ', async () => {
    const onUnauthorized = vi.fn()
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({ message: 'no' }, 401))
    const client = createHttpClient({
      baseUrl: '',
      getToken: () => 't',
      onUnauthorized,
      fetchImpl,
    })

    await expect(client.get('/x')).rejects.toBeInstanceOf(ApiError)
    expect(onUnauthorized).toHaveBeenCalledOnce()
  })

  it('204 は undefined を返す', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(new Response(null, { status: 204 }))
    const client = createHttpClient({ baseUrl: '', getToken: () => null, fetchImpl })

    await expect(client.delete('/x')).resolves.toBeUndefined()
  })
})

describe('postForm と Retry-After', () => {
  it('FormData をそのまま送り、Content-Type を指定しない', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({ text: 'a' }))
    const client = createHttpClient({ baseUrl: 'http://api', getToken: () => 't', fetchImpl })
    const form = new FormData()
    form.append('image', new Blob(['x'], { type: 'image/png' }), 'a.png')

    await expect(client.postForm('/api/v1/transcriptions', form)).resolves.toEqual({ text: 'a' })

    const [url, init] = fetchImpl.mock.calls[0]!
    expect(url).toBe('http://api/api/v1/transcriptions')
    expect(init.method).toBe('POST')
    expect(init.body).toBe(form)
    expect(init.headers['Content-Type']).toBeUndefined()
    expect(init.headers.Authorization).toBe('Bearer t')
  })

  it('Retry-After を ApiError に載せる', async () => {
    const response = new Response('{"message":"busy"}', {
      status: 429,
      headers: { 'Retry-After': '7' },
    })
    const client = createHttpClient({
      baseUrl: '',
      getToken: () => null,
      fetchImpl: vi.fn().mockResolvedValue(response),
    })

    const error = await client.get('/x').catch((e: unknown) => e)

    expect((error as ApiError).retryAfterSeconds).toBe(7)
  })

  it.each([null, 'soon', 'Wed, 21 Oct 2026 07:28:00 GMT', '-3'])(
    '読めない Retry-After(%s)は undefined にする',
    async (value) => {
      const headers: Record<string, string> = value === null ? {} : { 'Retry-After': value }
      const response = new Response('{"message":"busy"}', { status: 429, headers })
      const client = createHttpClient({
        baseUrl: '',
        getToken: () => null,
        fetchImpl: vi.fn().mockResolvedValue(response),
      })

      const error = await client.get('/x').catch((e: unknown) => e)

      expect((error as ApiError).retryAfterSeconds).toBeUndefined()
    },
  )
})
