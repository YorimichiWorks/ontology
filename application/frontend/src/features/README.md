# features

機能(検索、一覧、編集など)ごとにディレクトリを作る。具体的な機能が決まった時点で
`features/<機能>/` を追加する。構成と依存ルールは
[docs/application/frontend/overview.md](../../../../docs/application/frontend/overview.md)
を参照。

```
features/<機能>/
├── components/  # その機能専用の画面部品
├── hooks/       # データ取得・状態管理
├── api/         # その機能が使う API 呼び出し(useApiClient を使う)
├── pages/       # ルートに対応する画面
├── types.ts
└── index.ts     # app/ に公開するものだけを export する
```
