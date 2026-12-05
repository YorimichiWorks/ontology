# infra

GCP のインフラを Terraform で管理する。環境は1つ(dev/prd の分離なし)。

## 構成

| パス | 内容 |
| --- | --- |
| `gcp/environment/` | ルートモジュール。`terraform` はここで実行する(API 有効化、Artifact Registry、サービスアカウント、各モジュールの呼び出し) |
| `gcp/modules/cloud_run/` | Cloud Run サービス |
| `gcp/modules/auth/` | OAuth 用の Firestore、Secret Manager、権限 |
| `gcp/modules/backup/` | Neo4j のバックアップ用バケット、サービスアカウント、権限 |
| `gcp/modules/deploy/` | デプロイ用サービスアカウント、Workload Identity 連携 |

通信経路: Client → Cloud Run(`run.app` の URL)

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

## OAuth の設定

1. Google Cloud コンソールの「Google Auth Platform」で同意画面を設定する。
   対象を外部・テストにする場合は、テストユーザーに自分を追加する。
2. 種類が「ウェブアプリケーション」の OAuth クライアントを作る。
   承認済みリダイレクト URI は `<backend の URL>/auth/callback`。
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

## Neo4j のバックアップ先

バックアップは `gs://<PROJECT_ID>-neo4j-backup` に保存する。
定期実行と復元のワークフローは未実装。

- 保持日数は `terraform.tfvars` の `backup_retention_days`(既定は30)で変更し、
  `terraform apply` する。短くすると、期限を過ぎる既存のバックアップも削除される。
- 削除されたバックアップは、7日間は論理削除から戻せる。
- バックアップ用サービスアカウントは追加だけできる。
- 復元用サービスアカウントは、GitHub の Environment `neo4j-restore` を指定した
  `main` のジョブだけが使える。Environment には承認者と、デプロイ元を `main` に
  限る設定を登録する。

## デプロイ

GitHub Actions の `Deploy backend` を手動で実行する。`main` ブランチからのみ実行できる。

初回は、リポジトリの Settings → Secrets and variables → Actions の
Variables に次の値を登録する。

| 変数 | 値 |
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

## ロードバランサ構成からの移行

ALB と Cloud Armor を使っていた環境は、次の順で切り替える。
適用してから MCP クライアントを登録し直すまで、利用できない。

1. アプリ側のレート制限とリダイレクト先の制限を含むイメージをデプロイする。
2. OAuth クライアントの承認済みリダイレクト URI に、`run.app` の
   `<backend の URL>/auth/callback` を追加する。
3. `terraform.tfvars` から `domain_name`、`rate_limit_per_minute`、`waf_preview` を削除する。
4. `terraform plan` で、DNS ゾーン、Firestore、シークレットが削除対象にないことを
   確認して、`terraform apply` する。
5. GitHub の Variables に `SERVICE_URL` を登録し、`DOMAIN_NAME` を削除する。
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
  回数はメモリに持つため、最大インスタンス数1を前提とする。
- WAF はない。
- 認証は Google の OAuth。`allowed_emails` の利用者だけがツールを使える。
- シークレットを更新した場合は、Cloud Run の新しいリビジョンをデプロイする。
- AuraDB の無料枠は、利用がない期間が続くと一時停止する。Aura のコンソールから再開する。
- `.terraform.lock.hcl` はコミットする。`terraform.tfvars` と state はコミットしない。
