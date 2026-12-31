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

認証が必要な API は、backend が Google の公開鍵を取得できず ID トークンを検証できない場合に
503 を返す。401 ではないため、セッションは破棄しない。

本文が JSON でない場合は、HTTP のステータス文言を `message` にする。

## エンドポイント

| メソッド | パス | 内容 | 状態 |
| --- | --- | --- | --- |
| GET | `/api/v1/health` | 疎通確認。`{ "status": "ok" }` | モックのみ |
| GET | `/api/v1/me` | ログインしてよいかの確認。`{ "email": "..." }`。許可しない利用者は 403、トークンが不正なら 401。詳細は [access-control.md](../backend/access-control.md#frontend-からの-rest-呼び出し) | backend 実装済み。frontend 実装済み([auth.md](auth.md)) |
| POST | `/api/v1/transcriptions` | 画像 1 枚(multipart の `image`)を文字起こしする。`{ "text": "..." }`。詳細は [transcription.md](../backend/transcription.md#post-apiv1transcriptions) | backend 実装済み。frontend 実装済み([transcription.md](transcription.md)) |
| POST | `/api/v1/transcripts/format` | ページ順の本文(`pages: [{ text, failed }]`)を連結・整形する。`format` は `text`(省略時)か `markdown`。`{ "text": "...", "failed_pages": [2] }`。詳細は [transcription.md](../backend/transcription.md#post-apiv1transcriptsformat) | backend 実装済み。frontend 実装済み([transcription.md](transcription.md)) |
| POST | `/api/v1/markdown-conversions` | multipart の `file` に .txt を指定し、変換結果と章一覧を取得する。[詳細](../backend/markdown-conversion.md) | backend・frontend 実装済み |
| POST | `/api/v1/inspections` | グラフ全体を検査する。リクエスト本文は不要。`{ "generated_at": "...", "counts": { "notes": 0, "sources": 0, "tags": 0 }, "findings": [{ "rule": "...", "severity": "error" \| "warning" \| "info", "targets": ["..."], "message": "..." }] }`。同時に1つだけ実行し、実行中は 429(`Retry-After` つき)、Neo4j を利用できないときは 503。詳細は [inspection.md](../backend/inspection.md#rest-api) | backend 実装済み。frontend 実装済み([inspection.md](inspection.md)) |
| GET | `/api/v1/notes`、`/api/v1/notes/{id}` | ノートの一覧(`tag`、`kind`、`limit`、`offset`)と詳細。`{ "notes": [{ "id", "title", "kind", "updated_at" }] }`。詳細は本文、`references`、`tags`、`related_notes` を含む | backend 実装済み([knowledge-rest.md](../backend/knowledge-rest.md))。frontend 実装済み([knowledge.md](knowledge.md)) |
| POST | `/api/v1/notes` | ノートを追加する。`title`、`kind`、`body` は必須。201 と `{ "id" }` を返し、タイトルが重複する場合は 409 | backend 実装済み。frontend 実装済み([knowledge.md](knowledge.md)) |
| PATCH | `/api/v1/notes/{id}` | ノートを更新する。指定した項目だけ変更し、`references`、`tags`、`related_notes` は一覧ごと置き換える。一部だけ変更するときは、差分の `add_*`、`remove_*` を使える。更新後の詳細を返す | 同上 |
| DELETE | `/api/v1/notes/{id}` | ノートを削除する。 | backend 実装済み。frontend 実装済み([knowledge.md](knowledge.md)) |
| GET | `/api/v1/sources`、`/api/v1/sources/{id}` | 資料の一覧(`kind`、`limit`、`offset`)と詳細(`url`、`summary`、`referenced_by`) | 同上 |
| POST | `/api/v1/sources` | 資料を追加する。`title`、`kind` は必須。201 と `{ "id" }` を返し、タイトルが重複する場合は 409 | backend 実装済み。frontend 実装済み([knowledge.md](knowledge.md)) |
| PATCH | `/api/v1/sources/{id}` | 資料を更新する。`url`、`summary` は空文字列で削除する。更新後の詳細を返す | 同上 |
| DELETE | `/api/v1/sources/{id}` | 資料を削除する。ノートから参照されている場合は 409。`?force=true` で削除する | backend 実装済み。frontend 実装済み([knowledge.md](knowledge.md)) |
| GET | `/api/v1/tags` | タグの一覧。`{ "tags": [{ "name", "note_count" }] }` | 同上 |
| DELETE | `/api/v1/tags/{name}` | タグを削除する。ノートに付いている場合は 409。`?force=true` で削除する | 同上 |
| POST | `/api/v1/imports` | 資料とノートを一括作成する。1件でも問題があれば何も追加しない。201 と `{ "sources": [{ "id", "title", "key" }], "notes": [...] }` を返す。詳細は [knowledge-rest.md](../backend/knowledge-rest.md#一括作成) | backend 実装済み。frontend 実装済み([knowledge.md](knowledge.md#json-からの一括作成)) |
| GET | `/api/v1/search?q=` | 検索。起点ノードだけを順位順に返す。`{ "results": [{ "type": "note" \| "source" \| "tag", "id", "title", "kind" }], "truncated": false }` | 同上 |

機能を追加するときに、使うエンドポイントをこの表に追記する。
