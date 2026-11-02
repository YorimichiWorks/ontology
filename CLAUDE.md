# CLAUDE.md

オントロジー関連アプリケーションのバックエンド（Python 3.13）プロジェクト。

## アーキテクチャ

ドメイン層を中心としたレイヤードアーキテクチャ。コードは `application/backend/src/app/` 配下。

- `main.py`: エントリーポイント
- `api/`: API層
- `core/`: 設定など共通基盤（`config.py`）
- `domain/entities/`: エンティティ
- `domain/usecases/`: ユースケース
- `infrastructure/`: 外部依存の実装

テストは `application/backend/tests/` 配下（`unit/` ユニット、`integration/` 結合）。

## 環境・コマンド

ツール管理は [mise](https://mise.jdx.dev/)（Python 3.13 / uv / ruff）。コマンドは `application/backend` で実行する。`.venv` は mise が自動作成し、`PYTHONPATH` は `src` に設定される。

```bash
cd application/backend
mise install            # セットアップ
mise run lint           # Ruff lint
mise run lint:fix       # lint + 安全な自動修正
mise run format         # Ruff フォーマット
mise run format:check   # フォーマットチェックのみ
mise run check          # lint + フォーマットチェック（CI用）
```

## コーディング規約

- 行長: 100 文字
- Ruff ルール: E, W, F, I, B, UP, SIM
- クォート: ダブルクォート
- 設定は `application/backend/pyproject.toml` に集約
- 変更後は `mise run check` を通すこと
- 依存方向は外側（api / infrastructure）から内側（domain）へ。domain は外部に依存させない
