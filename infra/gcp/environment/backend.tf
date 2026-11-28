# state 用バケットは事前に作成する(README.md 参照)。
# バケット名は `terraform init -backend-config="bucket=<name>"` で渡す。
terraform {
  backend "gcs" {
    prefix = "ontology"
  }
}
