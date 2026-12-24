import {
  BookOpen,
  Camera,
  ClipboardCheck,
  FileText,
  FilePenLine,
  House,
  Settings,
  Waypoints,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export interface NavItem {
  path: string
  label: string
  /** ホームのカードに出す一言の説明。 */
  description: string
  icon: LucideIcon
}

/** サイドバーに並べるページ。ページ自体は router.tsx にも登録する。 */
export const navItems: NavItem[] = [
  { path: '/', label: 'ホーム', description: '概要とショートカット', icon: House },
  {
    path: '/knowledge',
    label: 'ナレッジ',
    description: 'ノート、資料、タグを検索して更新する',
    icon: BookOpen,
  },
  { path: '/graph', label: 'グラフ', description: 'つながりを可視化して眺める', icon: Waypoints },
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
    path: '/revision',
    label: 'テキスト校正',
    description: 'AIで文章を整え、変更箇所を比較する',
    icon: FilePenLine,
  },
  { path: '/settings', label: '設定', description: 'テーマなどの表示設定', icon: Settings },
]
