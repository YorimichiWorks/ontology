import {
  BookOpen,
  Camera,
  ClipboardCheck,
  FileCode2,
  FileText,
  House,
  Plus,
  Settings,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export interface NavItem {
  path: string
  label: string
  /** ホームのカードに出す一言の説明。 */
  description: string
  icon: LucideIcon
  /** 下に並べるサブ項目。 */
  children?: NavSubItem[]
}

export interface NavSubItem {
  path: string
  label: string
  /** 選択中とみなすパスの先頭。省略すると path。 */
  match?: string
  /** 指定した項目は、サイドバーを折りたたんだときもアイコンで出す。 */
  icon?: LucideIcon
  /** 親の項目の画面から移るときに、URL の検索条件を引き継ぐ。 */
  keepSearch?: boolean
}

/** サイドバーに並べるページ。ページ自体は router.tsx にも登録する。 */
export const navItems: NavItem[] = [
  { path: '/', label: 'ホーム', description: '概要とショートカット', icon: House },
  {
    path: '/knowledge',
    label: 'ナレッジ',
    description: 'ノート、資料、タグを検索して更新する',
    icon: BookOpen,
    children: [
      { path: '/knowledge', label: '一覧・検索' },
      {
        path: '/knowledge/new/notes',
        label: '新規作成',
        match: '/knowledge/new',
        icon: Plus,
        keepSearch: true,
      },
    ],
  },
  {
    path: '/inspection',
    label: '検査',
    description: 'グラフのデータの不備を調べる',
    icon: ClipboardCheck,
  },
  {
    path: '/capture',
    label: '画面キャプチャ',
    description: 'スライドなどの画面を自動で撮影して保存する',
    icon: Camera,
  },
  {
    path: '/transcription',
    label: '文字起こし',
    description: '本の画像をテキストにする',
    icon: FileText,
  },
  {
    path: '/markdown-conversion',
    label: 'Markdown変換',
    description: '書籍テキストの章見出しをMarkdownに変換する',
    icon: FileCode2,
  },
  { path: '/settings', label: '設定', description: 'テーマなどの表示設定', icon: Settings },
]
