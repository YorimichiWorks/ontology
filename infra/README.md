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
terraform apply -target=module.auth.google_secret_manager_secret.backend
```

続けて「OAuth の設定」でシークレットを登録してから、全体を適用する。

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

## GitHub Actions で Terraform を実行する

`Terraform` ワークフローは `main` から手動で開始する。最初に `Plan` ジョブが差分を作成し、
`Apply reviewed plan` ジョブは GitHub Environments の承認を待つ。
plan の詳細と保存済みファイルは非公開の GCS バケットに保存する。

### 初回の認証設定

既存の state バケットと OAuth シークレットを準備した後、GCP 管理者が
Terraform 専用のサービスアカウントと Workload Identity Pool を一度だけ作成する。
以下の `PROJECT_ID` と `STATE_BUCKET` は既存環境の値を指定する。

```bash
PROJECT_ID=<PROJECT_ID>
STATE_BUCKET=<EXISTING_STATE_BUCKET>
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
PLAN_BUCKET="${PROJECT_ID}-tfplans"
POOL=ontology-terraform
SA="ontology-terraform@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud services enable iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com \
  --project="$PROJECT_ID"
gcloud iam service-accounts create ontology-terraform --project="$PROJECT_ID"
gcloud iam workload-identity-pools create "$POOL" \
  --project="$PROJECT_ID" --location=global
gcloud iam workload-identity-pools providers create-oidc github \
  --project="$PROJECT_ID" --location=global --workload-identity-pool="$POOL" \
  --issuer-uri=https://token.actions.githubusercontent.com \
  --attribute-mapping='google.subject=assertion.sub,attribute.repository_id=assertion.repository_id' \
  --attribute-condition="assertion.repository_id == '1443089082' && assertion.ref == 'refs/heads/main' && assertion.workflow_ref == 'YorimichiWorks/ontology/.github/workflows/terraform.yml@refs/heads/main' && assertion.event_name == 'workflow_dispatch'"

gcloud iam service-accounts add-iam-policy-binding "$SA" \
  --project="$PROJECT_ID" --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/${PROJECT_NUMBER}/locations/global/workloadIdentityPools/${POOL}/attribute.repository_id/1443089082"

gcloud storage buckets add-iam-policy-binding "gs://${STATE_BUCKET}" \
  --member="serviceAccount:${SA}" --role=roles/storage.objectAdmin

# plan 専用の非公開バケットを作成し、保存ファイルを7日で削除する。
lifecycle_file=$(mktemp)
printf '%s\n' '{"rule":[{"action":{"type":"Delete"},"condition":{"age":7}}]}' > "$lifecycle_file"
gcloud storage buckets create "gs://${PLAN_BUCKET}" \
  --project="$PROJECT_ID" --location=asia-northeast1 \
  --uniform-bucket-level-access --public-access-prevention \
  --lifecycle-file="$lifecycle_file"
rm -f "$lifecycle_file"

for role in roles/storage.objectCreator roles/storage.objectViewer; do
  gcloud storage buckets add-iam-policy-binding "gs://${PLAN_BUCKET}" \
    --member="serviceAccount:${SA}" --role="$role"
done
```

Terraform が管理する API、Artifact Registry、Cloud Run、Compute、Cloud DNS、Firestore、
Secret Manager、サービスアカウント、Workload Identity、プロジェクト IAM を操作できる
権限も、対象プロジェクトでこのサービスアカウントに付与する。組織でロールが定義されて
いる場合はそのロールを使う。定義済みロールで構成する場合の一例は
`roles/serviceusage.serviceUsageAdmin`、`roles/artifactregistry.admin`、
`roles/run.admin`、`roles/compute.admin`、`roles/dns.admin`、
`roles/datastore.owner`、`roles/secretmanager.admin`、
`roles/iam.serviceAccountAdmin`、`roles/iam.serviceAccountUser`、
`roles/iam.workloadIdentityPoolAdmin`、`roles/resourcemanager.projectIamAdmin`。
プロジェクト IAM を変更できるアカウントなので、上記の OIDC 条件を維持する。

### GitHub の設定と実行

ワークフローの初回実行前に、Settings → Environments で `terraform-apply` を作成する。
Deployment protection rules の **Required reviewers** に承認者を登録し、管理者による
保護ルールのバイパスを無効にする。承認者の Google Cloud アカウントには plan バケットの
`roles/storage.objectViewer` を付与する。Required reviewers を設定することで apply が承認を待つ。

リポジトリの Settings → Secrets and variables → Actions に登録する。

| 種類 | 名前 | 値 |
| --- | --- | --- |
| Variable | `GCP_TERRAFORM_WORKLOAD_IDENTITY_PROVIDER` | `projects/<PROJECT_NUMBER>/locations/global/workloadIdentityPools/ontology-terraform/providers/github` |
| Variable | `GCP_TERRAFORM_SERVICE_ACCOUNT` | `ontology-terraform@<PROJECT_ID>.iam.gserviceaccount.com` |
| Variable | `GCP_TERRAFORM_STATE_BUCKET` | 既存 state バケット名（`gs://` を除く） |
| Variable | `GCP_TERRAFORM_PLAN_BUCKET` | 非公開の plan 専用バケット名（`gs://` を除く） |
| Secret | `TERRAFORM_TFVARS_JSON` | 既存の `terraform.tfvars` と同じ値を入れた JSON オブジェクト |

JSON には `project_id`、`domain_name`、`google_client_id`、`allowed_emails`（文字列の配列）、
`github_repository`（`YorimichiWorks/ontology`）を設定する。ローカルで既定値を上書き
している変数も含める。

1. Actions の `Terraform` で **Run workflow** を選び、`main` から開始する。
   CLI からは `gh workflow run terraform.yml --ref main` で開始できる。
2. `Plan` ジョブの Summary に表示される `gcloud storage cat …/plan.txt` を実行し、変更内容を確認する。
3. 問題がなければ同じ実行画面で **Review deployments** → `terraform-apply` →
   **Approve and deploy** を選ぶ。適用を見送る場合は **Reject** を選ぶ。
   Apply ジョブは保存済み plan の SHA-256 を照合してから適用する。
   state が更新されて Terraform が plan を拒否した場合や、plan の保存期間が過ぎた場合は、新しい実行で確認し直す。

## 運用メモ

- Cloud Run のイメージ更新はデプロイ用ワークフローが行う。Terraform は初期イメージのみ設定し、以降の差分は無視する。
- Cloud Run はロードバランサと内部からの通信のみ受け付ける。`run.app` の URL からは直接アクセスできない。
- 認証は Google の OAuth。`allowed_emails` の利用者だけがツールを使える。
- シークレットを更新した場合は、Cloud Run の新しいリビジョンをデプロイする。
- WAF ルールは該当する通信を遮断する。正常な通信が 403 になる場合はログを確認し、原因の調査中は `waf_preview = true`(記録のみ)にする。
- ALB、Cloud Armor、Cloud DNS はアクセスがなくても費用がかかる。
- `.terraform.lock.hcl` はコミットする。`terraform.tfvars` と state はコミットしない。
