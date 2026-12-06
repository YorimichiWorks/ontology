import { http, HttpResponse } from 'msw'

// 実 API が未実装の間、機能ごとのハンドラーをここに足してモックで開発する。
// エンドポイントは docs/application/frontend/api-contract.md の取り決めに従う。
export const handlers = [http.get('*/api/v1/health', () => HttpResponse.json({ status: 'ok' }))]
