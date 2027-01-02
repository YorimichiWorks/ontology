# 書籍テキストのMarkdown変換

サイドバーの「Markdown変換」から `/markdown-conversion` を開く。UTF-8 の .txt を1冊選び、変換後に章構成、原文の行番号、警告、Markdownのソースを確認する。ダウンロード名は元の拡張子を .md に変えたもの。元ファイルには書き込まない。

## POST /api/v1/markdown-conversions

既存の Google ID トークンで認証する。multipart/form-data の `file` に5 MiB以下のファイルを1つ送る。UTF-8 BOMは読み込み時に取り除く。

| レスポンス項目 | 内容 |
| --- | --- |
| status | success または review_required |
| file_name / markdown | ダウンロード名と変換後の全文。採用できた章がなければ markdown は null |
| chapters | 採用した id、title、start_line、end_line。行番号は1始まりで両端を含む |
| warnings | 判定の保留、章番号の不整合、保存失敗などの理由 |
| archived | Cloud Storage への保存を確認できたか |
| candidate_count / llm_calls | 判定に渡した候補数とリトライを含む判定の試行回数 |

入力の拡張子・文字コードは400、容量超過は413、空ファイルや不正なフォームは422を返す。判定失敗は502、タイムアウトは504、原文保持の検証失敗は500を返し、保存しない。

## 変換とデータの扱い

1. backend が元の行を保持し、判定用に全半角と空白を正規化する。序章、数字や漢数字の章、Chapter、部、Part、年目（単独またはかぎ括弧の直前）、序論、あとがき、おわりに、終章、最終章を探す。先頭256文字内にあるページ進捗や【リフロー型】の直後も調べ、見出しの前の文字はそのまま残す。本文中の明らかな参照を除く。
2. Vertex AI の Gemini に章候補と前後の抜粋をまとめて送る。前2行100文字、候補100文字、後3行150文字を上限とする。抜粋が全有効行に及ぶ場合、20万行、200候補、抜粋5万文字のいずれかを超える場合は送信を見送る。
3. ID、行範囲、切り詰め、重複を検証する。採用した範囲を原文から結合し、見出しの文字と対象外の行が保存されていることを検証する。これは章判定の正しさを保証するものではない。
4. 要確認の章が残っても、確定した章があればその範囲だけを変換し、検証済みの全文を保存する。保存できなかった場合もダウンロード可能。再実行は再判定と新規保存を伴う。

## 実行環境

- 既存の `DOCUMENT_AI_PROJECT_ID` と Application Default Credentials を使用する。Vertex AI API と実行サービスアカウントの `aiplatform.endpoints.predict` 権限が必要。Terraform の environment に定義する。
- グローバルエンドポイントの `gemini-3.1-flash-lite` を既定とし、`MARKDOWN_VERTEX_MODEL` で変更できる。判定は通常1回、45秒以内で最大2回再試行する。
- 文字起こしと同じ `DOCUMENT_AI_ARCHIVE_BUCKET` の `transcripts/` に日時とSHA-256を使った名前で .md を新規保存する。ローカル開発でバケットが未設定の場合は警告を表示する。
- Phase 1では目次の専用解析、欠落章の再探索、Google Drive、一括処理、キャッシュは扱わない。

開発時の frontend は既定でモックを使い、1行の見出し候補などをブラウザ内で変換する。実際に接続するときは `VITE_API_MODE=real`、`VITE_AUTH_MODE=google`、`VITE_API_BASE_URL`、`VITE_GOOGLE_CLIENT_ID` を既存の認証環境に合わせて設定する。
