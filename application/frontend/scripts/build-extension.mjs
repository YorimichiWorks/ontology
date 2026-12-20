/* global process, console, URL */
// デプロイ先からの接続を許可した拡張機能を、Git で管理しないフォルダに作る。
// デプロイ先の URL は公開しない値のため、リポジトリには書かない。
import { cpSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import path from 'node:path'

const root = path.resolve(import.meta.dirname, '..')
const originsPattern = /^const origins = \[(.*)\]$/m

export function buildExtension(url, outDir = path.join(root, 'chrome-extension-deployed')) {
  const { protocol, hostname, origin } = new URL(url)
  if (protocol !== 'https:' || !/^[a-z0-9.-]+$/.test(hostname)) {
    throw new Error('https:// で始まるデプロイ先の URL を指定してください')
  }

  rmSync(outDir, { recursive: true, force: true })
  cpSync(path.join(root, 'chrome-extension'), outDir, { recursive: true })

  const manifestPath = path.join(outDir, 'manifest.json')
  const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'))
  manifest.externally_connectable.matches.push(`https://${hostname}/*`)
  writeFileSync(manifestPath, `${JSON.stringify(manifest, null, 2)}\n`)

  const workerPath = path.join(outDir, 'worker.js')
  const worker = readFileSync(workerPath, 'utf8')
  if (!originsPattern.test(worker)) throw new Error('worker.js の origins が見つかりません')
  writeFileSync(
    workerPath,
    worker.replace(originsPattern, (_, list) => `const origins = [${list}, '${origin}']`),
  )
  return outDir
}

if (process.argv[1] === import.meta.filename) {
  try {
    console.log(`作成しました: ${buildExtension(process.argv[2])}`)
  } catch (error) {
    console.error(error.message)
    process.exitCode = 1
  }
}
