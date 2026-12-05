# docs

仕様書、設計の理由、運用手順書を置く。

## 対象

`application/backend` と `infra` を扱う。
`application/frontend` と `application/visualization` は対象外。

## 目次

仕様書は、まだここにはない。現在の情報は次を参照する。

| 内容 | 参照先 |
| --- | --- |
| backend の概要、MCP ツール、入力の上限、開発手順 | [README.md](../README.md) |
| グラフの書き出しと復元(コマンド) | [README.md](../README.md#グラフの書き出しと復元) |
| インフラの構成、初回セットアップ、デプロイ | [infra/README.md](../infra/README.md) |
| Neo4j のバックアップの仕組みと設定 | [infra/README.md](../infra/README.md#neo4j-のバックアップと復元) |
| Neo4j の復元手順 | [neo4j-restore.md](infra/runbooks/neo4j-restore.md) |

文書を追加したら、この表を更新する。

## 置き場所

| パス | 内容 |
| --- | --- |
| `application/backend/<機能>.md` | 機能ごとの仕様書 |
| `infra/architecture.md` | インフラの構成と、その構成にした理由 |
| `infra/runbooks/<作業>.md` | 運用手順書 |
| `adr/` | 設計判断の記録 |

ファイルやディレクトリは、書く内容ができた時点で作る。

## 書き方

- コードの隣の `README.md` には動かすための手順を、`docs/` には仕様、理由、
  運用手順を書く。
- 仕様書(どう振る舞うか)と手順書(何を順に実行するか)は分ける。
- 同じ内容を2か所に書かず、リンクする。
- コードを読めば分かることは書かず、業務ルール、制約、判断の理由を残す。
- 振る舞いや手順を変える場合は、同じ PR で文書も更新する。
