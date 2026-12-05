# ontology

オントロジー関連アプリケーションのバックエンド（Python）プロジェクトです。

## ディレクトリ構成

```
application/
└── backend/
    ├── mise.toml            # ツール・タスク定義
    ├── pyproject.toml       # プロジェクト・Ruff設定
    ├── data/sample/         # ナレッジの仮データ (YAML)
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

個人や本の知識を Neo4j に蓄積し、MCP ツールで検索・追加します。

```
(Note)-[:REFERENCES {location}]->(Source)
(Note)-[:TAGGED]->(Tag)
(Note)-[:RELATED_TO]->(Note)
```

### MCP ツール

`search_graph(name, hops=1)`: `name` をもとに名前で検索したノードと、
そこから `hops` ホップ(1〜3)以内のノード、その間のリレーションを返します。
起点は20件、ノード全体は100件が上限です。資料の原文は返しません。

`.env` または環境変数の `GRAPH_SEARCH_BACKEND` で方式を選び、サーバーを再起動します。

| 設定値 | 検索方式 |
| --- | --- |
| `bm25`（既定） | ノード名を文字の1-gramと2-gramに分けてBM25で順位付けします。日本語の単語境界に依存せず、大文字と小文字を区別しません。 |
| `gemini` | Vertex AI が生成する埋め込みのコサイン類似度でノード名を順位付けします。 |

`gemini` では `VERTEX_AI_PROJECT` が必須です。`VERTEX_AI_LOCATION` の既定は
`us-central1`、`GEMINI_EMBEDDING_MODEL` の既定は `gemini-embedding-001` です。
モデルは指定リージョンで公開され、Vertex AI の `predict` によるテキスト埋め込みに対応しているものを指定します。
対象プロジェクトで Vertex AI API を有効にし、Application Default Credentials の
実行主体に予測権限（例 `roles/aiplatform.user`）を付与します。
Cloud Run では実行サービスアカウントが認証に使われます。

Vertex AI に送るテキストは検索語とノード名です。ノード名の埋め込みはプロセス内に
キャッシュするため、初回検索やモデル変更・再起動直後は既存の名前の埋め込み生成に
時間がかかることがあります。次回検索時に追加・変更された名前を取り込み、検索対象から
消えた名前のキャッシュを削除します。キャッシュのメモリ使用量は異なる名前の件数と
埋め込みの次元数に比例します。

`add_source(title, kind, body, url?)`: 資料を追加し、採番した `id` を返します。

`add_note(title, kind, body, references?, tags?, related_notes?)`: ノートを追加し、
採番した `id` を返します。未登録のタグは作成します。

- `references`(`source_id` と任意の `location`)と `related_notes` には、`search_graph` の
  結果の `properties.id` を指定します。存在しない ID がある場合は追加しません。
- 同じ種類で同じタイトルがある場合は追加せず、既存の ID をエラーで知らせます。
  同時に実行した追加の重複は防ぎません。
- 追加したデータは Neo4j にだけ保存し、YAML には書き出しません。

### 入力の上限

文字列は文字数で数えます。MCP ツールとデータの投入の両方に適用します。

| 項目 | 上限 |
| --- | --- |
| `title` | 200 文字 |
| `kind` | 50 文字 |
| 資料の `body` | 100,000 文字 |
| ノートの `body` | 20,000 文字 |
| `url` | 2,048 文字 |
| `references`、`related_notes` | 各 50 件 |
| `references` の `location` | 200 文字 |
| `tags` | 20 件、各 50 文字 |
| ID | 100 文字 |
| `search_graph` の `name` | 200 文字 |

HTTP のリクエストボディは、MCP のエンドポイントが 1 MiB、それ以外(OAuth など)が 64 KiB までです。
超える場合は 413 を返します。この2つは環境変数 `MCP_MAX_BODY_BYTES` と `HTTP_MAX_BODY_BYTES` で変更できます。

### データの投入

まとめて投入するデータは YAML で管理します。1ファイルに1件を書き、`sources/` と `notes/` に置きます。
形式は `application/backend/data/sample/` を参照してください。
接続先は `.env`(`.env.sample` 参照)に設定し、`application/backend` で実行します。

```bash
mise run import -- data/sample
```

- 再実行しても重複しません。ノートの参照、タグ、関連は YAML の内容に置き換わります。
- YAML ファイルを削除しても、Neo4j のノードは削除されません。使われなくなったタグも残ります。

## グラフの書き出しと復元

`application/backend` で実行します。接続先は `NEO4J_*` の設定です。

```bash
mise run export -- graph.jsonl.gz
mise run restore -- graph.jsonl.gz
```

- 書き出したファイルにはノートと資料の原文が含まれます。コミットしないでください。
- 復元先にデータがある場合は中止します。`--replace` を指定すると、全データを削除してから復元します。
- 空のグラフは書き出しません。必要な場合は `--allow-empty` を指定します。
- 一意制約はアプリが定義するものを作ります。手動で追加した制約と索引は保存しません。
- 日時と日付以外の特殊な型(期間、座標など)があると、書き出しは失敗します。

## 必要環境

- [mise](https://mise.jdx.dev/)（Python 3.13 / uv / ruff を自動で用意します）

## セットアップ

```bash
cd application/backend
mise install
```

`.venv` は mise により自動作成され、`PYTHONPATH` は `src` に設定されます。

## 開発タスク

`application/backend` で実行します。

| コマンド | 内容 |
| --- | --- |
| `mise run lint` | Ruff による lint |
| `mise run lint:fix` | lint + 安全な自動修正 |
| `mise run format` | Ruff によるフォーマット |
| `mise run format:check` | フォーマットチェックのみ |
| `mise run test` | テスト |
| `mise run import -- <dir>` | ナレッジを Neo4j に投入 |
| `mise run export -- <file>` | Neo4j のグラフを書き出す |
| `mise run restore -- <file>` | 書き出したファイルから復元 |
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
