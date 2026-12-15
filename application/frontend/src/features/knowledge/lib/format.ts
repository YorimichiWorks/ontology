import { ApiError } from '@/api'

const FETCH_FAILED = '通信に失敗しました。接続を確認してください。'

export function toErrorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : FETCH_FAILED
}

export function formatDate(iso: string | null): string {
  if (iso === null) {
    return '更新日時なし'
  }
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? '更新日時なし' : date.toLocaleDateString('ja-JP')
}

export function formatDateTime(iso: string | null): string {
  if (iso === null) {
    return '-'
  }
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? '-' : date.toLocaleString('ja-JP')
}
