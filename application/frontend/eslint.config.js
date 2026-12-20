import js from '@eslint/js'
import reactHooks from 'eslint-plugin-react-hooks'
import globals from 'globals'
import tseslint from 'typescript-eslint'

// 依存ルール: docs/application/frontend/overview.md の「依存ルール」に対応する。
const restrict = (patterns) => ({
  'no-restricted-imports': ['error', { patterns }],
})

const forbid = (group, message) => ({ group, message })

export default tseslint.config(
  { ignores: ['dist', 'node_modules', 'chrome-extension-deployed', 'public/mockServiceWorker.js'] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ['**/*.{ts,tsx}'],
    languageOptions: { globals: globals.browser },
    plugins: { 'react-hooks': reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      '@typescript-eslint/consistent-type-imports': 'error',
    },
  },
  {
    files: ['src/shared/**'],
    rules: restrict([
      forbid(['@/app', '@/features', '@/api', '@/auth'], 'shared/ は機能・API・認証に依存しない'),
    ]),
  },
  {
    files: ['src/api/**', 'src/auth/**', 'src/config/**'],
    rules: restrict([
      forbid(['@/app', '@/features'], '下位層から app/ や features/ を import しない'),
    ]),
  },
  {
    files: ['src/features/**'],
    rules: restrict([
      forbid(['@/app', '@/auth'], 'features/ は app/ と auth/ に依存しない'),
      forbid(['@/features'], '機能同士を直接 import しない。共通化するなら shared/ に出す'),
    ]),
  },
  {
    files: ['src/app/**'],
    rules: restrict([forbid(['@/features/*/*'], '機能は index.ts の公開物だけを import する')]),
  },
)
