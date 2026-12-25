# ontology

オントロジー関連アプリケーションのプロジェクトです。バックエンド、LINE エージェント（Python）、フロントエンド（TypeScript / React）があります。

## ディレクトリ構成

```
application/
├── agent/                   # Google ADK + LINE（docs/application/agent/overview.md）
├── frontend/                # React SPA（構成は docs/application/frontend/overview.md）
│   ├── mise.toml
│   ├── src/                 # app / features / api / auth / config / shared
│   └── tests/
└── backend/
    ├── mise.toml            # ツール・タスク定義
    ├── pyproject.toml       # プロジェクト・Ruff設定
    ├── src/
    │   ├── main.py          # MCP サーバーのエントリーポイント
    │   ├── core/            # 設定と依存関係の組み立て
    │   ├── domain/knowledge_graph/  # エンティティ、ユースケース、ポート
    │   ├── infrastructure/  # Neo4j、YAML の実装
    │   └── presentation/    # MCP ツール、投入コマンド
    └── tests/
        ├── unit/            # ユニットテスト
        └── integration/     # 結合テスト (Neo4j が必要)
```

ドメイン層を中心としたレイヤードアーキテクチャを採用しています。

## ナレッジグラフ

個人や本の知識を Neo4j に蓄積し、MCP ツールで検索し、REST API で追加・更新・削除します。

```
(Note)-[:REFERENCES {location}]->(Source)
(Note)-[:TAGGED]->(Tag)
(Note)-[:RELATED_TO]->(Note)
```

### 仕様

| 内容 | 仕様書 |
| --- | --- |
| 検索(`search_graph`) | [search.md](docs/application/backend/search.md) |
| 一覧のツール | [listing.md](docs/application/backend/listing.md) |
| 追加・更新・削除 | [editing.md](docs/application/backend/editing.md) |
| 入力の上限 | [data-model.md](docs/application/backend/data-model.md#入力の上限) |
| 認証、回数とリクエストボディの制限 | [access-control.md](docs/application/backend/access-control.md) |

### データの投入

投入するデータの形式と、再実行時の振る舞いは
[投入・書き出し・復元](docs/application/backend/data-transfer.md)を参照してください。
接続先は `.env`(`.env.sample` 参照)に設定し、`application/backend` で実行します。

```bash
mise run import -- <dir>
```

## グラフの書き出しと復元

`application/backend` で実行します。接続先は `NEO4J_*` の設定です。

```bash
mise run export -- graph.jsonl.gz
mise run restore -- graph.jsonl.gz
```

書き出したファイルにはノートと資料の原文が含まれます。コミットしないでください。
`--replace`、`--allow-empty` などの振る舞いは
[投入・書き出し・復元](docs/application/backend/data-transfer.md)を参照してください。

## グラフの検査

`application/backend` で実行します。接続先は `NEO4J_*` の設定です。

```bash
mise run inspect
mise run inspect -- --json
```

検査ルールは[グラフの検査](docs/application/backend/inspection.md)を参照してください。

## 必要環境

- [mise](https://mise.jdx.dev/)（backend は Python 3.13 / uv / ruff、frontend は Node 22 を自動で用意します）

## セットアップ

```bash
cd application/backend
mise trust
mise install
cp -n .env.sample .env
```

`.venv` は mise により自動作成され、`PYTHONPATH` は `src` に設定されます。

サーバーを起動する前に、`.env` に Neo4j の接続先と次の項目を設定します。
欠けていると起動しません。

- `FRONTEND_ORIGIN`
- `ID_TOKEN_AUDIENCE`
- `AUTH_ALLOWED_EMAILS`
- `DOCUMENT_AI_PROJECT_ID`
- `DOCUMENT_AI_PROCESSOR_ID`

## 開発タスク

`application/backend` で実行します。

| コマンド | 内容 |
| --- | --- |
| `mise run dev` | MCP サーバーを起動(`http://127.0.0.1:8000/mcp`) |
| `mise run auth` | gcloud でアプリケーションのデフォルト認証情報を作成(文字起こしをローカルで使う場合に必要。gcloud CLI は別途インストール。表示される URL をブラウザで開き、確認コードを貼り付ける) |
| `mise run lint` | Ruff による lint |
| `mise run lint:fix` | lint + 安全な自動修正 |
| `mise run format` | Ruff によるフォーマット |
| `mise run format:check` | フォーマットチェックのみ |
| `mise run test` | テスト |
| `mise run import -- <dir>` | ナレッジを Neo4j に投入 |
| `mise run export -- <file>` | Neo4j のグラフを書き出す |
| `mise run restore -- <file>` | 書き出したファイルから復元 |
| `mise run inspect` | Neo4j のグラフを検査 |
| `mise run check` | lint とフォーマットチェック（CI用） |

## コーディング規約

- 行長: 100 文字
- Ruff ルール: E, W, F, I, B, UP, SIM
- クォート: ダブルクォート

## 結合テスト

空の Neo4j を用意して実行します。テストはデータを全件削除するため、本番の接続先は指定しないでください。

```bash
docker run --rm -d --name neo4j-test -p 127.0.0.1:7687:7687 \
  -e NEO4J_AUTH=neo4j/test-password neo4j:5
NEO4J_TEST_URI=bolt://localhost:7687 NEO4J_TEST_PASSWORD=test-password mise run test
docker stop neo4j-test
```

## フロントエンド

構成、依存ルール、認証、REST API の取り決めは
[frontend の全体像](docs/application/frontend/overview.md)を参照してください。
backend の REST API は未実装のため、既定ではモックで動きます。

```bash
cd application/frontend
mise run install
cp .env.example .env.local
mise run dev
```
