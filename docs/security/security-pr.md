# CI のセキュリティ診断

`.github/workflows/ci.yml` の `security` Job が `security-pr.yml` を呼び出す。
PR の作成・追加 push・再オープン、main への push、デプロイ前に同じ診断を行う。
同じ PR の古い診断のみキャンセルする。手動実行は Actions → security-pr →
Run workflow で対象ブランチを選ぶ。デフォルトブランチへの導入が必要。

フロントエンドのデプロイでは、配信する SHA を `ref` に渡す。
診断スクリプト、Semgrep・Gitleaks の設定、例外と判定処理は呼び出し元の
main のものを使用する。検査対象に診断スクリプトがない場合も実行できる。
`ref` が空なら起動元のコミットを検査する。診断失敗時はデプロイも停止する。

## 導入

1. Actions の利用を許可し、導入 PR で 5 つの scan、`env-files`、`security-gate` が
   実行されることを確認する。外部 Action の SHA と配布元、Gitleaks の SHA256、
   ツールの版、ルールの変更をレビューする。実行権限は contents の読み取りだけ。
   本番データ、アプリの認証情報、DB、LLM は不要。公開の npm、PyPI、OSV に
   パッケージ名・バージョンや脆弱性 ID を照会する。
2. Settings → Rules → Rulesets で main の既存ルール（確認時 ID
   `26375964`）の必須チェック security、lint、test、image、terraform を維持する。
   CI の `security-status` Job が呼び出し結果を既存のチェック名 `security` で返す。
   診断が失敗・キャンセル・スキップされた場合は成功にしない。
   旧ワークフローの単独の `security-gate` を別途必須化していた場合は、
   PR で `security` の動作を確認してから古い必須項目を外す。
3. レビュー責任者を決め、書き込み権限を持つ実在のチームで下記の例を置き換えて
   `.github/CODEOWNERS` に追加する。Require review from Code Owners と
   新しい push で古い承認を取り消す設定を有効にする。導入時点の承認必須人数は 0。
   これらの設定前は PR 自身による診断コードの変更を防げない。
4. 検証用 PR で一時的に scan の一つを失敗させ、Summary が FAIL になり、
   マージできないことを確認する。変更を戻し、新しい実行で PASS と
   Artifacts のダウンロードを確認する。実行時間と課金対象分数も確認する。

```text
/.github/ @YorimichiWorks/TEAM
/.security/ @YorimichiWorks/TEAM
/scripts/security/ @YorimichiWorks/TEAM
/.pre-commit-config.yaml @YorimichiWorks/TEAM
/.semgrepignore @YorimichiWorks/TEAM
/.gitleaksignore @YorimichiWorks/TEAM
/application/frontend/.npmrc @YorimichiWorks/TEAM
```

## 判定と調査

`env-files` は Git で追跡中の `.env` と `.env.*` を全階層で禁止する。
`.env.example` と `.env.sample` は許可する。結果はゲートの Summary に表示する。

5 つの診断は並列で既存の問題も検査する。通常 5 分以内を目標とし、
診断は各 10 分、集約は 3 分で打ち切る。Gitleaks だけ全履歴を取得する。
アプリ依存のインストールと PR 間でのキャッシュ共有は行わない。

|診断|対象と分類|
|---|---|
|Semgrep CE|application の Python、TS/TSX、JS。固定のローカルルールで動的実行、危険なデシリアライズ、TLS 検証無効化、HTML 挿入を検査。ERROR は High、WARNING は Medium、INFO は Info|
|Gitleaks CLI|Git 履歴に既定ルールを適用。検出は Secret。PR ごとに 1 回実行|
|npm audit|frontend の package-lock.json（開発依存含む）。moderate を Medium に変換|
|pip-audit|backend の uv.lock の整合性を確認し、開発・推移依存も含む全 PyPI 固定版を照会。OSV の database_specific.severity がない場合は Unknown|
|Bandit|backend/src の Python。issue_severity を使用|

Critical / High / Secret / Unknown は拒否、Medium は警告、Low / Info は許可。
scan の成功はレポート生成成功を指す。最終判定は security-gate の Summary を見る。
異常終了、未実行、結果欠落、破損、例外設定の不備は拒否する。
実行をキャンセルした場合は最新の完了結果を確認する。
API・MCP の認可やデータ分離などの専用テストは次フェーズ。

Artifacts の `security-ツール名` 内の report.json を 7 日間保存する。
ルール ID、位置または依存名と範囲、重要度、照合用ハッシュのみ記録し、
ソース本文、秘密値、診断の生出力は保存しない。機密が混入したら失効・再発行を優先する。
レポートがないときはツールの導入、通信、ロックファイル、ルール構文を確認し、
全 Job を再実行する。

## 例外の申請

原則は修正する。誤検知などは `.security/exceptions.json` の配列に次の形式で
1 件ずつ追加する。fingerprint は report.json からコピーする。例示値は使用しない。

```json
{
  "tool": "bandit",
  "fingerprint": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "reason": "誤検知の根拠と追跡 Issue",
  "approved_by": "reviewer-login",
  "expires_at": "2027-01-31"
}
```

承認者が根拠と期限を確認し、別 PR で先に承認・マージする。対象 PR は
ベースブランチを取り込んで再実行する。PR とベースの両方で完全一致する項目だけを
適用する。手動実行は選択した ref の設定を使う。承認者名の真正性はレビューで確認する。
期限は UTC 当日まで有効。期限切れ・重複はゲートが失敗するため削除する。
既に main にある問題が例外追加自体を止める場合は修正を優先する。
例外は個別の検出にのみ適用する。`env-files` の失敗は例外にできない。

### Gitleaks の除外

`.security/gitleaks.toml` では、`application/frontend/chrome-extension/manifest.json` の
`"key"` だけからなる行を除外する。この値は拡張機能の ID を固定するための RSA 公開鍵で、
秘密情報ではないが `generic-api-key` として検出される。`exceptions.json` の
fingerprint はコミット SHA を含み、squash マージで変わるため、設定側で除外する。

## ローカル検証

リポジトリ直下で Python 3.12、uv、Node.js/npm とワークフロー記載の版の
各 CLI を使用する。Python ツールは個別の仮想環境にインストールできる。
Gitleaks はコミット済みの履歴を検査する。

```bash
set -eu
python3 -m unittest discover -s scripts/security
out=$(mktemp -d)
for tool in semgrep gitleaks npm-audit pip-audit bandit; do
  mkdir "$out/security-$tool"
  python3 scripts/security/scan.py "$tool" "$out/security-$tool/report.json"
done
GITHUB_STEP_SUMMARY="$out/summary.md" python3 scripts/security/gate.py "$out" success || {
  cat "$out/summary.md"
  exit 1
}
cat "$out/summary.md"
```
