# LINE からナレッジグラフに質問する

`application/agent` は LINE の個別トークを受け付け、Google ADK の
`knowledge` が Gemini と backend の MCP を使って回答する。
質問と検索結果が Gemini に送られる。許可した全員が同じグラフを検索できるため、
グラフの内容を共有してよい人だけを登録する。

## ローカルで試す

1. [backend の手順](../../../README.md) に沿って Neo4j と backend を起動する。
   ローカルでは `http://127.0.0.1:8000/mcp` を使う。
2. 以下を実行し、`.env` の `GOOGLE_API_KEY` に Gemini API キーを設定する。
   モデルの変更には `GEMINI_MODEL` を使う。

   ```sh
   cd application/agent
   uv sync --locked
   cp .env.sample .env
   ```

3. `mise run web` を実行し、http://127.0.0.1:8081 で knowledge を選ぶ。
   「登録されているタグを教えて」などで検索を試す。開発 UI は外部に公開しない。
4. LINE 用に `LINE_CHANNEL_SECRET`、`LINE_CHANNEL_ACCESS_TOKEN`、
   `LINE_ALLOWED_USER_IDS`（カンマ区切りの LINE userId）を設定する。
   `mise run dev` で起動し、HTTPS 経由でポート 8080 に到達できるようにする。
5. LINE Developers で `https://<公開ホスト>/api/v1/line/webhook` を登録し、
   接続確認後に Webhook を有効にする。許可したユーザーの個別トークから送信する。

LINE のチャネルごとに Webhook URL は一つ。
[既存のメンション検索](../backend/line-webhook.md) と併用する場合は別チャネルを使う。
同じチャネルの URL を切り替えると、既存のグループメンションに応答しなくなる。

## 認証と運用

- MCP は Streamable HTTP で接続する。リモートでは `MCP_URL` に HTTPS URL、
  `MCP_ACCESS_TOKEN` に [backend の OAuth](../backend/access-control.md) が
  発行した有効なアクセストークンを設定する。期限切れ時は差し替えて再起動する。
  Google のサービスアカウントの ID トークンによる接続や自動更新は未対応。
- ADK に公開するツールは search_graph、list_tags、list_notes、list_sources のみ。
  この制限はクライアント側に適用される。トークン自体は秘密として管理する。
- 署名不正は 401。グループ、許可外、テキスト以外、重複イベントは処理せず 200。
  受信後に FastAPI のバックグラウンド処理で回答を生成し、40 秒で打ち切る。
  生成失敗時は再試行を促す。LINE への送信失敗時の自動再送は行わない。
- 1 プロセス用。LINE の会話履歴と重複判定（24 時間、最大 1 万件）はメモリ上にあり、
  再起動で消える。処理中の停止で返信が失われる可能性がある。
  Cloud Run では応答後にも CPU を割り当てる設定が必要。
  複数インスタンスでの運用には共有ストレージと永続キューを用意する。
- `docker build -t ontology-agent .` でビルドできる。コンテナのポートは 8080。
  環境変数は実行時に渡す。コンテナ内の localhost はホストの backend を指さない。
- `uv run pytest`、`uv run ruff check .`、`uv run ruff format --check .` で検証する。

## 本番の構成

LINE → Cloud Run（ontology-agent-webhook）→ Agent Runtime（ontology-knowledge）
→ Gemini と backend MCP の順に呼び出す。既存の backend の Webhook は変更しない。
`AGENT_ENGINE_NAME` に Runtime の完全なリソース名を設定すると、Webhook は
実行サービスアカウントの認証情報で Runtime を取得し、`async_query` を呼ぶ。
未設定時は従来のローカル実行になる。上記のメモリ上の会話履歴はローカルのみ。

### 初回の準備

既存の Terraform が用意する GitHub 連携と東京の Artifact Registry
（ontology）を使う。以下の追加設定はこのワークフローや既存 Terraform では作成しない。

1. 同じプロジェクトで Vertex AI、Cloud Run、Secret Manager、Artifact Registry
   の API を有効化する。東京リージョンで利用できる Gemini モデルを選ぶ。
2. Webhook と Runtime に別々の実行サービスアカウントを作る。
   Webhook には対象 Runtime の `aiplatform.reasoningEngines.get` と
   `aiplatform.reasoningEngines.query`、Runtime には Gemini の推論と
   Sessions・イベント操作の権限（例 `roles/aiplatform.user`）を付与する。
   カスタム実行 ID の利用に必要なサービスエージェントの設定も
   [公式手順](https://cloud.google.com/vertex-ai/generative-ai/docs/agent-engine/set-up)で確認する。
3. Secret Manager に次の値を登録し、対応する実行 ID にだけ各シークレットの
   `roles/secretmanager.secretAccessor` を付与する。最新版を起動時に読む。

   | ID | シークレット名 | 値 |
   | --- | --- | --- |
   | Webhook | agent-line-channel-secret | LINE チャネルシークレット |
   | Webhook | agent-line-access-token | LINE チャネルアクセストークン |
   | Webhook | agent-line-allowed-user-ids | 許可する userId のカンマ区切り |
   | Runtime | agent-mcp-access-token | backend の OAuth アクセストークン |

4. 既存のデプロイ ID は backend の更新権限だけでは不足する。
   両実行 ID への `roles/iam.serviceAccountUser`、Runtime の一覧・作成・更新・取得と
   オペレーション参照、Cloud Run の作成・更新・公開用 IAM 設定権限を追加する。
   公開用の `run.services.setIamPolicy` は `roles/run.developer` に含まれない。
   可能な範囲で付与先を対象リソースに限定する。
5. GitHub Actions の既存 Secrets（`GCP_PROJECT_ID`、
   `GCP_WORKLOAD_IDENTITY_PROVIDER`、`GCP_DEPLOY_SERVICE_ACCOUNT`）に加え、
   以下を Repository variables に登録する。

   | 変数 | 値 |
   | --- | --- |
   | AGENT_WEBHOOK_SA | Webhook 実行 ID のメールアドレス |
   | AGENT_RUNTIME_SA | Runtime 実行 ID のメールアドレス |
   | AGENT_MCP_URL | 信頼できる backend の HTTPS URL（末尾 /mcp） |
   | AGENT_GEMINI_MODEL | 使用する Gemini モデル ID |

### デプロイと疎通確認

1. main にマージ後、Actions の Deploy agent を main で手動実行する。
   テスト、イメージの push、Runtime のソースデプロイ、Cloud Run の反映の順で進む。
   同じリージョンの表示名 ontology-knowledge はこの用途専用とする。
   一致がなければ作成し、1 件なら更新し、複数なら停止する。
   Runtime 更新後に Cloud Run が失敗しても Runtime は自動で戻らない。
   復旧時は修正または revert を main に反映して再実行する。
2. LINE Developers に Cloud Run の URL 末尾に `/api/v1/line/webhook` を
   付けて登録する。公開 HTTP 入口では LINE 署名と許可リストを検証する。
3. 接続確認後、許可ユーザーから検索、続けて「その中の最初の本は？」、
   「リセット」を送る。別ユーザーと履歴が混ざらないことも確認する。
   MCP トークン期限切れ時は Secret の新しいバージョンを作り、再デプロイする。

### セッションと長期記憶

- Webhook はチャネルシークレットを鍵に HMAC で LINE userId を仮名化する。
  チャネルシークレットの変更で以前の会話は引き継げなくなる。
- [Sessions](https://docs.cloud.google.com/gemini/platform/scale/sessions/manage-with-api)
  に会話とツール結果が保存される。TTL は作成から24時間で、発言ごとに延長しない。
  「リセット」は本人のセッションを削除し、次回の質問で作り直す。
- [Memory Bank](https://docs.cloud.google.com/gemini/platform/scale/memory-bank/use-with-adk)
  は未使用。導入時は本人の同意を得た回答形式や興味などに絞り、
  ユーザーごとに検索範囲を制限する。記憶の確認・削除手段を用意し、
  ノート本文や検索結果の長期保存は避ける。ナレッジは毎回 MCP から検索する。
- Webhook は最小0台、最大1台で、アクセスが途絶えると0台まで縮退できる。
  応答後も返信処理を続けるため、起動中は CPU を常時割り当て、停止までの待機時間も課金される。
  0台からの起動時は応答に時間がかかる。イベント重複判定とユーザーごとの排他はプロセス内のみ。
  再起動・リビジョン切り替え時の重複や返信消失、40 秒の待機打ち切り後に
  Runtime 側で処理が続く可能性がある。拡張時は永続キューと共有の重複判定を導入する。
