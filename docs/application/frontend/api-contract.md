# frontend と backend の REST API の取り決め

この文書を REST API の取り決めの正とし、差異があれば更新する。
開発では MSW のモック(`src/api/mocks/handlers.ts`)でも動かせる。

## 共通

| 項目 | 取り決め |
| --- | --- |
| ベース URL | `VITE_API_BASE_URL`。パスは `/api/v1/` から始める |
| 形式 | リクエスト・レスポンスとも JSON(`Content-Type: application/json`) |
| 認証 | `Authorization: Bearer <ID トークン>`([auth.md](auth.md)) |
| CORS | backend が frontend のオリジンを許可する |

## エラー

HTTP ステータスで失敗を表し、本文は次の形にする。

```json
{ "message": "利用者に見せてよい説明" }
```

| ステータス | frontend の扱い |
| --- | --- |
| 401 | セッションを破棄し、ログイン画面へ戻す |
| それ以外の 4xx / 5xx | `ApiError(status, message)` にして、画面側で扱う |

本文が JSON でない場合は、HTTP のステータス文言を `message` にする。

## エンドポイント

| メソッド | パス | 内容 | 状態 |
| --- | --- | --- | --- |
| GET | `/api/v1/health` | 疎通確認。`{ "status": "ok" }` | モックのみ |
| GET | `/api/v1/me` | ログインしてよいかの確認。`{ "email": "..." }`。許可しない利用者は 403、トークンが不正なら 401。詳細は [access-control.md](../backend/access-control.md#frontend-からの-rest-呼び出し) | backend 実装済み。frontend 実装済み([auth.md](auth.md)) |
| POST | `/api/v1/transcriptions` | 画像 1 枚(multipart の `image`)を文字起こしする。`{ "text": "..." }`。詳細は [transcription.md](../backend/transcription.md#post-apiv1transcriptions) | backend 実装済み。frontend 実装済み([transcription.md](transcription.md)) |
| POST | `/api/v1/transcripts/format` | ページ順の本文(`pages: [{ text, failed }]`)を連結・整形する。`format` は `text`(省略時)か `markdown`。`{ "text": "...", "failed_pages": [2] }`。詳細は [transcription.md](../backend/transcription.md#post-apiv1transcriptsformat) | backend 実装済み。frontend 実装済み([transcription.md](transcription.md)) |
| POST | `/api/v1/inspections` | グラフ全体を検査する。リクエスト本文は不要。`{ "generated_at": "...", "counts": { "notes": 0, "sources": 0, "tags": 0 }, "findings": [{ "rule": "...", "severity": "error" \| "warning" \| "info", "targets": ["..."], "message": "..." }] }`。同時に1つだけ実行し、実行中は 429(`Retry-After` つき)、Neo4j を利用できないときは 503。詳細は [inspection.md](../backend/inspection.md#rest-api) | backend 実装済み。frontend 実装済み([inspection.md](inspection.md)) |

機能を追加するときに、使うエンドポイントをこの表に追記する。
