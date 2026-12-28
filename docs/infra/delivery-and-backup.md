# デプロイとバックアップ

実行と設定の手順は [infra/README.md](../../infra/README.md) を参照する。

## CI

CI の security Job は [セキュリティ診断](../security/security-pr.md) を呼び出す。
PR、main への push、デプロイ前のいずれでも同じ診断を行う。

PR と `main` への push で、次を検査する。

- `.env` ファイルと機密情報の混入、静的解析、依存関係の脆弱性
- Ruff の lint と書式
- backend のテスト(一時的な Neo4j を使う)
- frontend の lint、書式、型検査、テスト
- backend のイメージのビルド
- Terraform の書式と構文

CI は Terraform の `plan` と `apply` を行わない。[Terraform](#terraform) のワークフローで行う。

## Terraform

`Terraform` を手動で実行する。`main` からのみ実行できる。
[設定と実行の手順](../../infra/README.md#github-actions-で-terraform-を実行する)。

1. `Plan` ジョブが差分を作り、plan のファイルと詳しい差分を非公開バケットに保存する。
2. Summary に、変更されるリソースのアドレスと操作を表示する。
3. 承認者が確認し、`terraform-apply` の Environment で承認する。
4. `Apply reviewed plan` ジョブが、承認記録と plan のハッシュを確かめて、
   保存した同じ plan を適用する。

- 承認の対象と適用の内容を一致させるため、apply では plan を作り直さない。
- Environment に承認者がいないと GitHub は待たずに進むため、承認記録がなければ止める。
- 値を含む差分と失敗の詳細は、公開ログに出さず非公開バケットに置く。7日で削除する。
- Summary にはリソースのアドレスを出すため、`for_each` のキーに個人情報や
  秘密の値を使わない。

## デプロイ

`Deploy backend` を手動で実行する。`main` からのみ実行できる。

1. CI と同じ検査を行う。
2. イメージをビルドし、コミットの SHA をタグにして push する。
3. Cloud Run のイメージを、ダイジェスト指定で更新する。
4. 認証なしの `POST /mcp` が 401 を返すことを確認する。

- Terraform は初期イメージだけを設定し、以降のイメージの差分を無視する。
  `terraform apply` でイメージが戻らないようにするためである。
- 環境変数などの設定は Terraform で変更し、ワークフローはイメージだけを変える。
- 確認に失敗しても自動では戻さない。
  [手動で直前のリビジョンに戻す](../../infra/README.md#デプロイ)。

## frontend のデプロイ

`Deploy frontend` を手動で実行する。ワークフローは `main` で実行し、
配信するブランチを `branch`(既定は `main`)で指定する。

1. 指定したブランチの先頭コミットを確定する。以降はこのコミットを使う。
2. そのコミットに、CI と同じ検査を行う。`main` 以外ではキャッシュを使わない。
3. `FRONTEND_URL`、`SERVICE_URL`、`GOOGLE_CLIENT_ID` などの Secrets が空でないことを確認する。空ならここで失敗する。
4. `VITE_API_BASE_URL`(backend の URL)と `VITE_GOOGLE_CLIENT_ID` をビルド引数にして
   イメージをビルドし、コミットの SHA をタグにして push する。
5. Cloud Run のイメージを、ダイジェスト指定で更新する。
6. `GET /` が成功し、`Content-Security-Policy` ヘッダーが付いていることを確認する。

- Terraform が設定するのは初期イメージだけで、以降の差分は無視する(backend と同じ)。
- 値はビルド時に埋め込まれるため、変更したら再デプロイする。

## 公開ログに出さない値

このリポジトリは公開されており、実行ログも誰でも読める。

- GCP のプロジェクト ID、サービスアカウント、Workload Identity プロバイダ、
  バケット名、URL、クライアント ID は Secrets に置く。Variables はマスクされない。
- Secrets のマスクは、値の文字列が一致した場合だけ働く。URL の別形式や
  ホスト名だけは隠れないため、`gcloud`、`docker push`、`curl` の出力は表示しない。

## バックアップ

`Backup Neo4j` を毎日と手動で実行する。

1. 本番の Neo4j を書き出す。
2. バックアップ用バケットに保存する。同じ名前は上書きしない。
3. 一時的な Neo4j に復元できることを確認する。

- 保存してから確認するため、確認に失敗してもファイルは残る。
  失敗した実行のファイルは、復元に使う前に `verify` で確かめる。
- 保持日数(既定は30日)を過ぎたファイルは削除する。削除後の7日間は
  論理削除から戻せる。
- 定期実行は GitHub に依存し、遅れたり無効になったりすることがある。
  [失敗の確認](../../infra/README.md#失敗の確認) を参照する。

ファイルの形式と検証の内容は
[投入・書き出し・復元](../application/backend/data-transfer.md) を参照する。

## 復元

`Restore Neo4j` を手動で実行する。手順は
[Neo4j の復元手順](runbooks/neo4j-restore.md) を参照する。

- どの対象でも、先に一時的な Neo4j への復元で確認する。
- `verify` は本番に接続しない。
- `production` で `replace` を指定した場合は、現在のデータを
  `neo4j/pre-restore/` に退避する。退避に失敗すると本番を変更しない。
- `verify` でも Environment の承認が必要である。
- バックアップと復元は別々に排他するため、同時に実行され得る。
