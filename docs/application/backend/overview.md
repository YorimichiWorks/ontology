# backend の全体像

## 目的と利用者

個人や本の知識をナレッジグラフとして蓄積し、MCP ツールで検索し、REST API で追加・更新・削除する。MCP は読み取り専用である。

| 利用者 | 使うもの |
| --- | --- |
| MCP クライアント | 検索と一覧の MCP ツール |
| frontend などの REST クライアント | 検索、閲覧、追加、更新、削除の REST API |
| 運用者 | データの投入、書き出し、復元、検査のコマンド |

## システム構成

```mermaid
graph LR
    C[MCP クライアント] -->|/mcp| S[FastAPI + FastMCP]
    R[frontend] -->|/api/v1| S
    S --> N[(Neo4j<br>ナレッジグラフ)]
    S -->|認証が有効な場合| F[(Firestore<br>OAuth の登録情報とトークン)]
    S -->|認証が有効な場合| G[Google OAuth]
    O[運用者] --> CLI[コマンド]
    CLI --> N
    CLI <--> Files[YAML、書き出しファイル]
```

- Cloud Run のインスタンスは入れ替わるため、OAuth の登録情報とトークンは
  サーバー内に置かず、暗号化して Firestore に置く。
- MCP サーバーはステートレスな HTTP で動作する。

## HTTP サーバー

Uvicorn が `main.create_app` で組み立てた FastAPI アプリを起動する。
REST は `APIRouter` に登録し、`Depends` で Google ID トークンを検証する。
認証前に本文の検証エラーを返さないように、JSON 本文は認証後に読み、
Pydantic で検証する。multipart の画像はファイル数とフィールド数も制限する。

MCP は `app.mcp()` で登録する。既定のパスは `/mcp` で、`MCP_PATH` で変更できる。
REST の依存関係は MCP に適用されない。FastMCP の認証プロバイダーと
ツール認可を使用する。Cloud Run では `FASTAPI_PUBLIC_URL` に
`AUTH_BASE_URL` と同じ公開 URL を指定し、MCP のホスト検証を有効に保つ。

`APP_ENV=local` かつ `HOST` が `127.0.0.1`、`localhost`、`::1` の場合のみ、
Swagger UI (`/docs`)、ReDoc (`/redoc`)、OpenAPI (`/openapi.json`) を利用できる。
REST の呼び出しにはローカルでも ID トークンが必要。MCP ツールは
OpenAPI に含まれないため、MCP の `tools/list` で確認する。

## 仕様書

| 文書 | 内容 |
| --- | --- |
| [data-model.md](data-model.md) | ノードとリレーション、制約、入力の上限 |
| [search.md](search.md) | 検索 |
| [listing.md](listing.md) | タグ、ノート、資料の一覧 |
| [editing.md](editing.md) | 追加・更新・削除 |
| [knowledge-rest.md](knowledge-rest.md) | ノート・資料・タグの REST API |
| [inspection.md](inspection.md) | グラフの検査 |
| [access-control.md](access-control.md) | 認証と保護 |
| [data-transfer.md](data-transfer.md) | 投入・書き出し・復元 |
| [logging.md](logging.md) | ログ |
