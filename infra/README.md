# infra

GCP のインフラを Terraform で管理する。環境は1つ(dev/prd の分離なし)。

## 構成

| パス | 内容 |
| --- | --- |
| `gcp/environment/` | ルートモジュール。`terraform` はここで実行する(API 有効化、Artifact Registry、サービスアカウント、各モジュールの呼び出し) |
| `gcp/modules/cloud_run/` | Cloud Run サービス(backend と frontend で共用) |
| `gcp/modules/auth/` | OAuth 用の Firestore、Secret Manager、権限 |
| `gcp/modules/document_ai/` | 文字起こし用の Document AI の OCR プロセッサと呼び出し権限、応答の JSON の保存先バケット(`<PROJECT_ID>-document-ai`) |
| `gcp/modules/agent/` | agent の Cloud Run、サービスアカウント、Secret Manager、権限 |
| `gcp/modules/backup/` | Neo4j のバックアップ用バケット、サービスアカウント、権限 |
| `gcp/modules/deploy/` | デプロイ用サービスアカウント、Workload Identity 連携 |

通信経路: Client → Cloud Run(`run.app` の URL)

frontend の URL は `https://ontology-frontend-<PROJECT_NUMBER>.<REGION>.run.app`。
適用後は `terraform output -raw frontend_url` で確認できる。

backend の URL は `https://ontology-backend-<PROJECT_NUMBER>.<REGION>.run.app`。
適用後は `terraform output -raw backend_url` で確認できる。
プロジェクト番号は次のコマンドで確認する。

```bash
gcloud projects describe <PROJECT_ID> --format='value(projectNumber)'
```

## 初回セットアップ

```bash
gcloud auth application-default login

# state 用バケット(1回だけ)
gcloud storage buckets create gs://<PROJECT_ID>-tfstate \
  --project <PROJECT_ID> --location asia-northeast1 \
  --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets update gs://<PROJECT_ID>-tfstate --versioning

cd infra/gcp/environment
cp terraform.tfvars.example terraform.tfvars   # 値を編集
terraform init -backend-config="bucket=<PROJECT_ID>-tfstate"

# 先にシークレットの入れ物を作る
terraform apply \
  -target=module.auth.google_secret_manager_secret.backend \
  -target=google_secret_manager_secret.neo4j_password
```

続けて「OAuth の設定」と「Neo4j の設定」でシークレットを登録してから、全体を適用する。

```bash
terraform plan
terraform apply
```

## Cloud Run の規模

`terraform.tfvars` の `backend_service` と `frontend_service` で、サービスごとに
指定し、`terraform apply` する。省略した項目は既定値になる。
項目名を誤るとエラーにならず無視されるため、`terraform plan` で反映を確認する。

| 項目 | 内容 | 既定値 |
| --- | --- | --- |
| `min_instance_count` | 常に起動しておく数。1以上にすると待機中も費用がかかる | 0 |
| `max_instance_count` | 最大インスタンス数 | 1 |
| `concurrency` | 1インスタンスの同時リクエスト数 | 10 |
| `timeout_seconds` | リクエストのタイムアウト(秒) | 60 |
| `cpu` | CPU | `"1"` |
| `memory` | メモリ | `"512Mi"` |

```hcl
frontend_service = {
  max_instance_count = 3
}
```

backend は次の値をインスタンスのメモリで数える。`max_instance_count` を
2以上にすると、全体の上限は最大で台数倍に緩む。

- OAuth のエンドポイントのレート制限
- 文字起こしの同時実行数(`DOCUMENT_AI_MAX_CONCURRENCY`)

## OAuth の設定

1. Google Cloud コンソールの「Google Auth Platform」で同意画面を設定する。
   対象を外部・テストにする場合は、テストユーザーに自分を追加する。
2. 種類が「ウェブアプリケーション」の OAuth クライアントを作る。
   承認済みリダイレクト URI は `<backend の URL>/auth/callback`。
   frontend のログインにも同じクライアントを使うため、承認済みの
   JavaScript 生成元に `<frontend の URL>`(末尾の `/` なし)を登録する。
   URL は `infra/gcp/environment` で `terraform output -raw frontend_url`
   を実行して確認する。
3. クライアント ID を `google_client_id` に設定する。
4. シークレットを登録する。

```bash
# クライアントシークレット(入力は表示されない)
read -rs VALUE && printf '%s' "$VALUE" |
  gcloud secrets versions add ontology-google-client-secret --data-file=-

# 署名鍵
openssl rand -base64 48 | tr -d '\n' |
  gcloud secrets versions add ontology-auth-signing-key --data-file=-

# 保存データの暗号鍵(Fernet 形式)
openssl rand -base64 32 | tr '+/' '-_' | tr -d '\n' |
  gcloud secrets versions add ontology-auth-storage-key --data-file=-
```

ChatGPT のカスタム MCP には `<backend の URL>/mcp` を登録し、認証方式は OAuth を選ぶ。

backend が認証結果を返す先は、既定では ChatGPT だけを許可する。
ほかの MCP クライアントを使う場合は、Cloud Run の環境変数
`AUTH_ALLOWED_REDIRECT_URIS`(JSON の配列)を `gcp/environment/main.tf` で指定する。

## Neo4j の設定

1. [Neo4j Aura](https://console.neo4j.io/) で AuraDB のインスタンスを作り、接続情報を控える。
2. `terraform.tfvars` の `neo4j_uri`、`neo4j_username`、`neo4j_database` に設定する。
3. パスワードを登録する。

```bash
read -rs VALUE && printf '%s' "$VALUE" |
  gcloud secrets versions add ontology-neo4j-password --data-file=-
```

データの投入は、リポジトリの `README.md` を参照する。
既存の環境に追加する場合は、シークレットの登録と `terraform apply` を済ませてからデプロイする。

## LINE の Webhook の設定

LINE の Developers コンソールで作成済みの Messaging API のチャネルを使う。
仕様は [line-webhook.md](../docs/application/backend/line-webhook.md) を参照する。

1. 次のシークレットを登録する。`terraform apply` で作成された後に登録する。

```bash
# チャネルシークレット(入力は表示されない)
read -rs VALUE && printf '%s' "$VALUE" |
  gcloud secrets versions add ontology-line-channel-secret --data-file=-

# チャネルアクセストークン(長期)
read -rs VALUE && printf '%s' "$VALUE" |
  gcloud secrets versions add ontology-line-channel-access-token --data-file=-
```

2. 新しいリビジョンをデプロイする。Cloud Run は `latest` の版を参照するため、
   値の登録前にデプロイすると起動に失敗する。既存の環境では、`terraform apply`
   とシークレットの登録を済ませてからデプロイする。
3. Developers コンソールの Messaging API 設定で、Webhook URL に
   `<backend の URL>/api/v1/line/webhook` を設定し、「Webhookの利用」を有効にする。
   「検証」で成功することを確認する。
4. 応答メッセージとあいさつメッセージの自動応答は無効にする(LINE 公式アカウントの設定)。
5. ボットをグループに招待し、メンションして返信を確認する。

## agent の設定

[agent](../docs/application/agent/overview.md) 用のリソースは
`gcp/modules/agent/` で作る。Agent Runtime(`ontology-knowledge`)の本体だけは、
`Deploy agent` が作成・更新する。

1. 必要なら `terraform.tfvars` の `agent_gemini_config` を指定し、
   `terraform apply` する。項目名を誤るとエラーにならず無視されるため、
   `terraform plan` で反映を確認する。`agent-mcp-url` と `agent-gemini-config` は
   値も登録される。
2. 残りのシークレットを登録する(入力は表示されない)。

```bash
# LINE のチャネルシークレット
read -rs VALUE && printf '%s' "$VALUE" |
  gcloud secrets versions add agent-line-channel-secret --data-file=-

# LINE のチャネルアクセストークン
read -rs VALUE && printf '%s' "$VALUE" |
  gcloud secrets versions add agent-line-access-token --data-file=-

# 許可する LINE の userId(カンマ区切り)
read -rs VALUE && printf '%s' "$VALUE" |
  gcloud secrets versions add agent-line-allowed-user-ids --data-file=-

# backend の OAuth アクセストークン
read -rs VALUE && printf '%s' "$VALUE" |
  gcloud secrets versions add agent-mcp-access-token --data-file=-
```

3. `Deploy agent` を実行する。それまで `ontology-agent` は初期イメージのままになる。
4. LINE Developers の Webhook URL に
   `<terraform output -raw agent_url>/api/v1/line/webhook` を設定する。
   backend の Webhook とは別のチャネルを使う。

## Neo4j のバックアップと復元

| ワークフロー | 実行 | 内容 |
| --- | --- | --- |
| `Backup Neo4j` | 毎日 03:17 (JST) と手動 | 書き出して `gs://<PROJECT_ID>-neo4j-backup/neo4j/` に保存し、一時的な Neo4j に復元して確認する |
| `Restore Neo4j` | 手動(承認が必要) | 指定したバックアップを確認し、`production` の場合は本番に復元する |

定期実行の時刻は GitHub 側の都合で遅れることがある。時刻と頻度は
`.github/workflows/backup-neo4j.yml` の `cron` で変更する。

### 初回設定

1. `terraform apply` する。
2. Settings → Environments で `neo4j-restore` を作る。承認者(Required reviewers)を
   設定し、Deployment branches を `main` だけにする。
3. Settings → Secrets and variables → Actions に次の値を登録する
   (`GCP_PROJECT_ID` と `GCP_WORKLOAD_IDENTITY_PROVIDER` はデプロイと共通)。

| 種類 | 名前 | 値 |
| --- | --- | --- |
| Secret | `NEO4J_URI` | AuraDB の接続 URI |
| Variable | `NEO4J_USERNAME` | `terraform.tfvars` の `neo4j_username` |
| Variable | `NEO4J_DATABASE` | `terraform.tfvars` の `neo4j_database` |
| Secret | `BACKUP_BUCKET` | `terraform output -raw backup_bucket` |
| Secret | `GCP_BACKUP_SERVICE_ACCOUNT` | `terraform output -raw backup_service_account` |
| Secret | `GCP_RESTORE_SERVICE_ACCOUNT` | `terraform output -raw restore_service_account` |

4. `Backup Neo4j` を手動で実行して成功を確認し、続けて `Restore Neo4j` を
   `verify` で実行する。

```bash
gh workflow run backup-neo4j.yml --ref main
```

### 保持期間

- `terraform.tfvars` の `backup_retention_days`(既定は30)で変更し、`terraform apply` する。
  短くすると、期限を過ぎる既存のバックアップも削除される。
- 削除されたバックアップは、7日間は論理削除から戻せる。
- 上書き前に退避した `neo4j/pre-restore/` も、同じ日数で削除される。

### 復元手順

[Neo4j の復元手順](../docs/infra/runbooks/neo4j-restore.md) を参照する。

### 失敗の確認

- 定期実行の失敗は GitHub の通知で確認する。通知が有効か確認しておく。
- 公開リポジトリは60日間活動がないと定期実行が無効になる。この場合は通知が出ないため、
  月に1回は最新のバックアップの日付を確認し、あわせて `verify` を実行する。

## デプロイ

GitHub Actions の `Deploy backend` を手動で実行する。`main` ブランチからのみ実行できる。

初回は、リポジトリの Settings → Secrets and variables → Actions の
Secrets に次の値を登録する。ログは公開されるため、Variables には登録しない
(Variables はログでマスクされない)。

| Secret | 値 |
| --- | --- |
| `GCP_PROJECT_ID` | プロジェクト ID |
| `SERVICE_URL` | `terraform output -raw backend_url` |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | `terraform output -raw workload_identity_provider` |
| `GCP_DEPLOY_SERVICE_ACCOUNT` | `terraform output -raw deploy_service_account` |

```bash
gh workflow run deploy-backend.yml --ref main
```

問題があるリビジョンは、直前のリビジョンへ通信を戻す。

```bash
gcloud run revisions list --service ontology-backend --region asia-northeast1
gcloud run services update-traffic ontology-backend \
  --region asia-northeast1 --to-revisions <REVISION>=100
```

戻した後は通信先が固定される。次のデプロイ後に
`--to-latest` を指定して `update-traffic` を実行する。

## Google Drive への保存の設定

画面キャプチャの「Google Drive に保存」を使う場合に行う。API(Drive API、Picker API)は
`terraform apply` で有効になる。

1. 「Google Auth Platform」の「データアクセス」で、スコープ
   `https://www.googleapis.com/auth/drive.file` を追加する。
2. 「API とサービス」の「認証情報」で API キーを作る。キーは配信する JavaScript に
   含まれるため、必ず次の制限を付ける。
   - アプリケーションの制限: ウェブサイト。`<frontend の URL>/*` と
     `https://docs.google.com/*` を登録する。
   - API の制限: Google Picker API のみ。
3. GitHub の Secrets に `GOOGLE_API_KEY` として登録し、`Deploy frontend` を実行する。
   未登録なら、操作欄は表示されない。

## frontend のデプロイ

初回は次の順で行う。

1. `terraform apply` する(初期イメージの `ontology-frontend` が作られる)。
2. OAuth クライアントの「承認済みの JavaScript 生成元」に、
   `terraform output -raw frontend_url` の値を追加する。
3. GitHub の Secrets に次の値を登録する(ほかはデプロイと共通)。

| Secret | 値 |
| --- | --- |
| `FRONTEND_URL` | `terraform output -raw frontend_url` |
| `GOOGLE_CLIENT_ID` | `terraform.tfvars` の `google_client_id` |
| `GOOGLE_API_KEY` | 任意。「Google Drive への保存の設定」で作る API キー |

4. `Deploy frontend` を実行する。ビルド時に `SERVICE_URL`(backend の URL)と
   `GOOGLE_CLIENT_ID` が埋め込まれる。

```bash
gh workflow run deploy-frontend.yml --ref main -f branch=main
```

`branch` に別のブランチを指定すると、そのブランチを検査して配信する。
環境は本番だけなので、配信中の画面が置き換わる。信頼できるブランチだけを指定し、
確認後は `main` を指定して実行し直す。`--ref`(画面では Use workflow from)は
`main` のままにする。

デプロイが失敗した場合、接続先を含み得るコマンドの出力はログに表示しない。
原因は Cloud Run のコンソールか、手元で同じコマンドを実行して確認する。

直前のリビジョンへの戻し方は backend と同じで、サービス名を `ontology-frontend` にする。
backend の `FRONTEND_ORIGIN` には frontend の URL を、`ID_TOKEN_AUDIENCE` には
`google_client_id` を Terraform が設定する。frontend に埋め込むクライアント ID も同じ値にする。

## ロードバランサ構成からの移行

ALB と Cloud Armor を使っていた環境は、次の順で切り替える。
適用してから MCP クライアントを登録し直すまで、利用できない。

1. アプリ側のレート制限とリダイレクト先の制限を含むイメージをデプロイする。
2. OAuth クライアントの承認済みリダイレクト URI に、`run.app` の
   `<backend の URL>/auth/callback` を追加する。
3. `terraform.tfvars` から `domain_name`、`rate_limit_per_minute`、`waf_preview` を削除する。
4. `terraform plan` で、DNS ゾーン、Firestore、シークレットが削除対象にないことを
   確認して、`terraform apply` する。
5. GitHub の Secrets に `SERVICE_URL` を登録し、Variables の `DOMAIN_NAME` を削除する。
   `Deploy backend` を実行して疎通を確認する。
6. MCP クライアントを新しい URL で登録し直し、古いリダイレクト URI を削除する。

Cloud DNS ゾーンは GCP に残り、費用がかかる。ドメインを使わない場合は、
ほかに使っているレコードがないことを確認して削除する。DNSSEC を有効にしているため、
先にレジストラの DS レコードを削除する。

## 運用メモ

- Cloud Run のイメージ更新はデプロイ用ワークフローが行う。Terraform は初期イメージのみ設定し、以降の差分は無視する。
- Cloud Run はインターネットに公開する。未認証のリクエストもコンテナに届く。
- OAuth のエンドポイント(`/register`、`/authorize`、`/token`)は、アプリが接続元ごとに
  1分20回まで受け付ける。接続元は IPv4 ならアドレス、IPv6 なら /64 で区別する。
  `/register` は、全接続元の合計でも1分30回までとする。この上限に達している間は、
  正規の利用者も登録できない。
  回数はインスタンスごとにメモリに持つため、上限どおりに効くのは
  最大インスタンス数が1の場合である。
- WAF はない。
- 認証は Google の OAuth。`allowed_emails` の利用者だけがツールを使える。
- シークレットを更新した場合は、Cloud Run の新しいリビジョンをデプロイする。
- AuraDB の無料枠は、利用がない期間が続くと一時停止する。Aura のコンソールから再開する。
- `.terraform.lock.hcl` はコミットする。`terraform.tfvars` と state はコミットしない。
