import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { ApiClientContext, ApiError } from '@/api'
import type { HttpClient } from '@/api'
import { KnowledgeCreatePage, KnowledgePage } from '@/features/knowledge'
import type { NoteDetail, SourceDetail } from '@/features/knowledge/types'

const NOTE: NoteDetail = {
  id: 'note-1',
  title: '睡眠は記憶を定着させる',
  kind: '主張',
  body: '一行目\n二行目',
  updated_at: '2026-12-01T00:00:00+00:00',
  references: [{ source_id: 'source-1', title: '睡眠の本', location: '第1章' }],
  tags: ['睡眠'],
  related_notes: [{ id: 'note-2', title: '運動の効果' }],
}
const SOURCE: SourceDetail = {
  id: 'source-1',
  title: '睡眠の本',
  kind: 'book',
  url: 'https://example.com/book',
  summary: '要約です。',
  updated_at: null,
  referenced_by: [{ id: 'note-1', title: NOTE.title }],
}
const summary = (id: string, title: string, kind = '主張') => ({
  id,
  title,
  kind,
  updated_at: '2026-12-01T00:00:00+00:00',
})

type Handler = (path: string) => unknown

function fakeClient(routes: Record<string, Handler | unknown>) {
  const respond = async (method: string, path: string) => {
    const key = Object.keys(routes).find((k) => k === `${method} ${path}`)
    if (key === undefined) {
      throw new ApiError(404, `未定義のモック: ${method} ${path}`)
    }
    const value = routes[key]
    const result = typeof value === 'function' ? (value as Handler)(path) : value
    if (result instanceof Error) {
      throw result
    }
    return result
  }
  const client = {
    get: vi.fn((path: string) => respond('GET', path)),
    patch: vi.fn((path: string, body?: unknown) => {
      void body
      return respond('PATCH', path)
    }),
    post: vi.fn((path: string, body?: unknown) => {
      void body
      return respond('POST', path)
    }),
    delete: vi.fn((path: string) => respond('DELETE', path)),
  }
  return client
}

function renderAt(client: ReturnType<typeof fakeClient>, path: string) {
  const router = createMemoryRouter(
    [
      { path: '/knowledge/new/:type', element: <KnowledgeCreatePage /> },
      { path: '/knowledge/:type?/:id?', element: <KnowledgePage /> },
    ],
    { initialEntries: [path] },
  )
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ApiClientContext.Provider value={client as unknown as HttpClient}>
        <RouterProvider router={router} />
      </ApiClientContext.Provider>
    </QueryClientProvider>,
  )
  return router
}

const baseRoutes = {
  'GET /api/v1/tags': { tags: [{ name: '睡眠', note_count: 1 }] },
  'GET /api/v1/notes?limit=20&offset=0': {
    notes: [summary('note-1', NOTE.title), summary('note-2', '運動の効果')],
  },
  'GET /api/v1/notes/note-1': NOTE,
  'GET /api/v1/sources/source-1': SOURCE,
}

describe('ナレッジの画面: 閲覧', () => {
  it('ノートの一覧から選ぶと、本文とリンクを表示する', async () => {
    const client = fakeClient(baseRoutes)
    const router = renderAt(client, '/knowledge/notes')

    await userEvent.click(await screen.findByRole('link', { name: /睡眠は記憶を定着させる/ }))

    expect(router.state.location.pathname).toBe('/knowledge/notes/note-1')
    const detail = screen.getByRole('region', { name: '詳細' })
    expect(await within(detail).findByRole('heading', { name: NOTE.title })).toBeInTheDocument()
    expect(within(detail).getByText(/一行目/)).toHaveClass('whitespace-pre-wrap')
    expect(within(detail).getByRole('link', { name: '睡眠' })).toBeInTheDocument()
    expect(within(detail).getByRole('link', { name: '睡眠の本' })).toBeInTheDocument()
    expect(within(detail).getByText('第1章')).toBeInTheDocument()
    expect(within(detail).getByRole('link', { name: '運動の効果' })).toBeInTheDocument()
  })

  it('本文の HTML をそのまま解釈せず、文字として表示する', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/notes/note-1': { ...NOTE, body: '<img src=x onerror=alert(1)>' },
    })
    renderAt(client, '/knowledge/notes/note-1')

    expect(await screen.findByText('<img src=x onerror=alert(1)>')).toBeInTheDocument()
    expect(document.querySelector('img')).toBeNull()
  })

  it('資料を表示し、http(s) 以外の URL はリンクにしない', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/sources/source-1': { ...SOURCE, url: 'javascript:alert(1)' },
    })
    renderAt(client, '/knowledge/sources/source-1')

    expect(await screen.findByRole('heading', { name: '睡眠の本' })).toBeInTheDocument()
    expect(screen.getByText('javascript:alert(1)').closest('a')).toBeNull()
    expect(screen.getByRole('link', { name: NOTE.title })).toBeInTheDocument()
  })

  it('資料の URL が https ならリンクにする', async () => {
    renderAt(fakeClient(baseRoutes), '/knowledge/sources/source-1')

    const link = await screen.findByRole('link', { name: 'https://example.com/book' })
    expect(link).toHaveAttribute('href', 'https://example.com/book')
    expect(link).toHaveAttribute('rel', expect.stringContaining('noopener'))
  })

  it('種別が不正なら、ノートの一覧へ移る', async () => {
    const router = renderAt(fakeClient(baseRoutes), '/knowledge/unknown')

    await waitFor(() => expect(router.state.location.pathname).toBe('/knowledge/notes'))
  })

  it('一覧が 1 ページ分あるときだけ、続きを読み込める', async () => {
    const first = Array.from({ length: 20 }, (_, i) => summary(`n-${i}`, `ノート${i}`))
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/notes?limit=20&offset=0': { notes: first },
      'GET /api/v1/notes?limit=20&offset=20': { notes: [summary('n-20', '最後のノート')] },
    })
    renderAt(client, '/knowledge/notes')

    await userEvent.click(await screen.findByRole('button', { name: 'さらに読み込む' }))

    expect(await screen.findByText('最後のノート')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'さらに読み込む' })).not.toBeInTheDocument()
  })

  it('取得に失敗したら、理由を表示する', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/notes?limit=20&offset=0': new ApiError(503, 'ナレッジグラフに接続できません。'),
    })
    renderAt(client, '/knowledge/notes')

    expect(await screen.findByRole('alert')).toHaveTextContent('ナレッジグラフに接続できません。')
  })

  it('存在しないノートは、見つからない旨を表示する', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/notes/none': new ApiError(404, 'Note が見つかりません'),
    })
    renderAt(client, '/knowledge/notes/none')

    expect(await screen.findByRole('alert')).toHaveTextContent('Note が見つかりません')
  })
})

describe('ナレッジの画面: 検索と絞り込み', () => {
  it('検索語を送ると検索 API を呼び、選んだ種別の結果だけを出す', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/search?q=%E7%9D%A1%E7%9C%A0': {
        results: [
          { type: 'note', id: 'note-1', title: NOTE.title, kind: '主張' },
          { type: 'source', id: 'source-1', title: '睡眠の本', kind: 'book' },
          { type: 'tag', id: '睡眠', title: '睡眠', kind: null },
        ],
        truncated: false,
      },
    })
    const router = renderAt(client, '/knowledge/notes')
    await screen.findByRole('link', { name: /運動の効果/ })

    await userEvent.type(screen.getByRole('textbox', { name: '検索語' }), '睡眠')
    await userEvent.click(screen.getByRole('button', { name: '検索' }))

    const list = await screen.findByRole('list', { name: '一覧' })
    expect(within(list).getAllByRole('link')).toHaveLength(1)
    expect(within(list).getByRole('link', { name: new RegExp(NOTE.title) })).toBeInTheDocument()
    expect(router.state.location.search).toBe('?q=%E7%9D%A1%E7%9C%A0')

    await userEvent.click(screen.getByRole('link', { name: '資料' }))

    const sources = await screen.findByRole('list', { name: '一覧' })
    expect(within(sources).getByRole('link', { name: /睡眠の本/ })).toBeInTheDocument()
  })

  it('種類とタグで絞り込んで一覧を取得する', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/notes?tag=%E7%9D%A1%E7%9C%A0&kind=%E4%B8%BB%E5%BC%B5&limit=20&offset=0': {
        notes: [summary('note-1', NOTE.title)],
      },
    })
    renderAt(client, '/knowledge/notes')
    await screen.findByRole('link', { name: /運動の効果/ })

    await userEvent.type(screen.getByRole('textbox', { name: '種類で絞り込む' }), '主張')
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'タグで絞り込む' }), '睡眠')
    await userEvent.click(screen.getByRole('button', { name: '検索' }))

    await waitFor(() =>
      expect(screen.queryByRole('link', { name: /運動の効果/ })).not.toBeInTheDocument(),
    )
    expect(screen.getByRole('link', { name: new RegExp(NOTE.title) })).toBeInTheDocument()
  })

  it('タグの一覧は件数つきで出し、選ぶとそのタグのノートを出す', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/notes?tag=%E7%9D%A1%E7%9C%A0&limit=20&offset=0': {
        notes: [summary('note-1', NOTE.title)],
      },
    })
    renderAt(client, '/knowledge/tags')

    await userEvent.click(await screen.findByRole('link', { name: /睡眠.*1 件/ }))

    const detail = screen.getByRole('region', { name: '詳細' })
    expect(await within(detail).findByRole('link', { name: NOTE.title })).toBeInTheDocument()
  })
})

describe('ナレッジの画面: ノートの更新', () => {
  const editRoutes = () => {
    const patch = vi.fn((): NoteDetail => ({ ...NOTE, title: '新しいタイトル' }))
    return {
      patch,
      routes: {
        ...baseRoutes,
        'PATCH /api/v1/notes/note-1': patch,
      },
    }
  }

  it('項目を変えて保存すると、全項目を送り、閲覧に戻る', async () => {
    const { routes } = editRoutes()
    const client = fakeClient(routes)
    renderAt(client, '/knowledge/notes/note-1')

    await userEvent.click(await screen.findByRole('button', { name: '編集' }))
    const title = screen.getByRole('textbox', { name: /タイトル/ })
    await userEvent.clear(title)
    await userEvent.type(title, '新しいタイトル')
    await userEvent.type(screen.getByRole('combobox', { name: 'タグを追加' }), '運動{Enter}')
    await userEvent.click(screen.getByRole('button', { name: 'タグ 睡眠 を外す' }))
    await userEvent.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() => expect(client.patch).toHaveBeenCalled())
    expect(client.patch).toHaveBeenCalledWith('/api/v1/notes/note-1', {
      title: '新しいタイトル',
      kind: '主張',
      body: '一行目\n二行目',
      references: [{ source_id: 'source-1', location: '第1章' }],
      tags: ['運動'],
      related_notes: ['note-2'],
    })
    expect(await screen.findByRole('button', { name: '編集' })).toBeInTheDocument()
  })

  it('必須項目が空なら保存できない', async () => {
    const client = fakeClient(editRoutes().routes)
    renderAt(client, '/knowledge/notes/note-1')

    await userEvent.click(await screen.findByRole('button', { name: '編集' }))
    await userEvent.clear(screen.getByRole('textbox', { name: /本文/ }))

    expect(screen.getByRole('button', { name: '保存' })).toBeDisabled()
  })

  it('保存に失敗したら、編集を続けたまま理由を表示する', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'PATCH /api/v1/notes/note-1': new ApiError(422, 'Note title exceeds the limit'),
    })
    renderAt(client, '/knowledge/notes/note-1')

    await userEvent.click(await screen.findByRole('button', { name: '編集' }))
    await userEvent.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Note title exceeds the limit')
    expect(screen.getByRole('form', { name: 'ノートの編集' })).toBeInTheDocument()
  })

  it('キャンセルすると、送らずに閲覧へ戻る', async () => {
    const client = fakeClient(editRoutes().routes)
    renderAt(client, '/knowledge/notes/note-1')

    await userEvent.click(await screen.findByRole('button', { name: '編集' }))
    await userEvent.click(screen.getByRole('button', { name: 'キャンセル' }))

    expect(client.patch).not.toHaveBeenCalled()
    expect(await screen.findByRole('button', { name: '編集' })).toBeInTheDocument()
  })

  it('資料と関連ノートを検索して追加し、保存に含める', async () => {
    const client = fakeClient({
      ...editRoutes().routes,
      'GET /api/v1/search?q=%E5%8B%95': {
        results: [
          { type: 'source', id: 'source-2', title: '運動の本', kind: 'book' },
          { type: 'note', id: 'note-3', title: '動く習慣', kind: '主張' },
          { type: 'note', id: 'note-1', title: NOTE.title, kind: '主張' },
        ],
        truncated: false,
      },
    })
    renderAt(client, '/knowledge/notes/note-1')
    await userEvent.click(await screen.findByRole('button', { name: '編集' }))

    const sourceSearch = screen.getByRole('search', { name: '資料を探す' })
    await userEvent.type(within(sourceSearch).getByRole('textbox'), '動')
    await userEvent.click(within(sourceSearch).getByRole('button', { name: '探す' }))
    await userEvent.click(await screen.findByRole('button', { name: '運動の本 を追加' }))

    const noteSearch = screen.getByRole('search', { name: '関連ノートを探す' })
    await userEvent.type(within(noteSearch).getByRole('textbox'), '動')
    await userEvent.click(within(noteSearch).getByRole('button', { name: '探す' }))
    // 自分自身は候補に出さない。
    expect(await screen.findByRole('button', { name: '動く習慣 を追加' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: `${NOTE.title} を追加` })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '動く習慣 を追加' }))

    await userEvent.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() => expect(client.patch).toHaveBeenCalled())
    expect(client.patch).toHaveBeenCalledWith(
      '/api/v1/notes/note-1',
      expect.objectContaining({
        references: [
          { source_id: 'source-1', location: '第1章' },
          { source_id: 'source-2', location: null },
        ],
        related_notes: ['note-2', 'note-3'],
      }),
    )
  })
})

describe('ナレッジの画面: 資料の更新', () => {
  it('URL を空にして保存すると、空文字列で削除を伝える', async () => {
    const patch = vi.fn((): SourceDetail => ({ ...SOURCE, url: null }))
    const client = fakeClient({ ...baseRoutes, 'PATCH /api/v1/sources/source-1': patch })
    renderAt(client, '/knowledge/sources/source-1')

    await userEvent.click(await screen.findByRole('button', { name: '編集' }))
    await userEvent.clear(screen.getByRole('textbox', { name: 'URL' }))
    await userEvent.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() => expect(client.patch).toHaveBeenCalled())
    expect(client.patch).toHaveBeenCalledWith('/api/v1/sources/source-1', {
      title: '睡眠の本',
      kind: 'book',
      url: '',
      summary: '要約です。',
    })
  })
})

describe('ナレッジの画面: タグの削除', () => {
  it('使われていないタグは、確認のあと削除して一覧へ戻る', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/notes?tag=%E6%9C%AA%E4%BD%BF%E7%94%A8&limit=20&offset=0': { notes: [] },
      'DELETE /api/v1/tags/%E6%9C%AA%E4%BD%BF%E7%94%A8': { name: '未使用', status: 'deleted' },
    })
    const router = renderAt(client, '/knowledge/tags/未使用')

    await userEvent.click(await screen.findByRole('button', { name: '削除' }))
    expect(client.delete).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: '削除する' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/knowledge/tags'))
    expect(client.delete).toHaveBeenCalledWith('/api/v1/tags/%E6%9C%AA%E4%BD%BF%E7%94%A8')
  })

  it('使用中のタグは、外れることを確認してから force で削除する', async () => {
    let calls = 0
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/notes?tag=%E7%9D%A1%E7%9C%A0&limit=20&offset=0': {
        notes: [summary('note-1', NOTE.title)],
      },
      'DELETE /api/v1/tags/%E7%9D%A1%E7%9C%A0': () => {
        calls += 1
        return new ApiError(409, 'タグはノートに付いています。')
      },
      'DELETE /api/v1/tags/%E7%9D%A1%E7%9C%A0?force=true': { name: '睡眠', status: 'deleted' },
    })
    const router = renderAt(client, '/knowledge/tags/睡眠')

    await userEvent.click(await screen.findByRole('button', { name: '削除' }))
    await userEvent.click(screen.getByRole('button', { name: '削除する' }))

    const group = await screen.findByRole('group', { name: 'タグの削除の確認' })
    expect(group).toHaveTextContent('タグはノートに付いています。')
    expect(group).toHaveTextContent('ノートからこのタグが外れます')
    expect(calls).toBe(1)

    await userEvent.click(within(group).getByRole('button', { name: 'ノートから外して削除' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/knowledge/tags'))
    expect(client.delete).toHaveBeenLastCalledWith('/api/v1/tags/%E7%9D%A1%E7%9C%A0?force=true')
  })

  it('キャンセルすると、削除しない', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/notes?tag=%E7%9D%A1%E7%9C%A0&limit=20&offset=0': { notes: [] },
    })
    renderAt(client, '/knowledge/tags/睡眠')

    await userEvent.click(await screen.findByRole('button', { name: '削除' }))
    await userEvent.click(screen.getByRole('button', { name: 'キャンセル' }))

    expect(client.delete).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: '削除' })).toBeInTheDocument()
  })
})

describe('ナレッジの画面: 新規作成', () => {
  it('ノートを作成すると、入力を送り、作成した詳細を開く', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'POST /api/v1/notes': { id: 'note-9' },
      'GET /api/v1/notes/note-9': { ...NOTE, id: 'note-9', title: '新しいノート' },
    })
    const router = renderAt(client, '/knowledge/new/notes')

    expect(screen.getByRole('button', { name: '保存' })).toBeDisabled()
    await userEvent.type(screen.getByRole('textbox', { name: /タイトル/ }), '新しいノート')
    await userEvent.type(screen.getByRole('textbox', { name: /^種類\s*\*/ }), '主張')
    await userEvent.type(screen.getByRole('textbox', { name: /本文/ }), '本文')
    await userEvent.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByRole('heading', { name: '新しいノート' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/knowledge/notes/note-9')
    expect(client.post).toHaveBeenCalledWith('/api/v1/notes', {
      title: '新しいノート',
      kind: '主張',
      body: '本文',
      references: [],
      tags: [],
      related_notes: [],
    })
  })

  it('資料の作成に失敗したら、入力を残して理由を表示する', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/sources?limit=20&offset=0': { sources: [] },
      'POST /api/v1/sources': new ApiError(409, '同じタイトルがあります。'),
    })
    renderAt(client, '/knowledge/new/sources')

    const title = await screen.findByRole('textbox', { name: /タイトル/ })
    await userEvent.type(title, '睡眠の本')
    await userEvent.type(screen.getByRole('textbox', { name: /^種類\s*\*/ }), 'book')
    await userEvent.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('同じタイトルがあります。')
    expect(title).toHaveValue('睡眠の本')
  })

  it('キャンセルすると、送らずに一覧へ戻る', async () => {
    const client = fakeClient(baseRoutes)
    const router = renderAt(client, '/knowledge/new/notes')

    await userEvent.click(await screen.findByRole('button', { name: 'キャンセル' }))

    expect(router.state.location.pathname).toBe('/knowledge/notes')
    expect(client.post).not.toHaveBeenCalled()
  })

  it('一覧を出さない作成ページで、タブを切り替え、検索条件を保って一覧へ戻る', async () => {
    const router = renderAt(fakeClient(baseRoutes), '/knowledge/new/notes?kind=book')

    expect(screen.queryByRole('region', { name: '検索と一覧' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('link', { name: '資料' }))

    expect(router.state.location.pathname).toBe('/knowledge/new/sources')
    expect(screen.getByRole('form', { name: '資料の新規作成' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '一覧に戻る' })).toHaveAttribute(
      'href',
      '/knowledge/sources?kind=book',
    )
  })

  it('タグは新規作成できない', async () => {
    const router = renderAt(fakeClient(baseRoutes), '/knowledge/new/tags')

    await waitFor(() => expect(router.state.location.pathname).toBe('/knowledge/notes'))
  })
})

describe('ナレッジの画面: ノートと資料の削除', () => {
  it('ノートは、確認のあと削除して一覧へ戻り、削除した詳細は取り直さない', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'DELETE /api/v1/notes/note-1': { id: 'note-1', status: 'deleted' },
    })
    const router = renderAt(client, '/knowledge/notes/note-1')

    await userEvent.click(await screen.findByRole('button', { name: '削除' }))
    expect(client.delete).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: '削除する' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/knowledge/notes'))
    expect(client.delete).toHaveBeenCalledWith('/api/v1/notes/note-1')
    const detailFetches = client.get.mock.calls.filter(([p]) => p === '/api/v1/notes/note-1')
    expect(detailFetches).toHaveLength(1)
  })

  it('キャンセルすると、削除しない', async () => {
    const client = fakeClient(baseRoutes)
    renderAt(client, '/knowledge/notes/note-1')

    await userEvent.click(await screen.findByRole('button', { name: '削除' }))
    await userEvent.click(screen.getByRole('button', { name: 'キャンセル' }))

    expect(client.delete).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: '削除' })).toBeInTheDocument()
  })

  it('参照されている資料は、参照が外れることを確認してから force で削除する', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'GET /api/v1/sources?limit=20&offset=0': { sources: [] },
      'DELETE /api/v1/sources/source-1': new ApiError(409, '資料は参照されています。'),
      'DELETE /api/v1/sources/source-1?force=true': { id: 'source-1', status: 'deleted' },
    })
    const router = renderAt(client, '/knowledge/sources/source-1')

    await userEvent.click(await screen.findByRole('button', { name: '削除' }))
    await userEvent.click(screen.getByRole('button', { name: '削除する' }))

    const group = await screen.findByRole('group', { name: '資料の削除の確認' })
    expect(group).toHaveTextContent('資料は参照されています。')
    expect(group).toHaveTextContent('参照が外れます')
    await userEvent.click(within(group).getByRole('button', { name: '参照を外して削除' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/knowledge/sources'))
    expect(client.delete).toHaveBeenLastCalledWith('/api/v1/sources/source-1?force=true')
  })
})

describe('ナレッジの画面: まとめて削除', () => {
  const sourceRoutes = {
    ...baseRoutes,
    'GET /api/v1/sources?limit=20&offset=0': {
      sources: [summary('source-1', '睡眠の本', 'book'), summary('source-2', '別の本', 'book')],
    },
  }
  const check = async (title: string) =>
    userEvent.click(await screen.findByRole('checkbox', { name: `「${title}」を選択` }))
  const confirmDelete = async () => {
    await userEvent.click(screen.getByRole('button', { name: 'まとめて削除' }))
    await userEvent.click(screen.getByRole('button', { name: '削除する' }))
  }

  it('選択した項目を削除し、開いていた詳細は閉じて取り直さない', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'DELETE /api/v1/notes/note-1': { id: 'note-1', status: 'deleted' },
      // すでに削除されていた項目は、削除できたものとする。
      'DELETE /api/v1/notes/note-2': new ApiError(404, 'ノートがありません。'),
    })
    const router = renderAt(client, '/knowledge/notes/note-1')

    await userEvent.click(await screen.findByRole('checkbox', { name: '表示中をすべて選択' }))
    expect(screen.getByText('2件選択中')).toBeInTheDocument()
    expect(client.delete).not.toHaveBeenCalled()
    await confirmDelete()

    await waitFor(() => expect(router.state.location.pathname).toBe('/knowledge/notes'))
    expect(client.delete).toHaveBeenCalledTimes(2)
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    const detailFetches = client.get.mock.calls.filter(([p]) => p === '/api/v1/notes/note-1')
    expect(detailFetches).toHaveLength(1)
  })

  it('キャンセルすると削除せず、選択は残る', async () => {
    const client = fakeClient(baseRoutes)
    renderAt(client, '/knowledge/notes')

    await check('運動の効果')
    await userEvent.click(screen.getByRole('button', { name: 'まとめて削除' }))
    expect(screen.getByRole('checkbox', { name: '「運動の効果」を選択' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'キャンセル' }))

    expect(client.delete).not.toHaveBeenCalled()
    expect(screen.getByRole('checkbox', { name: '「運動の効果」を選択' })).toBeChecked()
  })

  it('使用中の項目は残し、確認のあと force で削除する', async () => {
    const client = fakeClient({
      ...sourceRoutes,
      'DELETE /api/v1/sources/source-1': new ApiError(409, '参照されています。'),
      'DELETE /api/v1/sources/source-1?force=true': { id: 'source-1', status: 'deleted' },
      'DELETE /api/v1/sources/source-2': { id: 'source-2', status: 'deleted' },
    })
    renderAt(client, '/knowledge/sources')

    await check('睡眠の本')
    await check('別の本')
    await confirmDelete()

    const group = await screen.findByRole('group', { name: '使用中の項目の削除の確認' })
    expect(group).toHaveTextContent('1件はノートから参照されているため')
    expect(group).toHaveTextContent('睡眠の本')
    expect(group).not.toHaveTextContent('別の本')
    expect(client.delete).not.toHaveBeenCalledWith('/api/v1/sources/source-1?force=true')

    await userEvent.click(within(group).getByRole('button', { name: '参照を外して削除' }))

    await waitFor(() => expect(group).not.toBeInTheDocument())
    expect(client.delete).toHaveBeenLastCalledWith('/api/v1/sources/source-1?force=true')
  })

  it('一部が失敗したら理由を表示し、失敗した項目の選択を残す', async () => {
    const client = fakeClient({
      ...sourceRoutes,
      'DELETE /api/v1/sources/source-1': new ApiError(503, '接続できません。'),
      'DELETE /api/v1/sources/source-2': { id: 'source-2', status: 'deleted' },
    })
    renderAt(client, '/knowledge/sources')

    await check('睡眠の本')
    await check('別の本')
    await confirmDelete()

    expect(await screen.findByRole('alert')).toHaveTextContent('睡眠の本: 接続できません。')
    expect(screen.getByRole('checkbox', { name: '「睡眠の本」を選択' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: '「別の本」を選択' })).not.toBeChecked()
  })

  it('種別を切り替えると、選択を解除する', async () => {
    renderAt(fakeClient(sourceRoutes), '/knowledge/notes')

    await check('運動の効果')
    await userEvent.click(screen.getByRole('link', { name: '資料' }))
    await userEvent.click(screen.getByRole('link', { name: 'ノート' }))

    expect(await screen.findByRole('checkbox', { name: '「運動の効果」を選択' })).not.toBeChecked()
  })
})

describe('ナレッジの画面: JSON から一括作成', () => {
  const BATCH = {
    sources: [{ key: 's1', title: '新しい本', kind: 'book' }],
    notes: [
      { title: '新しいノート', kind: '主張', body: '本文', references: [{ source_key: 's1' }] },
    ],
  }
  const jsonFile = (content: string) =>
    new File([content], 'batch.json', { type: 'application/json' })

  async function upload(content: string) {
    await userEvent.upload(await screen.findByLabelText('JSON ファイル'), jsonFile(content))
  }

  it('内容を確認してから登録し、作成した項目へのリンクを出す', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'POST /api/v1/imports': {
        sources: [{ id: 'source-9', title: '新しい本', key: 's1' }],
        notes: [{ id: 'note-9', title: '新しいノート', key: null }],
      },
    })
    renderAt(client, '/knowledge/new/notes')

    await userEvent.click(screen.getByRole('link', { name: 'JSON から一括作成' }))
    expect(screen.getByRole('button', { name: '登録する' })).toBeDisabled()
    await upload(JSON.stringify(BATCH))

    const preview = await screen.findByRole('region', { name: '登録する内容' })
    expect(preview).toHaveTextContent('資料 1 件')
    expect(preview).toHaveTextContent('新しいノート')
    expect(client.post).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: '登録する' }))

    expect(await screen.findByRole('status')).toHaveTextContent('資料 1 件、ノート 1 件')
    expect(screen.getByRole('link', { name: '新しい本' })).toHaveAttribute(
      'href',
      '/knowledge/sources/source-9',
    )
    expect(client.post).toHaveBeenCalledWith('/api/v1/imports', BATCH)
  })

  it('登録に失敗したら、理由を表示して選び直せる', async () => {
    const client = fakeClient({
      ...baseRoutes,
      'POST /api/v1/imports': new ApiError(409, 'notes[0]: Same title already exists: note-1'),
    })
    renderAt(client, '/knowledge/new/json')

    await upload(JSON.stringify(BATCH))
    await userEvent.click(await screen.findByRole('button', { name: '登録する' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Same title already exists')
    expect(screen.getByLabelText('JSON ファイル')).toBeEnabled()
  })

  it.each([
    ['壊れた JSON', '{', 'JSON として読み取れません。'],
    ['未知の項目', '{"tags": []}', 'sources と notes だけ'],
    ['title のない項目', '{"notes": [{}]}', 'title を持つオブジェクトの配列'],
    ['空', '{"notes": []}', '作成する資料またはノートがありません。'],
    [
      '101 件',
      JSON.stringify({ sources: Array.from({ length: 101 }, () => ({ title: 't' })) }),
      '合計 100 件まで',
    ],
    ['1 MiB 超', JSON.stringify({ notes: [{ title: 'a'.repeat(1024 * 1024) }] }), '1 MiB'],
  ])('%s は送らない', async (_, content, message) => {
    const client = fakeClient(baseRoutes)
    renderAt(client, '/knowledge/new/json')

    await upload(content)

    expect(await screen.findByRole('alert')).toHaveTextContent(message)
    expect(screen.getByRole('button', { name: '登録する' })).toBeDisabled()
    expect(client.post).not.toHaveBeenCalled()
  })
})
