# インフラの構成

## 全体構成図

実線は実行時と運用時のアクセス、点線は認証と権限の取得を表す。

```mermaid
flowchart LR
    Client[MCP クライアント]
    Browser[ブラウザ]
    Operator[運用者]

    subgraph GitHub[GitHub Actions]
        Deploy[Deploy backend<br>Deploy frontend]
        DeployAgent[Deploy agent]
        Backup[Backup Neo4j<br>Restore Neo4j]
    end

    subgraph GCP[GCP プロジェクト]
        Run[Cloud Run<br>ontology-backend]
        FE[Cloud Run<br>ontology-frontend]
        Agent[Cloud Run<br>ontology-agent]
        Runtime[Agent Runtime<br>ontology-knowledge]
        AR[(Artifact Registry)]
        FS[(Firestore<br>ontology-auth)]
        SM[(Secret Manager)]
        DAI[Document AI<br>us ロケーション]
        Bucket[(Cloud Storage<br>バックアップ)]
        State[(Cloud Storage<br>Terraform state)]
        Archive[(Cloud Storage<br>認識結果の JSON と整形した本文)]
        WIF[Workload Identity 連携]
    end

    OAuth[Google OAuth]
    Neo4j[(Neo4j Aura)]

    Client -->|HTTPS| Run
    LINE[LINE] -->|Webhook| Agent
    Agent -->|呼び出し| Runtime
    Runtime -->|MCP| Run
    Agent -->|シークレットの参照| SM
    Runtime -->|シークレットの参照| SM
    DeployAgent -->|イメージの push| AR
    DeployAgent -->|リビジョンの更新| Agent
    DeployAgent -->|作成と更新| Runtime
    AR -->|イメージの取得| Agent
    DeployAgent -.->|OIDC| WIF
    Browser -->|画面の取得| FE
    Browser -->|REST| Run
    Run -->|利用者の認証| OAuth
    Run -->|OAuth の登録情報とトークン| FS
    Run -->|シークレットの参照| SM
    Run -->|画像の文字起こし| DAI
    Run -->|認識結果と整形した本文の保存| Archive
    Run -->|ナレッジグラフ| Neo4j

    Deploy -->|イメージの push| AR
    Deploy -->|リビジョンの更新| Run
    Deploy -->|リビジョンの更新| FE
    AR -->|イメージの取得| Run
    AR -->|イメージの取得| FE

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
| Cloud Run(backend) | backend の MCP サーバーと REST API を実行する |
| Cloud Run(frontend) | frontend の静的ファイルを nginx で配信する |
| Cloud Run(agent) | LINE の Webhook を受け、Agent Runtime を呼び出す。0〜1台で、CPU を常に割り当てる |
| Agent Runtime | Gemini と backend の MCP を使って回答する。本体は `Deploy agent` が作る |
| Artifact Registry | backend、frontend、agent のイメージを保存する |
| Firestore | OAuth の登録情報とトークンを保存する |
| Document AI | 画像の文字起こし(OCR プロセッサ。`us` ロケーション)を行う |
| Secret Manager | パスワードと鍵を保持する |
| Cloud Storage(認識結果) | Document AI の応答の JSON(本文を含む)と整形した本文を保存する。非公開で、自動削除はしない |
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

インスタンス数、同時リクエスト数、タイムアウト、CPU、メモリは、backend と
frontend で別々に指定できる([infra/README.md](../../infra/README.md#cloud-run-の規模))。
次の表は backend の既定値である。

| 設定 | 既定値 | 理由・影響 |
| --- | --- | --- |
| リージョン | `asia-northeast1`(既定) | デプロイのワークフローにも固定値で書いている |
| インスタンス数 | 0〜1 | レート制限の回数などをメモリに持つため、増やすと全体の上限が緩む |
| 同時リクエスト数 | 10 | 最大インスタンス数が1の場合、超える負荷を受けても増えない |
| タイムアウト | 60秒 | |
| CPU、メモリ | 1、512 MiB | CPU はリクエスト処理中のみ割り当て、起動時は増やす |
| 公開範囲 | インターネット、IAM 認証なし | [access-control.md](access-control.md#公開範囲) を参照する |

frontend の既定値も同じである。静的配信のため状態は持たない。
Cloud Armor の代わりに、最大インスタンス数で費用と負荷の上限を決める。
URL は `https://ontology-frontend-<PROJECT_NUMBER>.<REGION>.run.app` である。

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
