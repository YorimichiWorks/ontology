# infra

GCP のインフラを Terraform で管理する。環境は1つ(dev/prd の分離なし)。

## 構成

| パス | 内容 |
| --- | --- |
| `*.tf` | ルートモジュール(API 有効化、Artifact Registry、サービスアカウント、Cloud Run) |
| `modules/cloud_run/` | Cloud Run サービスの再利用モジュール |

## 初回セットアップ

```bash
gcloud auth application-default login

# state 用バケット(1回だけ)
gcloud storage buckets create gs://<PROJECT_ID>-tfstate \
  --project <PROJECT_ID> --location asia-northeast1 \
  --uniform-bucket-level-access
gcloud storage buckets update gs://<PROJECT_ID>-tfstate --versioning

cd infra
cp terraform.tfvars.example terraform.tfvars   # project_id を編集
terraform init -backend-config="bucket=<PROJECT_ID>-tfstate"
terraform plan
terraform apply
```

## 運用メモ

- Cloud Run のイメージ更新は CI が行う。Terraform は初期イメージのみ設定し、以降の差分は無視する。
- 未認証アクセスは既定で禁止。公開する場合は `allow_unauthenticated = true`。
- `.terraform.lock.hcl` はコミットする。`terraform.tfvars` と state はコミットしない。
