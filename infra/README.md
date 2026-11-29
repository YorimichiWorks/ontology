# infra

GCP のインフラを Terraform で管理する。環境は1つ(dev/prd の分離なし)。

## 構成

| パス | 内容 |
| --- | --- |
| `gcp/environment/` | ルートモジュール。`terraform` はここで実行する(API 有効化、Artifact Registry、サービスアカウント、各モジュールの呼び出し) |
| `gcp/modules/cloud_run/` | Cloud Run サービス |
| `gcp/modules/load_balancer/` | ALB、証明書、Cloud DNS |
| `gcp/modules/cloud_armor/` | Cloud Armor のセキュリティポリシー |
| `gcp/modules/auth/` | OAuth 用の Firestore、Secret Manager、権限 |
| `gcp/modules/deploy/` | デプロイ用サービスアカウント、Workload Identity 連携 |

通信経路: Client → HTTPS ALB(Cloud Armor) → サーバーレス NEG → Cloud Run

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
   承認済みリダイレクト URI は `https://<ドメイン>/auth/callback`。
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

MCP クライアントには `https://<ドメイン>/mcp` を登録する。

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

## ドメインの設定

1つのドメインに対して、使う Cloud DNS ゾーンは1つにする。
ドメインが参照しないゾーンに A レコードがあると、名前解決できず、
証明書が `FAILED_NOT_VISIBLE` になる。

ゾーン名は `gcp/environment/main.tf` の `dns_zone_name` で指定する。
ドメインの取得方法に応じて、次のどちらかを行う。

### Cloud DNS ゾーンがまだない場合

1. 取得したいドメインを決め、`domain_name` に設定して `terraform apply` する。
2. ドメインを購入する(Cloud Domains や各レジストラ。有料)。
   Cloud Domains では、DNS に Terraform が作成したゾーンを選び、
   新しいゾーンを作らない。
3. ネームサーバーに `terraform output dns_name_servers` の値を設定する。
4. DNSSEC を有効にするため、Cloud DNS ゾーンの DS レコードをレジストラに登録する。

### ドメインの購入時にゾーンが作られている場合

レジストラの設定は変えず、作成済みのゾーンを Terraform に取り込む。

1. ゾーン名を確認し、`dns_zone_name` に設定する。

   ```bash
   gcloud dns managed-zones list
   ```

2. `domain_name` を設定し、`terraform apply` の前にゾーンを取り込む。

   ```bash
   terraform import \
     module.load_balancer.google_dns_managed_zone.main <ゾーン名>
   ```

   Terraform が別のゾーンを作成済みの場合は、先に state から外す。
   外したゾーンは GCP に残るため、疎通確認の後に削除する。

   ```bash
   terraform state rm module.load_balancer.google_dns_record_set.backend
   terraform state rm module.load_balancer.google_dns_managed_zone.main
   ```

3. `terraform plan` でゾーンの削除や再作成がないことを確認して、
   `terraform apply` する。

不要になったゾーンは、追加したレコードを消してから削除する。

```bash
gcloud dns record-sets delete <ドメイン>. --type=A --zone=<不要なゾーン名>
gcloud dns managed-zones delete <不要なゾーン名>
```

### 反映の確認

`dig` がロードバランサの IP アドレスを返し、証明書が `ACTIVE` になるまで待つ
(反映後、数十分以上かかることがある)。

```bash
dig +short <ドメイン>
gcloud compute ssl-certificates list
```

## デプロイ

GitHub Actions の `Deploy backend` を手動で実行する。`main` ブランチからのみ実行できる。

初回は、リポジトリの Settings → Secrets and variables → Actions の
Variables に次の値を登録する。

| 変数 | 値 |
| --- | --- |
| `GCP_PROJECT_ID` | プロジェクト ID |
| `DOMAIN_NAME` | `domain_name` と同じ値 |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | `terraform output -raw workload_identity_provider` |
| `GCP_DEPLOY_SERVICE_ACCOUNT` | `terraform output -raw deploy_service_account` |

```bash
gh workflow run deploy-backend.yml --ref main
```

証明書が `ACTIVE` になる前は、最後の疎通確認が失敗する。
問題があるリビジョンは、直前のリビジョンへ通信を戻す。

```bash
gcloud run revisions list --service ontology-backend --region asia-northeast1
gcloud run services update-traffic ontology-backend \
  --region asia-northeast1 --to-revisions <REVISION>=100
```

戻した後は通信先が固定される。次のデプロイ後に
`--to-latest` を指定して `update-traffic` を実行する。

## 運用メモ

- Cloud Run のイメージ更新はデプロイ用ワークフローが行う。Terraform は初期イメージのみ設定し、以降の差分は無視する。
- Cloud Run はロードバランサと内部からの通信のみ受け付ける。`run.app` の URL からは直接アクセスできない。
- 認証は Google の OAuth。`allowed_emails` の利用者だけがツールを使える。
- シークレットを更新した場合は、Cloud Run の新しいリビジョンをデプロイする。
- WAF ルールは該当する通信を遮断する。正常な通信が 403 になる場合はログを確認し、原因の調査中は `waf_preview = true`(記録のみ)にする。
- AuraDB の無料枠は、利用がない期間が続くと一時停止する。Aura のコンソールから再開する。
- ALB、Cloud Armor、Cloud DNS はアクセスがなくても費用がかかる。
- `.terraform.lock.hcl` はコミットする。`terraform.tfvars` と state はコミットしない。
