# インフラの構成

## 全体構成図

実線は実行時と運用時のアクセス、点線は認証と権限の取得を表す。

```mermaid
flowchart LR
    Client[MCP クライアント]
    Operator[運用者]

    subgraph GitHub[GitHub Actions]
        Deploy[Deploy backend]
        Backup[Backup Neo4j<br>Restore Neo4j]
    end

    subgraph GCP[GCP プロジェクト]
        Run[Cloud Run<br>ontology-backend]
        AR[(Artifact Registry)]
        FS[(Firestore<br>ontology-auth)]
        SM[(Secret Manager)]
        Bucket[(Cloud Storage<br>バックアップ)]
        State[(Cloud Storage<br>Terraform state)]
        WIF[Workload Identity 連携]
    end

    OAuth[Google OAuth]
    Neo4j[(Neo4j Aura)]

    Client -->|HTTPS| Run
    Run -->|利用者の認証| OAuth
    Run -->|OAuth の登録情報とトークン| FS
    Run -->|シークレットの参照| SM
    Run -->|ナレッジグラフ| Neo4j

    Deploy -->|イメージの push| AR
    Deploy -->|リビジョンの更新| Run
    AR -->|イメージの取得| Run

    Backup -->|書き出しと復元| Neo4j
    Backup -->|保存と取得| Bucket
    Backup -->|パスワードの参照| SM

    Deploy -.->|OIDC| WIF
    Backup -.->|OIDC| WIF

    Operator -->|手動実行と承認| GitHub
    Operator -->|terraform apply| GCP
    Operator -->|state の読み書き| State
```

## 構成要素

GCP のリソースは Terraform で管理する。環境は1つで、dev と prd を分けない。

| 構成要素 | 役割 |
| --- | --- |
| Cloud Run | backend の MCP サーバーを実行する |
| Artifact Registry | backend のイメージを保存する |
| Firestore | OAuth の登録情報とトークンを保存する |
| Secret Manager | パスワードと鍵を保持する |
| Cloud Storage(バックアップ) | Neo4j の書き出しファイルを保存する |
| Workload Identity 連携 | GitHub Actions に鍵ファイルなしで権限を与える |

### Terraform の管理外

次のものは手作業で用意する。手順は [infra/README.md](../../infra/README.md) を参照する。

| 対象 | 管理外の理由 |
| --- | --- |
| Neo4j Aura のインスタンス | GCP の外のサービスで、Aura のコンソールで作る |
| Google OAuth の同意画面とクライアント | Google Cloud コンソールで設定する |
| Terraform state 用バケット | `terraform init` より前に必要になる |
| シークレットの値 | state に値を残さないため。入れ物と権限は Terraform で作る |
| GitHub の Environment、Secrets、Variables | GitHub 側の設定である |

## 実行環境

| 設定 | 値 | 理由・影響 |
| --- | --- | --- |
| リージョン | `asia-northeast1`(既定) | デプロイのワークフローにも固定値で書いている |
| インスタンス数 | 0〜1 | レート制限の回数をメモリに持つため、増やせない |
| 同時リクエスト数 | 10 | 超える負荷を受けても、インスタンスは増えない |
| タイムアウト | 60秒 | |
| CPU、メモリ | 1、512 MiB | CPU はリクエスト処理中のみ割り当て、起動時は増やす |
| 公開範囲 | インターネット、IAM 認証なし | [access-control.md](access-control.md#公開範囲) を参照する |

- 最小インスタンス数が0のため、利用がない後の最初のリクエストは起動を待つ。
- ロードバランサ、独自ドメイン、WAF はなく、`run.app` の URL で公開する。
- URL はプロジェクト番号を含む形式を使う。サービスの作成前に決まるため、
  認証の基準 URL(`AUTH_BASE_URL`)を環境変数に設定できる。
- リージョンを変える場合は、デプロイのワークフローの `REGION` も変える。

## 仕様書

| 文書 | 内容 |
| --- | --- |
| [access-control.md](access-control.md) | 公開範囲、権限、シークレット |
| [delivery-and-backup.md](delivery-and-backup.md) | CI、デプロイ、バックアップと復元 |
| [runbooks/neo4j-restore.md](runbooks/neo4j-restore.md) | Neo4j の復元手順 |
