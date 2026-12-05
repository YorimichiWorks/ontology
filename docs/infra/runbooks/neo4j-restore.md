# Neo4j の復元手順

`Restore Neo4j` ワークフローで、バックアップからグラフを復元する。
バックアップの仕組み、初回設定、保持期間は
[infra/README.md](../../../infra/README.md#neo4j-のバックアップと復元) を参照する。

## 手順

1. 本番を復元する場合は、復元が終わるまで MCP からの追加と編集を止める。
2. AuraDB が一時停止していれば、Aura のコンソールから再開する。
3. 戻したい時点のバックアップを選ぶ。

```bash
gcloud storage ls --recursive gs://<PROJECT_ID>-neo4j-backup/neo4j/
```

4. まず `verify` で実行し、件数を確認する。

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
  スナップショットを取得してから、手元で `mise run restore -- <file> --replace` を実行する。
