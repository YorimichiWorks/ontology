# ログ

MCP サーバーは、1行1JSON のログを標準出力に出す。Cloud Run では
`severity` と `message` が Cloud Logging にそのまま解釈される。
運用コマンドの出力は対象外である。

## 設定

`LOG_LEVEL`(`DEBUG`、`INFO`、`WARNING`、`ERROR`。既定は `INFO`)で指定する。
`DEBUG` はアプリのコードのログにだけ適用する。ライブラリの詳細なログは、
リクエストの内容を含み得るためである。同じ理由で、HTTP クライアントの
ログは `WARNING` 以上だけを出す。

## イベント

| `message` | 出すとき | 主な項目 |
| --- | --- | --- |
| `tool_call` | ツールの呼び出しごとに1件 | `tool`、`outcome`、`error_type`、`duration_ms`、`id`、`user_id`、`request_id` |
| `graph_access_failed` | Neo4j を利用できない | `error_type`、`exception`、`user_id`、`request_id` |
| `rate_limited` | [回数の制限](access-control.md#回数の制限)で拒否した | `path`、`status`、`retry_after` |

FastMCP や uvicorn などのログも同じ形式で出す。

| `outcome` | 内容 | `severity` |
| --- | --- | --- |
| `success` | 成功 | `INFO` |
| `rejected` | 業務上の失敗、存在しないツール | `WARNING` |
| `invalid_arguments` | 引数がスキーマに合わない | `WARNING` |
| `denied` | 認可の拒否 | `WARNING` |
| `unavailable` | Neo4j を利用できない | `ERROR` |
| `error` | 想定外の例外 | `ERROR` |

- `user_id` は OAuth の `sub` である。認証なしでは `null` になる。
- `request_id` は Cloud Run のトレース ID である。ない場合は採番する。
- `id` は `update_note`、`update_source`、`delete_note`、`delete_source` の
  引数だけを記録する。

## 記録しない情報

ツールの引数(上記の `id` を除く)と戻り値、メールアドレス、トークンは
記録しない。ノートの本文や検索語は利用者の知識そのもので、ログに複製しない。
アクセスログのパスは、認可コードなどが載り得るクエリ文字列を除く。

例外はスタックトレースを残し、ローカル変数の値は出さない。原因を追うためで
ある。例外の文面には、接続先などが含まれ得る。

ライブラリが出すログの文面は制御していない。FastMCP は、保存先にない認可コードで
トークンを要求されると、そのコードを `ERROR` で記録する。
