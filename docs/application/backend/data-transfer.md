# 投入・書き出し・復元

コマンドは [README.md](../../../README.md#データの投入) を参照する。
接続先は `NEO4J_*` の設定である。

## YAML の投入

まとめて投入するデータは、`sources/` と `notes/` に1ファイル1件で置く。
形式は次のとおり。`url`、`summary`、`location`、`references`、`tags`、
`related_notes` は省略できる。

```yaml
# sources/book-001.yaml
id: book-001
title: 資料の題名
kind: 本
url: https://example.com/book
summary: 資料の概要
```

```yaml
# notes/note-001.yaml
id: note-001
title: ノートの題名
kind: 主張
body: ノートの本文
references:
  - source_id: book-001
    location: 第1章
tags:
  - 学習
related_notes:
  - note-002  # 投入データ内に note-002 も置く
```

- 全件を検証してから、1つのトランザクションで保存する。
- ID の重複と、投入データ内にない参照先・関連先はエラーにする。
- `id` が同じノードは更新するため、再実行しても重複しない。
- 資料とノートのプロパティ、ノートの参照・タグ・関連は、YAML の内容に
  置き換わる。REST API で加えた変更は失われる。
- YAML を削除しても、Neo4j のノードは削除されない。

## 書き出し

- グラフ全体を、1つの読み取りトランザクションで読み、gzip 圧縮した
  JSON Lines に保存する。同じ名前のファイルは上書きする。
- 空のグラフは書き出さない。データが消えた状態を正常なバックアップとして
  残さないためで、必要な場合は `--allow-empty` を指定する。
- 日時と日付以外の特殊な型(期間、座標など)と、UTC 以外の名前付き
  タイムゾーンがあると失敗する。
- ファイルにはノートと資料の原文が含まれる。コミットしない。

## 復元

- 形式の版、チェックサム、件数を検証してから書き込む。
- 復元先にデータがある場合は中止する。`--replace` を指定すると、
  全データを削除してから復元する。
- 削除と書き込みは1つのトランザクションで行い、失敗時は元のデータを残す。
- 一意制約はアプリが定義するものを作る。手動で追加した制約と索引は
  保存しない。

## バックアップの運用

仕組みは [infra/README.md](../../../infra/README.md#neo4j-のバックアップと復元)、
復元手順は [neo4j-restore.md](../../infra/runbooks/neo4j-restore.md) を参照する。
