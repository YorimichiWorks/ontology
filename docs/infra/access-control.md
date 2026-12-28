# インフラのアクセス制御

利用者の認証とレート制限はアプリが行う。
[backend の認証と保護](../application/backend/access-control.md) を参照する。

## 公開範囲

Cloud Run はすべての経路から受け付け、`allUsers` に呼び出しを許可する。
MCP クライアントは Google の ID トークンを付けないため、IAM 認証を使えない。
未認証のリクエストもコンテナに届く。

frontend も同じ設定にする。ブラウザが画面を直接取得するため IAM 認証は使えない。
配信するのは公開済みのビルド成果物だけで、秘密情報は持たない。

agent の `ontology-agent` も公開する。LINE の署名と許可リストをアプリで検証する。

## サービスアカウントと権限

用途ごとに分け、権限は対象のリソースに限って与える。

| サービスアカウント | 使う主体 | 対象 | ロール |
| --- | --- | --- | --- |
| `ontology-backend` | Cloud Run | Firestore の `ontology-auth` | `datastore.user` |
| | | backend が使う6つのシークレット | `secretmanager.secretAccessor` |
| | | プロジェクトの Document AI | `documentai.apiUser` |
| | | 認識結果の JSON 用バケット | `storage.objectCreator` |
| `ontology-frontend` | Cloud Run | なし | なし(GCP の API を呼ばない) |
| `ontology-deploy` | `Deploy backend`、`Deploy frontend` | Artifact Registry の `ontology` | `artifactregistry.writer` |
| | | Cloud Run の `ontology-backend`、`ontology-frontend` | `run.developer` |
| | | `ontology-backend`、`ontology-frontend` サービスアカウント | `iam.serviceAccountUser` |
| `ontology-agent` | Cloud Run | agent の LINE の4つのシークレット | `secretmanager.secretAccessor` |
| | | プロジェクトの Agent Runtime | `ontologyAgentCaller`(取得と呼び出しだけ) |
| `ontology-agent-runtime` | Agent Runtime | agent の残りの3つのシークレット | `secretmanager.secretAccessor` |
| | | プロジェクト | `aiplatform.user`、`aiplatform.sessionUser` |
| `ontology-deploy` | `Deploy agent` | プロジェクト | `aiplatform.user` |
| | | Cloud Run の `ontology-agent` | `run.developer` |
| | | agent の2つのサービスアカウント | `iam.serviceAccountUser` |
| `ontology-backup` | `Backup Neo4j` | バックアップ用バケット | `storage.objectCreator` |
| | | Neo4j のパスワード | `secretmanager.secretAccessor` |
| `ontology-restore` | `Restore Neo4j` | バックアップ用バケット | `storage.objectCreator`、`storage.objectViewer` |
| | | Neo4j のパスワード | `secretmanager.secretAccessor` |
| `ontology-terraform` | `Terraform` | プロジェクト | [管理用のロール](../../infra/README.md#初回の認証設定) |

- `datastore.user` はプロジェクトに付与し、IAM の条件で対象のデータベースに絞る。
- `documentai.apiUser` は、プロセッサの処理の呼び出しだけができる。プロセッサの作成や削除はできない。
  Document AI にはプロセッサ単位の IAM がないため、プロジェクトに付与する。
- 認識結果の JSON 用バケットには、作成だけができる。保存済みの JSON の読み取り、上書き、
  削除はできない。
- バックアップ用は追加だけができる。漏れても、既存のバックアップを
  読み出したり消したりできない。

## GitHub Actions の認証

`ontology-agent-runtime` は、ID トークンで backend の MCP を読み取り専用で呼ぶ
([backend の認証](../application/backend/access-control.md#サービスアカウントからの-mcp-呼び出し))。
backend は公開されているため、呼び出しに IAM ロールは付けない。

サービスアカウントの鍵は発行せず、Workload Identity 連携を使う。

プロバイダは、指定したリポジトリの `main` ブランチで実行した
ワークフローのトークンだけを受け付ける。そのうえで、次の条件で
サービスアカウントを使える主体を絞る。

| サービスアカウント | 追加の条件 |
| --- | --- |
| `ontology-deploy` | リポジトリが一致する |
| `ontology-backup` | リポジトリが一致する |
| `ontology-restore` | Environment が `neo4j-restore` である |

`ontology-terraform` は、Terraform の管理外の専用プロバイダを使う。`main` の
`terraform.yml` を手動で実行した場合だけ受け付ける。プロジェクトの IAM を変更できるため、
ワークフローと Terraform の変更はレビューで確認する。`Plan` ジョブは承認の前に
このアカウントを使う。承認が守るのは適用の操作である。

- デプロイ用とバックアップ用は、ワークフローを限定しない。`main` に
  取り込まれたワークフローはどれも使えるため、ワークフローの変更は
  レビューで確認する。
- 復元の承認は GitHub の Environment の設定に依存する。承認者を設定して
  いないと、承認なしで実行できる。対象ブランチも `main` だけにする。

## シークレット

| シークレット | 内容 | 参照する主体 |
| --- | --- | --- |
| `ontology-google-client-secret` | OAuth のクライアントシークレット | backend |
| `ontology-auth-signing-key` | 署名鍵 | backend |
| `ontology-auth-storage-key` | 保存データの暗号鍵 | backend |
| `ontology-neo4j-password` | Neo4j のパスワード | backend、バックアップ、復元 |
| `ontology-line-channel-secret` | LINE のチャネルシークレット | 移行用に保管（サービスからの参照なし） |
| `ontology-line-channel-access-token` | LINE のチャネルアクセストークン | 移行用に保管（サービスからの参照なし） |
| `agent-line-channel-secret` | agent 用の LINE のチャネルシークレット | agent |
| `agent-line-access-token` | agent 用の LINE のチャネルアクセストークン | agent |
| `agent-line-allowed-user-ids` | 許可する LINE の userId | agent |
| `agent-line-allowed-group-ids` | 許可する LINE の groupId | agent |
| `agent-mcp-url` | backend の MCP の URL(Terraform が登録) | Agent Runtime |
| `agent-gemini-config` | Gemini の設定(Terraform が登録) | Agent Runtime |
| `agent-prompt-id` | 指示を管理するプロンプトの ID(Terraform が登録) | Agent Runtime |

- 機密値は Terraform の外で登録し、state に残さない。
- Cloud Run は `latest` の版を参照する。値を更新したら、新しいリビジョンを
  デプロイする。
- `NEO4J_URI` は秘密情報として扱う範囲が場所で異なる。Cloud Run では
  通常の環境変数、GitHub では公開ログに出さないため Secret にする。
- `terraform.tfvars` と state はコミットしない。
