# LINE の Webhook

LINE でボットがメンションされたとき、backend がメッセージの本文でナレッジを検索し、
結果を返信する。検索は [search.md](search.md) の起点ノードの検索(BM25)と同じものを使う。
周辺ノードの取得(`GRAPH_SEARCH_HOPS`)は行わない。

## 動作

| 項目 | 内容 |
| --- | --- |
| エンドポイント | `POST /api/v1/line/webhook` |
| 認証 | LINE の署名(`X-Line-Signature`)。Google の ID トークンや OAuth は使わない |
| 反応する条件 | `message` イベントのテキストで、`mention.mentionees` に `isSelf: true` がある |
| 検索語 | 本文から、メンション部分(`mentionees` の `index` と `length`。UTF-16 の単位)を除いた文字列 |
| 返信 | Reply API(`POST https://api.line.me/v2/bot/message/reply`)で、結果を1通返す |

## 返信の内容

実装は [reply_to_mention.py](../../../application/backend/src/domain/line_bot/use_cases/reply_to_mention.py) である。

| 状況 | 返信 |
| --- | --- |
| ヒットあり | 関連度が高い順に最大5件。`1. [ノート] 名前` と、本文(資料は `summary`)の先頭100文字 |
| ヒットなし | 該当なしの案内 |
| 検索語が空 | 検索語を付けて送るよう案内(検索しない) |
| 検索語が200文字を超える | 文字数の案内(検索しない) |
| 検索に失敗 | 失敗の案内。ログに残す(検索語は出さない) |

- 種別は `ノート`、`資料`、`タグ` で表す。資料の原文(`body`)は返さない。

メンションのないメッセージ、他の利用者へのメンション、フォローなどの他のイベントには
返信せず、200 を返す。LINE の Developers コンソールの接続確認(`events` が空)も 200 を返す。

## 署名の検証

- `X-Line-Signature` は、リクエストボディをチャネルシークレットで HMAC-SHA256 にして
  Base64 にした値である。ボディをパースする前の生のバイト列に対して検証し、
  `hmac.compare_digest` で比較する。
- ヘッダーがない、または一致しない場合は 401 を返し、何も処理しない。
- 署名の検証はボディを読んだ後に行うため、64 KiB を超えるボディは、
  [上限](access-control.md#リクエストボディの上限)により検証の前に 413 になる。
- 署名は誰が LINE から送ったかを確認する。利用者を `AUTH_ALLOWED_EMAILS` で絞る
  仕組みは持たない。そのため、ボットがいるトークルームでボットにメンションできる人は、
  誰でもナレッジの検索結果を読める。

## エラーの扱い

| 状況 | 応答 |
| --- | --- |
| 署名が不正、またはない | 401 |
| 署名は正しいが JSON として読めない | 400(内容は返さない) |
| Reply API が失敗、またはタイムアウト(5 秒) | ログに残して次のイベントへ進み、200 を返す |

返信トークンは1回しか使えず、期限も短い。LINE に再送を求めても返信できないため、
返信の失敗は 200 にする。

## 設定

| 環境変数 | 内容 |
| --- | --- |
| `LINE_CHANNEL_SECRET` | チャネルシークレット。署名の検証に使う |
| `LINE_CHANNEL_ACCESS_TOKEN` | チャネルアクセストークン。返信に使う |

- 検索のため、Neo4j の接続設定(`NEO4J_URI`、`NEO4J_PASSWORD`)も必要である。
- 両方が未設定の場合は、Webhook を公開しない。
- 片方だけ設定されている場合は、起動しない。
- シークレット、アクセストークン、返信トークン、メッセージの本文はログに出さない。

## 構成

| 層 | ファイル |
| --- | --- |
| domain | `domain/line_bot/use_cases/reply_to_mention.py`、`entities/knowledge_hit.py`、`ports/message_replier.py`、`ports/knowledge_finder.py`、`errors.py` |
| infrastructure | `infrastructure/line_message_replier.py`、`infrastructure/node_knowledge_finder.py`(`Bm25NodeSearch` を包む) |
| presentation | `presentation/http/line_webhook.py` |
| core | `core/container.py` の `build_reply_to_mention`、`main.py` |

## LINE 側の設定

[infra/README.md](../../../infra/README.md#line-の-webhook-の設定) を参照する。
