# docs

仕様書、設計の理由、運用手順書を置く。

## 対象

`application/agent`、`application/backend`、`application/frontend`、`infra` を扱う。

## 目次

| 内容 | 参照先 |
| --- | --- |
| 手動の ZAP 受動分析 | [security-zap.md](security/security-zap.md) |
| LINE エージェントの設定と起動 | [overview.md](application/agent/overview.md) |
| backend の全体像 | [overview.md](application/backend/overview.md) |
| backend のデータモデル、入力の上限 | [data-model.md](application/backend/data-model.md) |
| backend の検索 | [search.md](application/backend/search.md) |
| backend の一覧 | [listing.md](application/backend/listing.md) |
| backend の追加・更新・削除 | [editing.md](application/backend/editing.md) |
| backend のノート・資料・タグの REST API | [knowledge-rest.md](application/backend/knowledge-rest.md) |
| backend のグラフの検査 | [inspection.md](application/backend/inspection.md) |
| backend の認証と保護 | [access-control.md](application/backend/access-control.md) |
| backend の LINE の Webhook(メンションへの固定文言の返信) | [line-webhook.md](application/backend/line-webhook.md) |
| backend のログ | [logging.md](application/backend/logging.md) |
| backend の投入・書き出し・復元 | [data-transfer.md](application/backend/data-transfer.md) |
| 画像の文字起こし(Document AI)の設計 | [transcription.md](application/backend/transcription.md) |
| frontend の全体像、構成、依存ルール | [overview.md](application/frontend/overview.md) |
| frontend の文字起こし画面 | [transcription.md](application/frontend/transcription.md) |
| frontend の認証(Google ログイン) | [auth.md](application/frontend/auth.md) |
| frontend と backend の REST API の取り決め | [api-contract.md](application/frontend/api-contract.md) |
| frontend のナレッジ画面(検索、閲覧、更新) | [knowledge.md](application/frontend/knowledge.md) |
| frontend の検査画面(グラフの検査のダッシュボード) | [inspection.md](application/frontend/inspection.md) |
| frontend の画面キャプチャ(自動撮影、ZIP 保存) | [screen-capture.md](application/frontend/screen-capture.md) |
| backend の開発手順 | [README.md](../README.md) |
| グラフの書き出しと復元(コマンド) | [README.md](../README.md#グラフの書き出しと復元) |
| インフラの全体構成、実行環境 | [architecture.md](infra/architecture.md) |
| インフラの公開範囲、権限、シークレット | [access-control.md](infra/access-control.md) |
| CI、デプロイ、バックアップの仕組み | [delivery-and-backup.md](infra/delivery-and-backup.md) |
| インフラの初回セットアップ、デプロイ | [infra/README.md](../infra/README.md) |
| Neo4j のバックアップの設定 | [infra/README.md](../infra/README.md#neo4j-のバックアップと復元) |
| Neo4j の復元手順 | [neo4j-restore.md](infra/runbooks/neo4j-restore.md) |

文書を追加したら、この表を更新する。

## 置き場所

| パス | 内容 |
| --- | --- |
| `application/backend/<機能>.md` | 機能ごとの仕様書 |
| `application/frontend/<機能>.md` | frontend の機能ごとの仕様書 |
| `infra/architecture.md` | インフラの構成と、その構成にした理由 |
| `infra/<機能>.md` | インフラの機能ごとの仕様書 |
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
