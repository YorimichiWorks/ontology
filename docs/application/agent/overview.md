# LINE からナレッジグラフに質問する

`application/agent` は LINE の個別トークとグループでの Bot 宛てメンションを受け付け、Google ADK の
`knowledge` が Gemini と backend の MCP を使って回答する。
質問と検索結果が Gemini に送られる。許可した全員が同じグラフを検索できるため、
グラフの内容を共有してよい人だけを登録する。

## ローカルで試す

1. [backend の手順](../../../README.md) に沿って Neo4j と backend を起動する。
   ローカルでは `http://127.0.0.1:8000/mcp` を使う。
2. 以下を実行し、`.env` の `GOOGLE_API_KEY` に Gemini API キーを設定する。
   モデルの変更には `GEMINI_CONFIG` を使う（[Gemini の設定](#gemini-の設定)）。
   回答の指示は Prompt Management から読むため、[指示の管理](#指示の管理)の
   ローカルの設定も行う。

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

グループでは `LINE_ALLOWED_GROUP_IDS` に許可する groupId をカンマ区切りで設定する。
本番では Secret Manager の `agent-line-allowed-group-ids` に登録する。
未設定なら個別トークのみ受け付ける。回答は参加者全員に見えるため、共有可能なグループだけを指定する。
送信者も許可リストに必要。Bot 宛てのメンションを除いた本文が空の場合は返信しない。
個別トークと各グループの履歴は送信者ごとに独立し、「リセット」はその会話だけに適用する。
LINE Developers ではグループ参加を有効にし、Webhook URL は agent に統一する。

## 設定の読み込み

設定は `core/config.py` の `Settings`（pydantic-settings）が環境変数から読む。
ローカルでは `.env` の値も使う。本番では Secret Manager の値を、デプロイ設定で
環境変数として渡す。アプリは Secret Manager を直接呼ばない。

### Gemini の設定

`GEMINI_CONFIG` に次の形式の JSON を指定する。

```json
{"model": "<モデル ID>", "location": "global", "temperature": 1.0, "thinking_level": "low"}
```

| キー | 値 | 省略時 |
| --- | --- | --- |
| model | 使用する Gemini モデル ID | gemini-2.5-flash |
| location | global、us-central1 など | Agent Runtime のリージョン(ローカルは API キーの接続) |
| temperature | 0〜2 | モデルの既定値 |
| thinking_level | minimal、low、medium、high | モデルの既定値 |

`location` を指定すると、そのロケーションの Vertex AI でモデルを呼ぶ。
変わるのはモデルの接続先だけで、Runtime とセッションの場所は変わらない。
`global` では、質問と検索結果が日本国外で処理される可能性がある。
ローカルで指定する場合は、`GOOGLE_CLOUD_PROJECT` を設定し、
`gcloud auth application-default login` を実行する。

`thinking_level` は Gemini 3 以降のモデルで指定する。2.5 系では省略する。
対応する値はモデルごとに異なる。上記以外のキーや範囲外の値は起動時にエラーになる。

## 指示の管理

`knowledge` のシステム指示は、Agent Platform の Prompt Management で管理する。
コードに指示の予備は持たない。モデルや温度などは `GEMINI_CONFIG` で指定し、
プロンプト側の設定は使わない。

### プロンプトの作成と編集

1. Google Cloud コンソールの Agent Studio で、Agent Runtime と同じリージョンに
   プロンプトを作り、システム指示を入力して保存する。
2. プロンプト ID(数字)を `agent_prompt_id` に指定する
   ([infra の手順](../../../infra/README.md#agent-の設定))。

**保存した内容は、確認の工程なしで本番に反映される。** `roles/aiplatform.user`
を持つ利用者とサービスアカウントは指示を変更できる。検索結果中の命令を
実行しないといった安全上の指示も、プロンプトに含めて管理する。
戻すときは、Agent Studio で以前の版を復元する(SDK では `client.prompts.restore_version`)。
復元した本文が、そのまま最新版として本番に反映される。
プロンプトを削除すると全ての版が消え、復元できない。
`{...}` は置換されず、そのままモデルに渡る。

### 反映と失敗時の動作

- Agent Runtime はインスタンスごとに指示を30秒キャッシュし、期限が切れた後の
  最初の質問で取得し直す。1回の回答の中では同じ版を使う。
- 取得の失敗、2秒のタイムアウト、本文が空の場合は、直前に取得した指示を使い、
  30秒後に再取得する。
- 一度も取得できていない間は、タイムアウトを30秒にする。初回は認証情報の探索に
  時間がかかることがある(WSL から Windows 版の `gcloud` を呼ぶと約16秒)。
- 一度も取得できていない場合は回答せず、エラー案内を返す。次の質問で再取得する。
- 失敗と指示の変更(本文の SHA-256 の先頭12桁)は、警告ログに出る。

### ローカルの設定

`gcloud auth application-default login` を実行し、`.env` に次を設定する。

```sh
AGENT_PROMPT_ID=<プロンプト ID>
RUNTIME_PROJECT=<プロジェクト ID>
RUNTIME_LOCATION=<プロンプトのリージョン>
```

## 認証と運用

- MCP は Streamable HTTP で接続する。リモートでは `MCP_URL` に HTTPS URL を設定する。
  認証には、実行中のサービスアカウントの ID トークン(`aud` は `MCP_URL` のオリジン)を
  使い、期限が近づくと自動で取り直す。backend は
  [許可したサービスアカウント](../backend/access-control.md#サービスアカウントからの-mcp-呼び出し)
  だけを受け付ける。
- `MCP_ACCESS_TOKEN` を設定すると、ID トークンの代わりにその値を使う。
  手元の agent から、OAuth で発行したトークンで接続する場合に使う。
- ADK に公開するツールは search_graph、list_tags、list_notes、list_sources のみ。
  サービスアカウントでの接続では、backend も読み取りのツールだけを許可する。
- 署名不正は 401。通常のグループ投稿、許可外、テキスト以外、重複イベントは処理せず 200。
  ローカルでは受信後に FastAPI のバックグラウンド処理で回答を生成し、40 秒で打ち切る。
  生成失敗時は再試行を促す。LINE への送信失敗時の自動再送は行わない。
- ローカルは 1 プロセス用。LINE の会話履歴と重複判定（24 時間、最大 1 万件）はメモリ上にあり、
  再起動で消える。処理中の停止で返信が失われる可能性がある。
  複数インスタンスでの運用には共有ストレージと永続キューを用意する。
- `docker build -t ontology-agent .` でビルドできる。コンテナのポートは 8080。
  環境変数は実行時に渡す。コンテナ内の localhost はホストの backend を指さない。
- `uv run pytest`、`uv run ruff check .`、`uv run ruff format --check .` で検証する。

## 本番の構成

LINE → Cloud Run（ontology-agent）→ Cloud Tasks → 同サービスの署名検証付きワーカー → Agent Runtime（ontology-knowledge）
→ Gemini と backend MCP の順に呼び出す。既存の backend の Webhook は変更しない。
`AGENT_ENGINE_NAME` に Runtime の完全なリソース名を設定すると、Webhook は
実行サービスアカウントの認証情報で Runtime を取得し、`async_query` を呼ぶ。
未設定時は従来のローカル実行になる。上記のメモリ上の会話履歴はローカルのみ。

### 返信の永続化

- Cloud Run では Deploy agent が `LINE_QUEUE`、`LINE_WORKER_URL`、`LINE_BUCKET` を設定する。
  先に Terraform を適用し、LINE Developers で Webhook の再送を有効にする。
  キュー登録失敗時は 503 を返す。全対象イベントを登録済みなら 200 を返す。
- タスク名と Cloud Storage のオブジェクト名には webhookEventId（省略時は message.id）の
  SHA-256 を使う。タスクには質問、ユーザー識別子、返信トークンを含むため閲覧権限を限定する。
  ワーカーはチャネルシークレットでタスク本文の署名を検証する。鍵の切り替え時は未処理タスクに注意する。
- `core/delivery.py` で保存先を組み立て、ワーカーは `Deliver.execute(job)` を呼ぶ。
  同じイベントの再試行でも実行ごとに `StorageRecord` を作り、世代番号を共有しない。
- 処理状態は世代番号による条件付き書き込みで更新する。生成中は43秒、送信中は6秒の
  排他期限を設け、停止した場合は期限後に再開する。回答を送信前に保存し、再送時に再利用する。
  成功または失敗確定時に回答を除き、作成から1日経過したオブジェクトを自動削除の対象にする。
- 返信開始は受信から55秒以内に限る。再配信時はイベント発生から20分も上限とする。
  生成は最長40秒で、失敗時は案内文を送る。障害が長引くと返信できない。
  生成直後の保存前に停止すると再生成され得る。LINE が受理した後の通信断では、
  使用済みトークンでの再試行が拒否され、実際には届いていても失敗記録になる場合がある。

### 初回の準備

agent の API、サービスアカウント、権限、シークレット、Cloud Run は
[infra](../../../infra/README.md#agent-の設定) の Terraform で作る。
手順（適用と、手動で登録するシークレット）もそちらを参照する。
GitHub Actions は backend と共通の Secrets（`GCP_PROJECT_ID`、
`GCP_WORKLOAD_IDENTITY_PROVIDER`、`GCP_DEPLOY_SERVICE_ACCOUNT`）を使う。

### デプロイと疎通確認

1. main にマージ後、Actions の Deploy agent を main で手動実行する。
   テスト、イメージの push、Runtime のソースデプロイ、Cloud Run の反映の順で進む。
   同じリージョンの表示名 ontology-knowledge はこの用途専用とする。
   一致がなければ作成し、1 件なら更新し、複数なら停止する。
   Runtime 更新後に Cloud Run が失敗しても Runtime は自動で戻らない。
   復旧時は修正または revert を main に反映して再実行する。
2. LINE Developers に、`terraform output -raw agent_url` の末尾に
   `/api/v1/line/webhook` を付けて登録する。公開 HTTP 入口では LINE 署名と
   許可リストを検証する。
3. 接続確認後、許可ユーザーから検索、続けて「その中の最初の本は？」、
   「リセット」を送る。別ユーザーと履歴が混ざらないことも確認する。
   Gemini の設定を変えた場合は、`terraform apply` の後に再デプロイする。

### セッションと長期記憶

- Webhook はチャネルシークレットを鍵に HMAC で LINE userId（グループでは groupId と userId の組）を仮名化する。
  チャネルシークレットの変更で以前の会話は引き継げなくなる。
- [Sessions](https://docs.cloud.google.com/gemini/platform/scale/sessions/manage-with-api)
  に会話とツール結果が保存される。TTL は作成から24時間で、発言ごとに延長しない。
  「リセット」は本人のセッションを削除し、次回の質問で作り直す。
- [Memory Bank](https://docs.cloud.google.com/gemini/platform/scale/memory-bank/use-with-adk)
  は未使用。導入時は本人の同意を得た回答形式や興味などに絞り、
  ユーザーごとに検索範囲を制限する。記憶の確認・削除手段を用意し、
  ノート本文や検索結果の長期保存は避ける。ナレッジは毎回 MCP から検索する。
- Webhook は最小0台、最大1台で、アクセスが途絶えると0台まで縮退できる。
  起動中は CPU を常時割り当て、停止までの待機時間も課金される。
  ユーザーごとの排他はプロセス内のみ。待機打ち切り後も Runtime 側で処理が続く可能性がある。
