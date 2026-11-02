# ontology

オントロジー関連アプリケーションのバックエンド（Python）プロジェクトです。

## ディレクトリ構成

```
application/
└── backend/
    ├── mise.toml          # ツール・タスク定義
    ├── pyproject.toml     # プロジェクト・Ruff設定
    ├── src/app/
    │   ├── main.py        # エントリーポイント
    │   ├── api/           # API層
    │   ├── core/          # 設定など共通基盤 (config.py)
    │   ├── domain/
    │   │   ├── entities/  # エンティティ
    │   │   └── usecases/  # ユースケース
    │   └── infrastructure/# 外部依存の実装
    └── tests/
        ├── unit/          # ユニットテスト
        └── integration/   # 結合テスト
```

ドメイン層を中心としたレイヤードアーキテクチャを採用しています。

## 必要環境

- [mise](https://mise.jdx.dev/)（Python 3.13 / uv / ruff を自動で用意します）

## セットアップ

```bash
cd application/backend
mise install
```

`.venv` は mise により自動作成され、`PYTHONPATH` は `src` に設定されます。

## 開発タスク

`application/backend` で実行します。

| コマンド | 内容 |
| --- | --- |
| `mise run lint` | Ruff による lint |
| `mise run lint:fix` | lint + 安全な自動修正 |
| `mise run format` | Ruff によるフォーマット |
| `mise run format:check` | フォーマットチェックのみ |
| `mise run check` | lint とフォーマットチェック（CI用） |

## コーディング規約

- 行長: 100 文字
- Ruff ルール: E, W, F, I, B, UP, SIM
- クォート: ダブルクォート
