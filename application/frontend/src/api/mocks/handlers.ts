import { delay, http, HttpResponse } from 'msw'
import { knowledgeHandlers } from './knowledge-handlers'

// 実 API が未実装の間、機能ごとのハンドラーをここに足してモックで開発する。
// エンドポイントは docs/application/frontend/api-contract.md の取り決めに従う。
export const handlers = [
  http.get('*/api/v1/health', () => HttpResponse.json({ status: 'ok' })),

  // ログインの確認。モックでは全員を許可する。
  http.get('*/api/v1/me', () => HttpResponse.json({ email: 'dev@example.com' })),

  // 開発用。単独行の章番号だけを変換し、外部サービスは呼ばない。
  http.post('*/api/v1/markdown-conversions', async ({ request }) => {
    const file = (await request.formData()).get('file')
    if (!(file instanceof File)) {
      return HttpResponse.json({ message: 'ファイルを選択してください。' }, { status: 422 })
    }
    const lines = (await file.text()).split(/\r?\n/)
    const chapters = lines.flatMap((title, i) =>
      /^(?:第[0-9０-９]+章|序章|終章|最終章)$/.test(title)
        ? [{ id: i + 1, title, start_line: i + 1, end_line: i + 1 }]
        : [],
    )
    for (const chapter of chapters) lines[chapter.start_line - 1] = '## ' + chapter.title
    return HttpResponse.json({
      status: 'review_required',
      file_name: file.name.slice(0, -4) + '.md',
      markdown: chapters.length ? lines.join('\n') : null,
      chapters,
      warnings: [
        'モック表示です。単独行の章番号だけを変換し、Gemini判定とクラウド保存は行いません。',
      ],
      candidate_count: chapters.length,
      llm_calls: 0,
      archived: false,
    })
  }),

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
    return HttpResponse.json({ text, failed_pages: failedPages })
  }),

  // グラフの検査。モックでは、重要度の異なる指摘を固定で返す。
  http.post('*/api/v1/inspections', async () => {
    await delay(500)
    return HttpResponse.json({
      generated_at: new Date().toISOString(),
      counts: { notes: 42, sources: 8, tags: 15 },
      findings: [
        {
          rule: 'duplicate-id',
          severity: 'error',
          targets: ['note-0001'],
          message: 'Note の id が 2 件のノードで重複',
        },
        {
          rule: 'missing-property',
          severity: 'error',
          targets: ['note-0002'],
          message: 'Note の必須項目が未設定: body',
        },
        ...['睡眠', '読書', '運動'].map((name) => ({
          rule: 'unused-tag',
          severity: 'warning',
          targets: [name],
          message: '使われていないタグ',
        })),
        {
          rule: 'tag-variant',
          severity: 'warning',
          targets: ['Python', 'ｐｙｔｈｏｎ'],
          message: '表記ゆれの可能性があるタグ',
        },
        ...Array.from({ length: 60 }, (_, i) => ({
          rule: 'note-without-reference',
          severity: 'info',
          targets: [`note-${String(i + 10).padStart(4, '0')}`],
          message: '参照元がないノート',
        })),
      ],
    })
  }),

  ...knowledgeHandlers,
]
