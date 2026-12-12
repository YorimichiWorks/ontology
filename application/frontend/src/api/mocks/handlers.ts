import { delay, http, HttpResponse } from 'msw'

// 実 API が未実装の間、機能ごとのハンドラーをここに足してモックで開発する。
// エンドポイントは docs/application/frontend/api-contract.md の取り決めに従う。
export const handlers = [
  http.get('*/api/v1/health', () => HttpResponse.json({ status: 'ok' })),

  // ログインの確認。モックでは全員を許可する。
  http.get('*/api/v1/me', () => HttpResponse.json({ email: 'dev@example.com' })),

  // 画像 1 枚の文字起こし。ファイル名に "fail" を含むと 502、"busy" を含むと 429 を返す。
  http.post('*/api/v1/transcriptions', async ({ request }) => {
    const image = (await request.formData()).get('image')
    if (!(image instanceof File)) {
      return HttpResponse.json({ message: 'image に画像を指定してください。' }, { status: 422 })
    }
    await delay(300)
    if (image.name.includes('busy')) {
      return HttpResponse.json(
        { message: '混み合っています。時間をおいて再試行してください。' },
        { status: 429, headers: { 'Retry-After': '1' } },
      )
    }
    if (image.name.includes('fail')) {
      return HttpResponse.json({ message: '文字起こしに失敗しました。' }, { status: 502 })
    }
    return HttpResponse.json({ text: `${image.name} の本文です。\nモックの文字起こしです。` })
  }),

  // ページ順の本文を連結する。整形は backend の仕事なので、モックは単純に連結する。
  http.post('*/api/v1/transcripts/format', async ({ request }) => {
    const { pages } = (await request.json()) as { pages: { text: string; failed: boolean }[] }
    const failedPages = pages.flatMap((page, index) => (page.failed ? [index + 1] : []))
    const text = pages
      .map((page, index) => (page.failed ? `[p.${index + 1} 認識失敗]` : page.text))
      .join('\n\n')
    const sections = pages.length > 0 ? [{ heading: null, body: text }] : []
    return HttpResponse.json({ text, sections, failed_pages: failedPages })
  }),
]
