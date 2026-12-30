# グラフの検査

データの不備の候補を確認する。実行方法は2つある。

| 方法 | 利用者 | 参照 |
| --- | --- | --- |
| コマンド | 運用者 | [README.md](../../../README.md#グラフの検査) |
| REST(`POST /api/v1/inspections`) | frontend の[検査画面](../frontend/inspection.md) | [下記](#rest-api) |

どちらも接続先は `NEO4J_*` の設定で、同じルールを使う。

グラフ全体を1つの読み取りトランザクションで読み、書き込みはしない。
指摘は候補であり、直すかどうかは人が判断して、
[REST API](editing.md) などで反映する。

## 検査ルール

重要度は、確定した違反なら `error`、問題の可能性が高いなら `warning`、
状況を知らせるだけなら `info` とする。

| ルール | 重要度 | 対象 |
| --- | --- | --- |
| `unexpected-label` | warning | ラベルが `Source`、`Note`、`Tag` のどれか1つだけではないノード |
| `invalid-relationship` | error | `REFERENCES`、`TAGGED`、`RELATED_TO` 以外の型、または両端のラベルが違うリレーション |
| `self-loop` | error | 自分自身を指すリレーション |
| `duplicate-id` | error | 同じ `id` の資料やノート、同じ名前のタグ |
| `missing-property` | error | 必須項目(資料は `id`、`name`、`kind`。ノートはさらに `body`。タグは `name`)が未設定、文字列でない、空白だけ |
| `missing-timestamp` | warning | `created_at` または `updated_at` がない |
| `limit-exceeded` | warning | [入力の上限](data-model.md#入力の上限)を超える文字数や件数 |
| `missing-constraint` | error | `Source.id`、`Note.id`、`Tag.name` の一意制約がない |
| `duplicate-title` | warning | 同じ種類(資料またはノート)でタイトルが同じ |
| `unused-tag` | warning | どのノートにも付いていないタグ |
| `tag-variant` | warning | 表記だけが違うタグ |
| `isolated-note` | warning | タグがなく、どちら向きの関連もないノート |
| `note-without-reference` | info | 参照元の資料がないノート |
| `unreferenced-source` | info | どのノートからも参照されていない資料 |
| `source-without-summary` | info | `summary` がない資料 |

- 先頭の9つは、書き込み時の検査を通らない経路(直接の Cypher、古い版のデータ)で
  入った不備を見つけるためのルールである。通常の追加・更新では起きない。
- タイトルの重複は、追加時にしか防いでいない
  ([データモデル](data-model.md#識別子と一意性))。
- 表記の違いは、全角と半角、大文字と小文字、空白、`_`、`-` を同じとみなして
  判定する。同義語は検出しない。
- 参照元がないノートは、自分の考えなら正常なため info にする。
- ID の形式は検査しない。YAML で手書きする ID は形式が自由なためである。長さの上限だけを見る。
- 一意制約は書き込み時に作るため、ノードが1つもないグラフでは `missing-constraint` を出さない。
- ラベル名や型名に復元できない文字があっても、検査は失敗させず `unexpected-label` や
  `invalid-relationship` で報告する(書き出しは従来どおり失敗する)。
- 関連ノートや参照の本数の上限は、ノートから出るリレーションの本数で数える。

## 出力と終了コード

- `--json` を指定すると、件数と指摘の一覧を JSON で出力する。
- `error` を含め、指摘があっても終了コードは `0` とする。接続できない場合など、
  検査できなかった場合は `1` にする。
- 出力にはノートと資料のタイトル、タグ名が含まれる。公開されるログに
  出さない。

## REST API

`POST /api/v1/inspections` が検査を実行し、結果を返す。結果は保存しない。
認証は[frontend からの REST 呼び出し](access-control.md#frontend-からの-rest-呼び出し)と同じで、
トークンがない場合や不正な場合は 401、利用者に権限がない場合は 403 を返す。
公開鍵を取得できず、トークンを検証できない場合は 503 を返す。
形式は [api-contract.md](../frontend/api-contract.md#エンドポイント) を参照する。

- 全件を読むため、同時には1つだけ実行する。実行中に呼ぶと 429 と `Retry-After` を返す。
- Neo4j を利用できない場合と、読み取り中にグラフが変わって読み取れなかった場合は 503 を返す。
  接続先などの詳細は応答にもログにも出さず、例外の型名だけを記録する。
- 検査は読み取りだけで、グラフを変更しない。
