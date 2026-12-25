# データモデル

## ノードとリレーション

```
(Note)-[:REFERENCES {location}]->(Source)
(Note)-[:TAGGED]->(Tag)
(Note)-[:RELATED_TO]->(Note)
```

| ノード | 意味 | プロパティ |
| --- | --- | --- |
| Source(資料) | 知識の出どころ | `id`、`name`、`kind`、`url`、`summary` |
| Note(ノート) | 考えや主張 | `id`、`name`、`kind`、`body` |
| Tag(タグ) | 分類 | `name` |

- 入力の `title` は、ノードの `name` として保存する。
- `url` と `summary` は省略できる。
- 以前に登録した Source には、原文の `body` が残っている場合がある。
  同じ `id` の資料を YAML で投入すると、この `body` は削除される。
- `kind` は自由な文字列で、値の一覧は定めない。
- `location` は資料内の参照箇所で、省略できる。
- Source と Note は `created_at` と `updated_at` を持ち、DB の時刻で記録する。
  Tag も作成時に同じ2つを記録する。

## 識別子と一意性

- Source と Note の `id`、Tag の `name` は一意とする。一意制約は各プロセスの最初の書き込み時に作成する。稼働中に制約を削除した場合や DB を作り直した場合は、再起動するまで作り直さない。
- REST API で追加する場合は、`source-` または `note-` に12桁の16進数を付けて
  採番する。YAML で手書きする ID と衝突させないためである。
- REST API での追加は、同じ種類(Source または Note)に同じタイトルがあれば
  拒否する。同時に実行した追加の重複は防がない。
- タイトルの重複は、更新と YAML の投入では検査しない。

## 値の制約

- `id`、`title`、`kind`、`body`、タグ名は空白だけにできない。
- ノートは自分自身を関連ノートにできない。
- ノートの参照先と関連先は、登録済みでなければならない。YAML の投入では、
  同じ投入データに含まれている必要がある。
- REST API で追加・更新する場合、`title`、`kind`、`url`、`summary`、タグ名は
  前後の空白を除いて保存する。`body` はそのまま保存する。

## 入力の上限

文字列は文字数で数える。REST API と YAML の投入の両方に適用する。

| 項目 | 上限 |
| --- | --- |
| `title` | 200 文字 |
| `kind` | 50 文字 |
| 資料の `summary` | 1,000 文字 |
| ノートの `body` | 20,000 文字 |
| `url` | 2,048 文字 |
| `references`、`related_notes` | 各 50 件 |
| `references` の `location` | 200 文字 |
| `tags` | 20 件、各 50 文字 |
| ID | 100 文字 |
| `search_graph` の `name` | 200 文字 |

ノートの更新の差分指定(`add_*`、`remove_*`)では、各一覧に同じ件数の上限を適用し、
`add_*` では差分を反映した後の件数にも上限を適用する。

一覧の引数の範囲は[一覧](listing.md#絞り込みとページ)を参照する。
