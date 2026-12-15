# 手動の ZAP 受動分析

デフォルトブランチに導入後、GitHub Actions の **security-zap → Run workflow**
から検証するブランチを選ぶ。Secrets や GCP の設定は不要。

| 入力 | 動作 |
| --- | --- |
| `target` | `all`（既定）は両方、`frontend` は Nginx、`backend` は REST API の通信を分析する |
| `auth_mode` | `both`（既定）は独立した2つの Job を実行する。`unauthenticated` または `authenticated` で片方を選べる |

どの対象でも React とバックエンドの両方を起動し、通常の画面操作を行う。
対象選択は ZAP に渡す通信記録に適用する。

- 未認証時は検査画面からログイン画面に移ることと、本人確認 API の 401 を確認する。
- 認証時はテスト用ボタンからログインし、本人確認、画面再読み込み、Neo4j の
  グラフ検査、ログアウトを確認する。ログイン失敗時は Job が失敗する。

## 隔離と対象範囲

`security/compose.yml` は既存の Dockerfile を使う。実行時のアプリとブラウザは
ポートを公開せず内部ネットワークで動作する。Neo4j にはテスト用のタグを入れる。
イメージ取得とビルドにはインターネット接続が必要。

`security/backend.py` は検証時だけマウントする。起動時に一時鍵で JWT を発行し、
公開鍵の取得と Firestore をプロセス内で代替する。署名、期限、発行者、audience、
許可メールは既存コードが検証する。Playwright は Google のボタンスクリプトを
差し替える。実際の Google ログイン、MCP OAuth、Document AI、Drive、Cloud Run、
本番 TLS は検証しない。

`security/browser.py` は外部通信を除外し、認証ヘッダー、Cookie、クエリ、
リクエスト本文を除いた HAR を作る。ZAP はネットワークを無効化した状態で
記録済みの応答を読み込む。再送、巡回、能動スキャンは行わない。
対象は上記の操作で生じた通信に限られる。

## 結果

Job Summary はサイトごとのリスク別アラート種類数を示す。
Artifacts の `zap-対象-認証状態` に HTML と JSON を7日間保存する。
HAR と JWT はアップロードしない。指摘の有無は合否に使わない。
E2E、分析処理、対象サイトの確認、レポート保存の失敗は Job の失敗となる。
終了時には Compose のコンテナとボリュームを破棄する。

## 変更時の確認

`actionlint .github/workflows/security-zap.yml` と
`REVIEW_DIR=/tmp docker compose -f security/compose.yml --profile tools config -q`
で設定を確認する。既定の入力で実行し、両 Job のレポートに両サイトがあることを確認する。
簡易 HTTP サーバーで代替した場合は Nginx のヘッダー設定を評価できない。
