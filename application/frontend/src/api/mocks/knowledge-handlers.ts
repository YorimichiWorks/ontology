import { delay, http, HttpResponse } from 'msw'

// ノート・資料・タグのモック。メモリ上のデータを、ページの再読み込みまで保持する。
// 応答の形は docs/application/frontend/api-contract.md に従う。

interface Note {
  id: string
  title: string
  kind: string
  body: string
  updated_at: string
  references: { source_id: string; location: string | null }[]
  tags: string[]
  related_notes: string[]
}

interface Source {
  id: string
  title: string
  kind: string
  url: string | null
  summary: string | null
  updated_at: string
}

const at = (day: number) => new Date(Date.UTC(2026, 11, day)).toISOString()

const sources: Source[] = [
  {
    id: 'source-0001',
    title: '睡眠こそ最強の解決策である',
    kind: 'book',
    url: 'https://example.com/sleep',
    summary: '睡眠の科学についての本。',
    updated_at: at(10),
  },
  {
    id: 'source-0002',
    title: '習慣の力',
    kind: 'book',
    url: null,
    summary: null,
    updated_at: at(8),
  },
]

const notes: Note[] = Array.from({ length: 45 }, (_, i) => {
  const n = i + 1
  return {
    id: `note-${String(n).padStart(4, '0')}`,
    title: n === 1 ? '睡眠は記憶を定着させる' : `モックのノート ${n}`,
    kind: n % 3 === 0 ? '要約' : '主張',
    body: `ノート ${n} の本文です。\n複数行のプレーンテキストを表示します。`,
    updated_at: at(28 - Math.floor(i / 2)),
    references: n % 2 === 1 ? [{ source_id: 'source-0001', location: '第1章' }] : [],
    tags: n % 2 === 1 ? ['睡眠', '学習'] : ['習慣'],
    related_notes: n === 1 ? ['note-0002'] : [],
  }
})

const NOT_FOUND = (label: string) =>
  HttpResponse.json({ message: `${label} が見つかりません` }, { status: 404 })

const DUPLICATE = (label: string) =>
  HttpResponse.json({ message: `${label} の同じタイトルがすでにあります` }, { status: 409 })

const byUpdated = <T extends { updated_at: string; id: string }>(items: T[]) =>
  [...items].sort((a, b) => b.updated_at.localeCompare(a.updated_at) || a.id.localeCompare(b.id))

const page = <T>(items: T[], url: URL): T[] => {
  const limit = Number(url.searchParams.get('limit') ?? 20)
  const offset = Number(url.searchParams.get('offset') ?? 0)
  return items.slice(offset, offset + limit)
}

const summary = ({ id, title, kind, updated_at }: Note | Source) => ({
  id,
  title,
  kind,
  updated_at,
})

const titleOf = (items: { id: string; title: string }[], id: string) =>
  items.find((item) => item.id === id)?.title ?? id

const noteDetail = (note: Note) => ({
  id: note.id,
  title: note.title,
  kind: note.kind,
  body: note.body,
  updated_at: note.updated_at,
  references: note.references.map((r) => ({ ...r, title: titleOf(sources, r.source_id) })),
  tags: note.tags,
  related_notes: note.related_notes.map((id) => ({ id, title: titleOf(notes, id) })),
})

const sourceDetail = (source: Source) => ({
  ...source,
  referenced_by: notes
    .filter((n) => n.references.some((r) => r.source_id === source.id))
    .map((n) => ({ id: n.id, title: n.title })),
})

const tagCounts = () => {
  const counts = new Map<string, number>([['未使用のタグ', 0]])
  for (const note of notes) {
    for (const tag of note.tags) {
      counts.set(tag, (counts.get(tag) ?? 0) + 1)
    }
  }
  return [...counts]
    .map(([name, note_count]) => ({ name, note_count }))
    .sort((a, b) => b.note_count - a.note_count || a.name.localeCompare(b.name))
}

export const knowledgeHandlers = [
  http.get('*/api/v1/notes', async ({ request }) => {
    const url = new URL(request.url)
    const tag = url.searchParams.get('tag')
    const kind = url.searchParams.get('kind')
    await delay(150)
    const matched = notes.filter(
      (n) => (tag === null || n.tags.includes(tag)) && (kind === null || n.kind === kind),
    )
    return HttpResponse.json({ notes: page(byUpdated(matched), url).map(summary) })
  }),

  http.get('*/api/v1/notes/:id', async ({ params }) => {
    await delay(150)
    const note = notes.find((n) => n.id === params.id)
    return note === undefined ? NOT_FOUND('Note') : HttpResponse.json(noteDetail(note))
  }),

  // 指定した項目だけを変更し、リレーションは指定した種類ごとに置き換える。
  http.patch('*/api/v1/notes/:id', async ({ params, request }) => {
    const note = notes.find((n) => n.id === params.id)
    if (note === undefined) {
      return NOT_FOUND('Note')
    }
    const patch = (await request.json()) as Partial<Note> & { title?: string }
    if (patch.title !== undefined && patch.title.trim() === '') {
      return HttpResponse.json({ message: 'Note title must not be blank' }, { status: 422 })
    }
    await delay(300)
    Object.assign(note, {
      ...(patch.title !== undefined && { title: patch.title.trim() }),
      ...(patch.kind !== undefined && { kind: patch.kind.trim() }),
      ...(patch.body !== undefined && { body: patch.body }),
      ...(patch.references !== undefined && { references: patch.references }),
      ...(patch.tags !== undefined && { tags: patch.tags.map((t) => t.trim()) }),
      ...(patch.related_notes !== undefined && { related_notes: patch.related_notes }),
      updated_at: new Date().toISOString(),
    })
    return HttpResponse.json(noteDetail(note))
  }),

  http.post('*/api/v1/notes', async ({ request }) => {
    const input = (await request.json()) as Omit<Note, 'id' | 'updated_at'>
    if (notes.some((n) => n.title === input.title.trim())) {
      return DUPLICATE('Note')
    }
    await delay(300)
    const id = `note-${crypto.randomUUID().slice(0, 12)}`
    notes.push({
      ...input,
      id,
      title: input.title.trim(),
      kind: input.kind.trim(),
      updated_at: new Date().toISOString(),
    })
    return HttpResponse.json({ id }, { status: 201 })
  }),

  // タイトルの重複だけを調べて追加する。値の検査は backend に任せ、モックでは省く。
  http.post('*/api/v1/imports', async ({ request }) => {
    const input = (await request.json()) as {
      sources?: (Partial<Source> & { key?: string })[]
      notes?: (Omit<Partial<Note>, 'references'> & {
        key?: string
        references?: { source_id?: string; source_key?: string; location?: string }[]
        related_note_keys?: string[]
      })[]
    }
    const newSources = (input.sources ?? []).map((item) => ({
      item,
      id: `source-${crypto.randomUUID().slice(0, 12)}`,
      title: item.title!.trim(),
    }))
    const newNotes = (input.notes ?? []).map((item) => ({
      item,
      id: `note-${crypto.randomUUID().slice(0, 12)}`,
      title: item.title!.trim(),
    }))
    if (newSources.some(({ title }) => sources.some((s) => s.title === title))) {
      return DUPLICATE('Source')
    }
    if (newNotes.some(({ title }) => notes.some((n) => n.title === title))) {
      return DUPLICATE('Note')
    }
    await delay(300)
    const updated_at = new Date().toISOString()
    for (const { item, id, title } of newSources) {
      sources.push({
        id,
        title,
        kind: item.kind ?? '',
        url: item.url ?? null,
        summary: item.summary ?? null,
        updated_at,
      })
    }
    for (const { item, id, title } of newNotes) {
      notes.push({
        id,
        title,
        kind: item.kind ?? '',
        body: item.body ?? '',
        updated_at,
        references: (item.references ?? []).map((r) => ({
          source_id: r.source_id ?? newSources.find((s) => s.item.key === r.source_key)?.id ?? '',
          location: r.location ?? null,
        })),
        tags: item.tags ?? [],
        related_notes: [
          ...(item.related_notes ?? []),
          ...(item.related_note_keys ?? []).map(
            (key) => newNotes.find((n) => n.item.key === key)?.id ?? '',
          ),
        ],
      })
    }
    const created = ({
      item,
      id,
      title,
    }: {
      item: { key?: string }
      id: string
      title: string
    }) => ({ id, title, key: item.key ?? null })
    return HttpResponse.json(
      { sources: newSources.map(created), notes: newNotes.map(created) },
      { status: 201 },
    )
  }),

  // 他のノートからの関連も外す。
  http.delete('*/api/v1/notes/:id', async ({ params }) => {
    const index = notes.findIndex((n) => n.id === params.id)
    if (index === -1) {
      return NOT_FOUND('Note')
    }
    await delay(300)
    notes.splice(index, 1)
    for (const note of notes) {
      note.related_notes = note.related_notes.filter((id) => id !== params.id)
    }
    return HttpResponse.json({ id: params.id, status: 'deleted' })
  }),

  http.post('*/api/v1/sources', async ({ request }) => {
    const input = (await request.json()) as Record<'title' | 'kind' | 'url' | 'summary', string>
    if (sources.some((s) => s.title === input.title.trim())) {
      return DUPLICATE('Source')
    }
    await delay(300)
    const id = `source-${crypto.randomUUID().slice(0, 12)}`
    sources.push({
      id,
      title: input.title.trim(),
      kind: input.kind.trim(),
      url: input.url.trim() || null,
      summary: input.summary.trim() || null,
      updated_at: new Date().toISOString(),
    })
    return HttpResponse.json({ id }, { status: 201 })
  }),

  // 参照されている資料は、force=true がないと 409 にする。
  http.delete('*/api/v1/sources/:id', async ({ params, request }) => {
    const index = sources.findIndex((s) => s.id === params.id)
    if (index === -1) {
      return NOT_FOUND('Source')
    }
    const force = new URL(request.url).searchParams.get('force') === 'true'
    const used = notes.filter((n) => n.references.some((r) => r.source_id === params.id))
    if (used.length > 0 && !force) {
      return HttpResponse.json({ message: '資料はノートから参照されています。' }, { status: 409 })
    }
    await delay(300)
    sources.splice(index, 1)
    for (const note of used) {
      note.references = note.references.filter((r) => r.source_id !== params.id)
    }
    return HttpResponse.json({ id: params.id, status: 'deleted' })
  }),

  http.get('*/api/v1/sources', async ({ request }) => {
    const url = new URL(request.url)
    const kind = url.searchParams.get('kind')
    await delay(150)
    const matched = sources.filter((s) => kind === null || s.kind === kind)
    return HttpResponse.json({ sources: page(byUpdated(matched), url).map(summary) })
  }),

  http.get('*/api/v1/sources/:id', async ({ params }) => {
    await delay(150)
    const source = sources.find((s) => s.id === params.id)
    return source === undefined ? NOT_FOUND('Source') : HttpResponse.json(sourceDetail(source))
  }),

  http.patch('*/api/v1/sources/:id', async ({ params, request }) => {
    const source = sources.find((s) => s.id === params.id)
    if (source === undefined) {
      return NOT_FOUND('Source')
    }
    const patch = (await request.json()) as Partial<Record<keyof Source, string>>
    await delay(300)
    Object.assign(source, {
      ...(patch.title !== undefined && { title: patch.title.trim() }),
      ...(patch.kind !== undefined && { kind: patch.kind.trim() }),
      ...(patch.url !== undefined && { url: patch.url.trim() || null }),
      ...(patch.summary !== undefined && { summary: patch.summary.trim() || null }),
      updated_at: new Date().toISOString(),
    })
    return HttpResponse.json(sourceDetail(source))
  }),

  http.get('*/api/v1/tags', async () => {
    await delay(100)
    return HttpResponse.json({ tags: tagCounts() })
  }),

  // 使用中のタグは、force=true がないと 409 にする。
  http.delete('*/api/v1/tags/:name', async ({ params, request }) => {
    const name = decodeURIComponent(String(params.name))
    const force = new URL(request.url).searchParams.get('force') === 'true'
    const used = notes.filter((n) => n.tags.includes(name))
    if (!tagCounts().some((t) => t.name === name)) {
      return NOT_FOUND('Tag')
    }
    if (used.length > 0 && !force) {
      return HttpResponse.json(
        {
          message: `タグ (name=${name}) はノートに付いています。削除するには force=true を指定してください。`,
        },
        { status: 409 },
      )
    }
    for (const note of used) {
      note.tags = note.tags.filter((t) => t !== name)
    }
    return HttpResponse.json({ name, status: 'deleted' })
  }),

  // 起点ノードだけを返す。モックでは、ID の完全一致か、文字列への部分一致で選ぶ。
  http.get('*/api/v1/search', async ({ request }) => {
    const raw = (new URL(request.url).searchParams.get('q') ?? '').trim()
    const q = raw.toLowerCase()
    if (q === '') {
      return HttpResponse.json({ message: 'name must not be blank' }, { status: 422 })
    }
    await delay(200)
    const hit = (title: string) => title.toLowerCase().includes(q)
    // ID が一致したら、その項目だけを返す。
    const isId = [...notes, ...sources].some((item) => item.id === raw)
    const matches = (id: string, ...texts: string[]) => (isId ? id === raw : texts.some(hit))
    const results = [
      ...notes
        .filter((n) => matches(n.id, n.title, n.body))
        .map((n) => ({ type: 'note', id: n.id, title: n.title, kind: n.kind })),
      ...sources
        .filter((s) => matches(s.id, s.title, s.summary ?? ''))
        .map((s) => ({ type: 'source', id: s.id, title: s.title, kind: s.kind })),
      ...tagCounts()
        .filter((t) => !isId && hit(t.name))
        .map((t) => ({ type: 'tag', id: t.name, title: t.name, kind: null })),
    ]
    return HttpResponse.json({ results: results.slice(0, 20), truncated: results.length > 20 })
  }),
]
