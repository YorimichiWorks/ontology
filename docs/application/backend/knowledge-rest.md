# ノート・資料・タグの REST API

frontend の[ナレッジ画面](../frontend/knowledge.md)が、ノート、資料、タグを検索・閲覧・追加・更新・削除するための API。
業務ルール(値の制約、上限、更新の意味)はユースケースが持つ。
詳細は[データモデル](data-model.md)、[追加・更新・削除](editing.md)、[一覧](listing.md)、[検索](search.md)に従う。
形式の一覧は [api-contract.md](../frontend/api-contract.md#エンドポイント) を参照する。

## エンドポイント

| メソッド | パス | 内容 |
| --- | --- | --- |
| GET | `/api/v1/notes` | ノートの一覧。`tag`、`kind`、`limit`、`offset`。`{ "notes": [{ id, title, kind, updated_at }] }` |
| GET | `/api/v1/notes/{id}` | ノート 1 件。本文、参照する資料、タグ、関連ノートを含む |
| POST | `/api/v1/notes` | ノートの追加。201 と `{ "id": "..." }` を返す |
| PATCH | `/api/v1/notes/{id}` | ノートの更新。更新後の内容(GET と同じ形)を返す |
| DELETE | `/api/v1/notes/{id}` | ノートの削除。`{ "id": "...", "status": "deleted" }` を返す |
| GET | `/api/v1/sources` | 資料の一覧。`kind`、`limit`、`offset` |
| GET | `/api/v1/sources/{id}` | 資料 1 件。この資料を参照するノートを含む |
| POST | `/api/v1/sources` | 資料の追加。201 と `{ "id": "..." }` を返す |
| PATCH | `/api/v1/sources/{id}` | 資料の更新。更新後の内容を返す |
| DELETE | `/api/v1/sources/{id}` | 資料の削除。`force=true` を付けると、ノートから参照されていても削除する |
| GET | `/api/v1/tags` | タグの一覧。`{ "tags": [{ name, note_count }] }` |
| DELETE | `/api/v1/tags/{name}` | タグの削除。`force=true` を付けると、ノートに付いていても削除する |
| POST | `/api/v1/imports` | 資料とノートの一括作成 |
| GET | `/api/v1/search?q=` | 検索。`{ "results": [{ type, id, title, kind }], "truncated": false }` |

ノートと資料の ID、タグ名は `/` を含み得る。パスの `{id}`、`{name}` は `/` を含む値を受け取り、
クライアントは `%2F` にエンコードして送る。

## 詳細の内容

- ノート: `id`、`title`、`kind`、`body`、`updated_at`、`references`(`source_id`、資料の `title`、`location`)、
  `tags`、`related_notes`(`id`、`title`)。
  資料とタグは ID(名前)の順に並べる。
- 関連ノートは、そのノートから出る向きだけを返す。更新では出る向きを置き換えるため、
  向きの違うものまで返すと、保存し直したときに関係の向きが変わってしまう。
- 資料: `id`、`title`、`kind`、`url`、`summary`、`updated_at`、`referenced_by`(`id`、`title`)。
  以前に登録した資料の原文(`body`)は返さない。
- 存在しない ID は 404 を返す。

## 追加

- 本文は JSON。未知の項目と、文字列でない値は 422 とする。
- ノートは `title`、`kind`、`body` が必須。`references`(`source_id`、`location`)、
  `tags`、`related_notes` は省略できる。
- 資料は `title`、`kind` が必須。`url`、`summary` は省略できる。
- 同じ種類に同じタイトルがある場合は 409 を返す。`message` に既存の ID を含む。
- 参照先や関連先に存在しない ID がある場合は 422 を返し、何も追加しない。

## 一括作成

`POST /api/v1/imports` は、資料とノートをまとめて追加する。本文は
`{ "sources": [...], "notes": [...] }` で、形式は
[ファイルの形式](../frontend/knowledge.md#ファイルの形式)と同じ。仕様は
[追加・更新・削除](editing.md#一括作成)に従う。

- 201 と `{ "sources": [{ "id", "title", "key" }], "notes": [...] }` を、送った順で返す。
  `key` を省略した項目は `null`。
- 未知の項目と、型の合わない値は 422 とする。
- `message` は 1 行に 1 件で、問題のある位置(`notes[0].references[1]` など)を示す。
  送られた値は含めない。登録済みの項目とタイトルが重複する場合だけ、その ID を含む。
- タイトルの重複だけが問題の場合は 409、ほかの問題がある場合は 422 を返す。

## 更新

- タイトルが同じ種類の別のノードと重複する場合は 409 を返す。
- 更新結果はコミット前に同一トランザクションで取得し、成功時に GET と同じ形式で返す。
- 本文は JSON。省略した項目と `null` の項目は変更しない。未知の項目と、文字列でない値は 422 とする。
- ノートは `title`、`kind`、`body`、`references`(`source_id`、`location`)、`tags`、`related_notes` を指定できる。
  `references`、`tags`、`related_notes` は、指定した種類の一覧全体で置き換える。
  一部だけ変更する場合は、差分の `add_references`、`remove_references`(`source_id` の一覧)、
  `add_tags`、`remove_tags`、`add_related_notes`、`remove_related_notes` を指定する。
  仕様は[追加・更新・削除](editing.md)を参照する。
- 資料は `title`、`kind`、`url`、`summary` を指定できる。`url` と `summary` は空文字列で削除する。
- 更新日時(`updated_at`)の比較による競合の検出はしない。後から送った更新が勝つ。

## 検索

`search_graph` と同じ検索を行い、起点ノードだけを順位順に返す。周辺ノードとリレーションは返さない。

- `type` は `note`、`source`、`tag`。タグの `id` は名前で、`kind` は `null`。
- 起点ノードは最大 20 件で、超えて打ち切った場合は `truncated` を `true` にする。
- `q` が空、または上限を超える場合は 422 を返す。

## エラー

本文は `{ "message": "..." }`。

| 状況 | ステータス |
| --- | --- |
| トークンがない、不正 | 401 |
| メール未確認、許可されていない利用者 | 403 |
| 公開鍵を取得できず、トークンを検証できない | 503 |
| 値の制約や上限の違反、`limit` などの範囲外、JSON の形式の誤り | 422 |
| 対象のノート、資料、タグがない | 404 |
| 追加するタイトルが同じ種類にすでにある(一括作成ではファイル内の重複を含む) | 409 |
| ノートに付いているタグを `force` なしで削除する | 409 |
| ノートから参照されている資料を `force` なしで削除する | 409 |
| Neo4j を利用できない | 503(原因はログに型名だけを残す) |

422 の `message` に、送られた値は含めない。項目名だけを示す。

## 保護

- 認証と CORS は[frontend からの REST 呼び出し](access-control.md#frontend-からの-rest-呼び出し)に従う。
  CORS は `GET`、`POST`、`PATCH`、`DELETE` を許可する。
- 追加と更新の本文の上限は `KNOWLEDGE_MAX_BODY_BYTES`(既定 256 KiB)。`/api/v1/notes` と
  `/api/v1/sources`(以下のパスを含む)に適用し、超える場合は 413 を返す。
  本文 20,000 文字(最大 4 バイト)とリレーションが収まる値にしている。
- 一括作成の本文の上限は `KNOWLEDGE_IMPORT_MAX_BODY_BYTES`(既定 1 MiB)で、超える場合は
  413 を返す。
- ユースケースは同期処理のため、別スレッドで実行してイベントループを止めない。

## 入出力の検証

認証・認可を済ませてから JSON を検証する。形式違反は 422 とし、
公開済みの項目名と配列の添字だけをメッセージに使う。任意のキーや入力値は返さない。
正常時はレスポンスモデルに定義された項目だけを返す。MCP の一覧も同じ定義を使う。
