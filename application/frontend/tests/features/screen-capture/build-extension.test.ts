import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'

type Script = { buildExtension(url: string, outDir: string): string }

let outDir: string
const load = () => vi.importActual<Script>('../../../scripts/build-extension.mjs')
const read = (name: string) => readFileSync(path.join(outDir, name), 'utf8')

beforeEach(() => {
  outDir = mkdtempSync(path.join(tmpdir(), 'extension-'))
})
afterEach(() => rmSync(outDir, { recursive: true, force: true }))

it('デプロイ先を接続元に追加する。localhost は残す', async () => {
  const { buildExtension } = await load()
  buildExtension('https://app.example.org/capture', outDir)

  expect(JSON.parse(read('manifest.json')).externally_connectable.matches).toEqual([
    'http://localhost/*',
    'http://127.0.0.1/*',
    'https://app.example.org/*',
  ])
  expect(read('worker.js')).toContain(
    "const origins = ['http://localhost:5173', 'http://127.0.0.1:5173', 'https://app.example.org']",
  )
})

it.each(['', 'http://app.example.org', 'https://*.run.app'])(
  '許可できない URL は拒否する: %s',
  async (url) => {
    const { buildExtension } = await load()
    expect(() => buildExtension(url, outDir)).toThrow()
  },
)
