// pdf.js が実行時に取得するファイル(日本語の CMap、標準フォント、画像のデコーダー)を配信する。
import { readFileSync, readdirSync } from 'node:fs'
import path from 'node:path'
import type { Plugin } from 'vite'

const root = path.resolve(import.meta.dirname, '../node_modules/pdfjs-dist')

// WebAssembly は CSP で使えないため、JavaScript 版のデコーダーだけを含める。
const INCLUDED = [
  { directory: 'cmaps', pattern: /./ },
  { directory: 'standard_fonts', pattern: /./ },
  { directory: 'wasm', pattern: /_nowasm_fallback\.js$|^LICENSE_.*(JBIG2|OPENJPEG)$/ },
]

export function pdfjsAssets(): Plugin {
  const { version } = JSON.parse(readFileSync(path.join(root, 'package.json'), 'utf8')) as {
    version: string
  }
  const prefix = `/assets/pdfjs-${version}` as const
  const files = new Map<string, string>(
    INCLUDED.flatMap(({ directory, pattern }) =>
      readdirSync(path.join(root, directory))
        .filter((name) => pattern.test(name))
        .map((name) => [`${directory}/${name}`, path.join(root, directory, name)] as const),
    ),
  )

  return {
    name: 'pdfjs-assets',
    configureServer(server) {
      server.middlewares.use(prefix, (request, response, next) => {
        const name = (request.url ?? '').split('?')[0]!.slice(1)
        const file = files.get(name)
        if (file === undefined) {
          next()
          return
        }
        response.setHeader(
          'Content-Type',
          name.endsWith('.js') ? 'text/javascript' : 'application/octet-stream',
        )
        response.end(readFileSync(file))
      })
    },
    generateBundle() {
      for (const [name, file] of files) {
        this.emitFile({
          type: 'asset',
          fileName: `${prefix.slice(1)}/${name}`,
          source: readFileSync(file),
        })
      }
    },
  }
}
