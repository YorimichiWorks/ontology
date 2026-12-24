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
| GET | `/api/v1/notes`、`/api/v1/notes/{id}` | ノートの一覧(`tag`、`kind`、`limit`、`offset`)と詳細。`{ "notes": [{ "id", "title", "kind", "updated_at" }] }`。詳細は本文、`references`、`tags`、`related_notes` を含む | backend 実装済み([knowledge-rest.md](../backend/knowledge-rest.md))。frontend 実装済み([knowledge.md](knowledge.md)) |
| PATCH | `/api/v1/notes/{id}` | ノートを更新する。指定した項目だけ変更し、`references`、`tags`、`related_notes` は一覧ごと置き換える。一部だけ変更するときは、差分の `add_*`、`remove_*` を使える。更新後の詳細を返す | 同上 |
| GET | `/api/v1/sources`、`/api/v1/sources/{id}` | 資料の一覧(`kind`、`limit`、`offset`)と詳細(`url`、`summary`、`referenced_by`) | 同上 |
| PATCH | `/api/v1/sources/{id}` | 資料を更新する。`url`、`summary` は空文字列で削除する。更新後の詳細を返す | 同上 |
| GET | `/api/v1/tags` | タグの一覧。`{ "tags": [{ "name", "note_count" }] }` | 同上 |
| DELETE | `/api/v1/tags/{name}` | タグを削除する。ノートに付いている場合は 409。`?force=true` で削除する | 同上 |
| GET | `/api/v1/search?q=` | 検索。起点ノードだけを順位順に返す。`{ "results": [{ "type": "note" \| "source" \| "tag", "id", "title", "kind" }], "truncated": false }` | 同上 |

機能を追加するときに、使うエンドポイントをこの表に追記する。

## テキスト校正（/revision）

`POST /api/v1/revisions` は他の REST API と同じ Bearer 認証を使う。
本文 `text`（1〜8,000 文字）と修正指示 `instruction`（1〜500 文字）を
JSON で受け、校正後の全文を `{"text":"…"}` で返す。空白だけの入力は不可。
認証失敗は 401、入力不備は 422、キー未設定は 503、生成失敗や出力打ち切りは 502。

- backend に `GEMINI_API_KEY` を設定する。モデルは `REVISION_MODEL` で変更できる
  （既定値は `gemini-2.5-flash`）。キーをフロントエンドには渡さない。
- frontend は `VITE_API_MODE=real` と `VITE_API_BASE_URL` を設定する。
  mock モードでは決まった相槌をローカルで削除するだけで、指示は反映しない。
- AI 実行時に本文と指示を Gemini に送信する。長文は分割し、全件成功後に履歴を追加する。
  クリアはブラウザ側の通信を中止する。送信済みの生成処理や課金は取り消せない。
- 本文、指示、履歴はタブの sessionStorage に保存し、クリアまたはログアウトで削除する。
  保存容量を超えた場合は画面で警告する。必要な版は UTF-8 でダウンロードできる。
