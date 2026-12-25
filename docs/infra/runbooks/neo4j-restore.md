# Neo4j の復元手順

`Restore Neo4j` ワークフローで、バックアップからグラフを復元する。
バックアップの仕組み、初回設定、保持期間は
[infra/README.md](../../../infra/README.md#neo4j-のバックアップと復元) を参照する。

## 手順

1. 本番を復元する場合は、復元が終わるまで REST API からの追加、編集、削除を止める。
2. AuraDB が一時停止していれば、Aura のコンソールから再開する。
3. 戻したい時点のバックアップを選ぶ。

```bash
gcloud storage ls --recursive gs://<PROJECT_ID>-neo4j-backup/neo4j/
```

4. まず `verify` で実行して承認し、件数を確認する。`verify` でも
   Environment の承認が必要で、承認するまで開始しない。

```bash
gh workflow run restore-neo4j.yml --ref main \
  -f backup=neo4j/<ファイル名> -f target=verify
```

5. `target=production` で実行して承認する。本番にデータが残っている場合は
   `-f replace=true` も指定する。現在のデータを `neo4j/pre-restore/` に退避してから、
   全件を削除して復元する。
6. 件数を確認し、MCP の検索で内容を確かめる。誤った場合は、退避したファイルを
   同じ手順で復元する。

## 状況別の注意

- **インスタンスを作り直した場合:** 新しい接続情報を `terraform.tfvars`、
  Secret Manager の `ontology-neo4j-password`、GitHub の `NEO4J_URI` などに反映する。
  `terraform apply` とデプロイをしてから、`replace` なしで復元する。
- **現在のデータの退避に失敗する場合:** 復元は中止される。Aura のコンソールで
  スナップショットを取得してから、[手元で復元する](#手元で復元する)。

## 手元で復元する

ワークフローと違い、本番の前に一時的な Neo4j での確認は行われない。
先に手順4の `verify` を同じバックアップで実行し、成功を確認する。

1. バックアップを取得する。バケットの読み取り権限が必要である。
   ファイルには原文が含まれるため、リポジトリの外に置く。

```bash
gcloud storage cp gs://<PROJECT_ID>-neo4j-backup/neo4j/<ファイル名> /tmp/graph.jsonl.gz
```

2. `application/backend` で、接続先に本番を指定して復元する。環境変数は
   `.env` より優先される。パスワードの参照権限が必要である。

```bash
cd application/backend
export NEO4J_URI='<本番の接続 URI>'
export NEO4J_USERNAME='<ユーザー名>'
export NEO4J_DATABASE='<データベース名>'
export NEO4J_PASSWORD="$(gcloud secrets versions access latest \
  --secret ontology-neo4j-password --project <PROJECT_ID>)"
mise run restore -- /tmp/graph.jsonl.gz --replace
```

3. 終了後、環境変数と取得したファイルを削除する。

```bash
unset NEO4J_URI NEO4J_USERNAME NEO4J_DATABASE NEO4J_PASSWORD
rm /tmp/graph.jsonl.gz
```
