# 画像の文字起こし

本のスクリーンショットを Document AI で文字起こしし、連結・整形した
テキストまたは Markdown のファイルとして取り出す機能の設計。実装結果に合わせて
更新している。

## 目的

本のスクリーンショット(最大 1000 枚)を、Google Cloud の Document AI で
文字起こしする。結果をページ順に連結し、整形した UTF-8 のテキストファイル
(.txt)または Markdown ファイル(.md)として取り出せるようにする。

## 要件

| 項目 | 内容 |
| --- | --- |
| 入力 | 本のスクリーンショット。PNG、JPEG、WebP を想定する。スマホ固有の形式(HEIC)は対象外 |
| 枚数 | 1 回の作業で最大 1000 枚 |
| 書字方向 | 横書きと縦書き |
| 出力 | 連結して整形した UTF-8 のテキストまたは Markdown のファイル(利用者が選ぶ) |
| 連結順 | 利用者が画面上で決めた順序 |
| 整形 | ルールベース(LLM は使わない) |
| 位置情報 | 出力には不要。縦書きの読み順の確認で必要になる可能性がある([事前の検証](#事前の検証)) |
| 将来の拡張 | 入力するファイルの種類を増やせる構造にする。PDF は frontend がページごとの画像に変換して送る([frontend の説明](../frontend/transcription.md#pdf-の変換)) |
| 認証 | Google の ID トークン。許可メールの利用者のみ |
| データ所在 | Document AI は `us` ロケーションを使う |

### 受け入れた制約

- 処理中は、ブラウザを開いたままにする必要がある。サーバー側にジョブを
  持たないためである。
- 一時保存を有効にした場合のみ、認識済みの本文をブラウザの IndexedDB に保存する。リロードや切断のあとは、
  未処理の画像だけを再処理できる。ただし画像の再選択は必要である。
- 1000 枚の所要時間は、1 枚 2〜3 秒、並列 3 として 10〜15 分の見込み。
  実測で確認する。

### 対象外

backend での PDF の受け付け、スマホ形式の画像、座標やレイアウトの出力、LLM による整形、ルビ
(ふりがな)の除去、サーバー側での画像の保管。Document AI の応答の JSON と整形した本文は保存する
([認識結果の JSON の保存](#認識結果の-json-の保存)、[整形した本文の保存](#整形した本文の保存))。

## 全体構成

```mermaid
flowchart LR
    User[ブラウザ<br>順序つきの画像リスト<br>IndexedDB に結果を保持]
    subgraph GCP[GCP プロジェクト]
        FE[Cloud Run frontend]
        BE[Cloud Run backend<br>POST /api/v1/transcriptions<br>POST /api/v1/transcripts/format]
        DAI[Document AI<br>us ロケーション<br>processDocument]
        GCS[(Cloud Storage<br>認識結果の JSON と整形した本文)]
    end
    Google[Google 公開鍵<br>ID トークン検証]

    User -->|画面の取得| FE
    User -->|画像 1 枚 multipart<br>Bearer ID トークン<br>並列 3 本| BE
    BE -->|トークンの検証| Google
    BE -->|同期呼び出し| DAI
    BE -->|JSON の保存| GCS
    BE -->|本文| User
    User -->|全ページの本文| BE
    BE -->|整形した本文の保存| GCS
    BE -->|連結・整形した本文| User
    User -->|.txt か .md を Blob で保存| User
```

- backend は画像を保存しない。Document AI の応答の JSON(本文を含む)と整形した本文は
  Cloud Storage に保存する。処理中のジョブなど、サーバー側の状態は持たない。
- Cloud Run の設定(最大 1 インスタンス、同時 10 件、タイムアウト 60 秒、
  512 MiB)は変更しない。

## 実装方針

1. **REST の入口を新設する。** 現在の backend は MCP サーバーだけである。
   ID トークンの検証、CORS、パスごとの本文上限を先に整える。
2. **業務機能を `domain/transcription/` に作る。** Document AI は
   `TextRecognizer` ポート(`Protocol`)の裏に隠す。整形ルールは、
   入出力のない関数として `utils/` に置く。
3. **frontend は 1 枚ずつ送るキューを持つ。** 並列数は 3 に制限する。
   429 と一時的な失敗は、待ってから再試行する。結果は 1 枚ごとに
   一時保存が有効な場合に IndexedDB に保存する。
4. **infra は Document AI の API、プロセッサ、IAM を追加する。**
   GCS と Firestore のジョブ管理は使わない。
5. **着手の前に、縦書きの認識結果を実サンプルで検証する。**

## 事前の検証

縦書きの本が対象なので、実装前に実サンプル(横書き 10 枚、縦書き 10 枚程度)
で確認する。

| 確認項目 | 内容 | 結果によって変わること |
| --- | --- | --- |
| 縦書きの読み順 | `document.text` が右の列から左へ読む順になっているか | ならない場合は、ブロックや段落の座標から並べ替える処理が必要になる。`TextRecognizer` の返す値に座標を加える |
| 対応形式 | WebP を含めて、受け付ける形式 | 受け付ける MIME タイプの一覧 |
| 速度と上限 | 1 枚あたりの所要時間、1 分あたりのリクエスト数の上限 | 並列数、再試行の間隔 |
| プロセッサ | OCR プロセッサのバージョン、日本語のヒント設定 | 設定値 |
| 行頭の空白 | OCR が段落頭の字下げを残すか | 段落の判定 |

縦書きの読み順が崩れる場合は、この設計を修正して改めて承認を得る。

## API

共通: パスは `/api/v1/` から始める。認証は `Authorization: Bearer <ID トークン>`。
エラーの本文は `{ "message": "..." }` とする
([api-contract.md](../frontend/api-contract.md))。

### POST `/api/v1/transcriptions`

画像 1 枚を文字起こしする。

| 項目 | 内容 |
| --- | --- |
| リクエスト | `multipart/form-data`。フィールド `image` に画像 1 枚 |
| 成功 | 200 `{ "text": "認識した本文" }` |
| 本文の上限 | 画像 5 MiB。multipart の余白を含めて 6 MiB を上限とする |

| ステータス | 原因 |
| --- | --- |
| 401 | トークンなし、不正、期限切れ |
| 403 | メール未確認、利用権限なし |
| 413 | 画像が上限を超えた |
| 415 | PNG、JPEG、WebP 以外 |
| 422 | `image` がない、画像が空 |
| 429 | Document AI の上限、または backend の同時実行の上限。`Retry-After` を付ける |
| 502 | Document AI の失敗(タイムアウトを含む) |
| 503 | 公開鍵を取得できず、ID トークンを検証できない(`/transcripts/format` も同じ) |

### POST `/api/v1/transcripts/format`

ページ順の本文を連結し、整形する。

```json
// リクエスト
{ "pages": [ { "text": "…", "failed": false }, { "text": "", "failed": true } ], "format": "markdown" }
// レスポンス
{
  "text": "整形した全文",
  "failed_pages": [2]
}
```

- `pages` は利用者が決めた順序の配列である。`failed_pages` は 1 始まりの位置。
- `format` は `text` か `markdown`。省略時は `text`。ほかの値は 422。
  `text` の形式だけが変わる([出力形式](#出力形式))。
- 本文の上限は 16 MiB、ページ数は最大 1000。超える場合は 413 と 422 を返す。

## backend

### ファイル構成

| パス | 内容 |
| --- | --- |
| `domain/transcription/limits.py` | `MAX_PAGES = 1000`、`MAX_IMAGE_BYTES`、`SUPPORTED_MIME_TYPES` |
| `domain/transcription/errors.py` | `UnsupportedImageType`、`ImageTooLarge`、`EmptyImage`、`RecognitionFailed`、`RecognitionRateLimited`、`ArchiveFailed`、`TooManyPages` |
| `domain/transcription/entities/recognition_result.py` | `RecognitionResult(text, raw_json)`。認識した本文と、応答の JSON |
| `domain/transcription/entities/page_text.py` | `PageText(text, failed)`。「失敗したページの本文は空」を保証する |
| `domain/transcription/entities/transcript.py` | `Transcript`。ページ数の上限を守り、整形済みの本文と失敗ページの位置を持つ |
| `domain/transcription/entities/transcript_format.py` | `TranscriptFormat`(`text`、`markdown`) |
| `domain/transcription/ports/text_recognizer.py` | `TextRecognizer`(`Protocol`)。`async recognize(image: bytes, mime_type: str) -> RecognitionResult` |
| `domain/transcription/ports/recognition_archive.py` | `RecognitionArchive`(`Protocol`)。`async save(image_sha256: str, raw_json: bytes)` |
| `domain/transcription/ports/transcript_archive.py` | `TranscriptArchive`(`Protocol`)。`async save(text: str, output_format: TranscriptFormat)` |
| `domain/transcription/use_cases/transcribe_image.py` | `TranscribeImage.execute(image, mime_type)`。形式、サイズ、空かどうかを検証し、認識して本文を返す。保存先があれば JSON を保存する |
| `domain/transcription/use_cases/format_transcript.py` | `FormatTranscript.execute(pages, output_format)`。連結して整形し、保存先があれば本文を保存する |
| `domain/transcription/utils/format_text.py` | 整形の各ルール。入出力のない関数 |
| `infrastructure/document_ai_recognizer.py` | `DocumentAiRecognizer`。非同期クライアントでの呼び出しと、エラーの変換 |
| `infrastructure/gcs_recognition_archive.py` | `GcsRecognitionArchive`。JSON の Cloud Storage への保存 |
| `infrastructure/gcs_transcript_archive.py` | `GcsTranscriptArchive`。整形した本文の Cloud Storage への保存 |
| `infrastructure/google_id_token_verifier.py` | `GoogleIdTokenVerifier`。Google の公開鍵の取得とキャッシュ、Google SDK による ID トークンの検証 |
| `presentation/http/auth.py` | Bearer ヘッダーの解析と、許可メールの判定。検証処理は `IdTokenVerifier` として受け取る |
| `presentation/http/transcription.py` | 2 つのルート。入力の変換と、エラーの HTTP ステータスへの変換 |
| `presentation/mcp/body_limit.py` | パスごとの本文上限を追加 |
| `core/config.py`、`core/container.py` | 設定の追加と、`TranscribeImage`、`FormatTranscript` の組み立て |
| `main.py` | REST ルートと CORS の登録 |

入力するファイルの種類の拡張は、`TextRecognizer` が MIME タイプを受け取る
形で備える。backend で PDF を受け付ける場合は infrastructure 側の処理を足す。抽象クラスは、
実際に必要になった時点で追加する。

### 設定(環境変数)

| 名前 | 既定値 | 内容 |
| --- | --- | --- |
| `DOCUMENT_AI_PROJECT_ID` | なし | プロジェクト ID |
| `DOCUMENT_AI_LOCATION` | `us` | ロケーション |
| `DOCUMENT_AI_PROCESSOR_ID` | なし | プロセッサ ID |
| `DOCUMENT_AI_TIMEOUT_SECONDS` | 30 | 1 回の呼び出しの上限。Cloud Run の 60 秒より短くする |
| `DOCUMENT_AI_MAX_CONCURRENCY` | 8 | backend 全体の同時呼び出し数。超えたら 429 |
| `DOCUMENT_AI_ARCHIVE_BUCKET` | なし | 認識結果の JSON と整形した本文を保存するバケット。未設定か空なら保存しない |
| `FRONTEND_ORIGIN` | なし | CORS で許可するオリジン |
| `ID_TOKEN_AUDIENCE` | なし | ID トークンの `aud`(frontend の Google クライアント ID) |
| `TRANSCRIPTION_MAX_BODY_BYTES` | 6 MiB | 画像のアップロード |
| `TRANSCRIPT_FORMAT_MAX_BODY_BYTES` | 16 MiB | 整形 |

必須の設定が欠けている場合は起動しない(`build_auth` と同じ方針)。

### 実装上の要点

- **ID トークンの検証:** `google-auth` の `verify_oauth2_token` を使う。
  `aud`、有効期限、`email_verified` を確認し、メールを `AUTH_ALLOWED_EMAILS`
  と大文字小文字を区別せず照合する。MCP 側と同じ許可リストを使う。
- **ルートの登録:** FastMCP の `custom_route` で登録する想定。ただし、
  FastMCP の認証が掛かるか、ミドルウェアの順序がどうなるかは実装時に確認する。
  CORS のプリフライト(OPTIONS)は認証の前に処理する。
- **本文の上限:** `BodyLimitMiddleware` は MCP とそれ以外の 2 段階のみ。
  2 つの REST パスを個別の上限で扱えるようにする。`Content-Length` がない場合に、
  読み込み途中で打ち切る実装かどうかも確認する。
- **Document AI の呼び出し:** `RawDocument(content, mime_type)` を渡し、
  OCR の言語ヒントは `ja` を指定する。自動再試行は無効にし、再試行は
  frontend に任せる。
- **エラーの変換:** infrastructure が、Document AI の `ResourceExhausted` を
  `RecognitionRateLimited` に、その他の例外を `RecognitionFailed` に変換する。
  HTTP への変換は presentation で行う。
- **ログ:** 画像と本文は出力しない。MIME タイプ、バイト数、所要時間、
  結果の文字数、エラーの種類のみを記録する。
- **依存の追加:** `google-cloud-documentai`、`google-cloud-storage`、`google-auth`、
  `python-multipart`。

### 認識結果の JSON の保存

認識に成功したら、応答を返す前に、Document AI の `Document` を JSON にして
Cloud Storage に保存する。Cloud Run はリクエストの処理中しか CPU を割り当てないため、
応答後には回さない。API の形は変えない。

| 項目 | 内容 |
| --- | --- |
| オブジェクト名 | `document-ai/<画像の SHA-256>.json` |
| 内容 | `Document` の JSON(本文、座標、信頼度など)。UTF-8 で、日本語はエスケープしない。ページ画像と入力の画像は除く |
| 同じ画像 | オブジェクトがない場合だけ作成する。最初に保存した JSON が残る |
| 失敗したとき | 文字起こしは成功にする。警告ログ(`recognition_archive_failed`、JSON 化の失敗は `recognition_json_failed`)だけを残す |
| 待ち時間の上限 | 10 秒 |
| 保存期間 | 自動削除しない |

- ファイル名からは、本やページは分からない。探す場合は、送った画像と同じファイルの
  SHA-256 を計算する。
- Document AI のプロセッサのバージョンが変わっても、保存済みの JSON は更新しない。
  同じ画像を再び送ると、認識の料金はかかる。

### 整形した本文の保存

`/format` の応答を返す前に、応答の `text` を同じバケットに UTF-8 のファイルとして
保存する。API の形は変えない。

| 項目 | 内容 |
| --- | --- |
| オブジェクト名 | `transcripts/<UTC 日時>-<本文の SHA-256>.txt` か `.md` |
| 内容 | 応答の `text` と同じ本文。`Content-Type` に `charset=utf-8` を付ける |
| 保存の単位 | 呼び出すたびに 1 件。同じ本文でも別のオブジェクトになる |
| 失敗したとき | 整形は成功にする。警告ログ(`transcript_archive_failed`)だけを残し、本文は出さない |
| 待ち時間の上限 | 10 秒 |
| 保存期間 | 自動削除しない |

- 利用者の情報は記録しないため、誰が保存したかは分からない。
- ローカルでは、初回の Cloud Storage クライアントの作成に 10 秒以上かかり、
  最初の保存で警告が出ることがある(保存自体は裏で続く)。

## 整形ルール

`utils/format_text.py` に置く。ページごとの本文を入力とし、次の順に適用する。
各ルールは別々の関数にして、単体でテストする。

1. **正規化:** 改行を `\n` にそろえる。制御文字と行末の空白を除く。全角の
   英数字は半角に、半角カタカナは全角にそろえる(句読点や記号は変えない)。
2. **ページ番号の除去:** ページの先頭または末尾の行が、数字、漢数字、
   `- 12 -` の形だけなら除く。
3. **ヘッダーとフッターの除去:** 各ページの先頭 2 行と末尾 2 行のうち、
   数字を伏せ字にして同じ文字列になる行が、全ページの 30% 以上かつ
   3 ページ以上に現れるなら、すべて除く。
4. **段落内の行の連結:** 行末で折り返された行をつなぐ。
   - 日本語どうしは、空白を入れずにつなぐ。
   - 英数字どうしは、空白 1 つを入れてつなぐ。
   - 英単語のハイフンで終わる行は、ハイフンを除いてつなぐ。
5. **段落の判定:** 前の行が文末の記号(`。！？」』）`)で終わり、かつ次の
   いずれかの場合は、段落を分ける。
   - 前の行が、そのページの行の長さの中央値の 80% 未満である(段落の最終行は短い)。
   - 次の行が `「` で始まり、前の行が `」` で終わる(会話文)。
   - 次の行が全角空白で始まる(字下げが残っている場合のみ)。
6. **ページをまたぐ段落:** 前のページの最後の段落が文末の記号で終わっておらず、
   見出しでもない場合は、次のページの最初の段落とつなぐ。
7. **失敗ページ:** `[p.N 認識失敗]` を独立した段落として入れる。前後の段落とは
   つながない。
8. **空行:** 段落の間は空行 1 つにする。先頭と末尾の空行は除く。

### 出力形式

ルールを適用した段落の一覧から、次の 2 つの形式を作る。

- **`text`:** 段落を空行で区切る。
- **`markdown`:** `text` と同じ区切りで、見出しの段落に `## ` を付ける。認識失敗の印には付けない。
  本文と見出しの `` \ ` * _ [ ] < > & ~ `` は `\` でエスケープする。本文の行頭の `#` `+` `-` と
  番号つきリストの形(`1.`、`1)`)、見出しの末尾の ` #` と、`#` だけの見出しもエスケープする。
  表と箇条書きは再現しない。

縦書きと横書きで、同じルールを使う。縦書きの読み順が正しいことが前提である。
字下げは OCR が残さない可能性が高いので、段落の判定は「文末の記号と短い行」を
主にする。

既知の限界: ルビ(ふりがな)、脚注、図やキャプションは区別できない。
ルビは本文に混ざる可能性がある。

## frontend

`features/transcription/` に作る。

| 内容 | 仕様 |
| --- | --- |
| 画像の選択 | 選択とドラッグ&ドロップ。PNG、JPEG、WebP のみ。5 MiB を超えるものは、一覧で理由を示して除外する |
| 並び順 | 初期はファイル名の自然順(数字を数として扱う)。上へ、下へのボタンで並べ替える |
| 一覧の表示 | 1000 件を一度に描画しない。仮想スクロールにする。ライブラリは既存の依存を見て決める |
| サムネイル | `URL.createObjectURL`。表示しなくなったら `revokeObjectURL` する |
| 送信キュー | 並列 3。画像ごとに、待機、処理中、成功、失敗の状態を持つ |
| 再試行 | 429、502、ネットワーク断は、指数バックオフで最大 3 回。`Retry-After` があれば従う。429 以外の 4xx は再試行しない |
| 保存 | ブラウザ保存は初期状態でオフ。有効時はセッション固有の識別子と画像の SHA-256 をキーに最長 1 時間保存し、ログアウト時に削除する |
| 再開 | 一時保存が有効な同じセッションで同じ画像を選び直すと、保存済みの結果を再利用し、未処理の分だけ送る |
| 完了後 | frontend で保存先と名前を選択後、全ページの本文と選んだ形式を `/format` に送る。結果を PC に保存する。[非対応ブラウザでの動作](../frontend/transcription.md#画面の流れ)も参照 |
| 失敗の扱い | 失敗した画像だけを再試行できる。失敗が残ったまま保存する場合は、失敗の印を入れることを確認する |
| 注意の表示 | 処理中にタブを閉じないよう案内する。`beforeunload` で確認を出す |
| 401 | 既存の `onUnauthorized` に従い、ログイン画面へ戻す |

そのほかの変更:

- `http-client.ts` に `postForm`(multipart)を追加する。現在は JSON 前提である。
- `nginx.conf.template` の CSP の `img-src` に `blob:` を追加する。
- `src/api/mocks/handlers.ts` に、2 つのエンドポイントのモックを追加する。
- `nav-items.ts` に、文字起こしの画面を追加する。

## infra(Terraform)

| 内容 | 仕様 |
| --- | --- |
| モジュール | `infra/gcp/modules/document_ai/` を追加する |
| API | `documentai.googleapis.com` を有効化する |
| プロセッサ | `google_document_ai_processor`。種類は OCR、ロケーションは `us` |
| IAM | backend のサービスアカウントに `roles/documentai.apiUser` |
| Cloud Run | backend に環境変数 `DOCUMENT_AI_*`、`FRONTEND_ORIGIN`、`ID_TOKEN_AUDIENCE` を追加する |
| 変更しないもの | タイムアウト、メモリ、インスタンス数 |

プロセッサの種類とバージョンは、事前の検証の結果で確定する。

## セキュリティと運用

- 認証は、ID トークンの検証と許可メールの照合の 2 段階である。
- 費用は 1000 ページあたり約 1.5 USD の見込み(実装前に公式で確認する)。
  許可メールの利用者のみで、インスタンスは 1 つに固定しているため、暴走の
  リスクは小さい。予算アラートの設定を推奨する。
- 画像は保存しない。本文を含む認識結果の JSON は、非公開のバケットに保存する。
  backend には作成の権限だけを与える。画像、本文、JSON はログに出さない。
- 同時実行の上限(`DOCUMENT_AI_MAX_CONCURRENCY`)は、他の利用者や MCP の
  処理を圧迫しないためのものである。

## テスト

| 対象 | 内容 |
| --- | --- |
| 整形ルール(単体) | ルールごとに、横書きと縦書きの実サンプルから作った入力と期待値。ページ番号、ヘッダー、段落、会話文、ページまたぎ、失敗ページ、空入力 |
| エンティティ(単体) | `PageText` の「失敗なら本文は空」、`Transcript` のページ数の上限 |
| `TranscribeImage`(単体) | 偽の `TextRecognizer` で、形式違反、サイズ超過、空、成功、認識失敗、JSON の保存の成功と失敗 |
| 整形した本文の保存(単体) | 偽のクライアントと偽の保存先で、オブジェクト名、UTF-8 と `Content-Type`、保存の失敗、未設定 |
| JSON の保存(単体) | 偽のクライアントで、オブジェクト名、作成の条件、保存済みの扱い、エラーの変換。ページ画像の除去 |
| 認証(単体) | 期限切れ、`aud` の違い、許可外のメール、`email_verified` が false |
| presentation | multipart の変換、エラーの HTTP ステータス、`Retry-After`、本文の上限、CORS のプリフライト |
| infrastructure(結合) | 実際の Document AI を呼ぶテスト 1 本(手動実行)。実行しない場合は、その旨を報告する |
| frontend | キュー(並列数、再試行、再開)、並べ替え、失敗の扱いを MSW のモックで確認する |

## 進め方

CLAUDE.md の運用に従い、`main` を pull してから、1 PR 1 目的でブランチを切る。

| 順 | ブランチ | 内容 |
| --- | --- | --- |
| 0 | (コード変更なし) | 事前の検証 |
| 1 | `feat/add-rest-foundation` | ID トークン検証、CORS、パスごとの本文上限 |
| 2 | `feat/add-document-ai-infra` | Terraform(API、プロセッサ、IAM、環境変数) |
| 3 | `feat/add-transcription-api` | `TextRecognizer`、`TranscribeImage`、`POST /transcriptions` |
| 4 | `feat/add-text-formatting` | 整形ルールと `POST /transcripts/format` |
| 5 | `feat/add-transcription-ui` | frontend の画面、キュー、IndexedDB、CSP |

各 PR で、次の文書を更新する。

- この文書(実装結果に合わせる)
- `docs/application/frontend/transcription.md`(新規)
- `docs/application/frontend/api-contract.md`(エンドポイントの表)
- `docs/infra/architecture.md`(構成図と構成要素)
- `docs/infra/access-control.md`(IAM)
- `docs/README.md`(目次)

## 実装状況

| 順 | 状況 | 実装結果との差分 |
| --- | --- | --- |
| 1 | 実装済み | 下記 |
| 2 | 実装済み | 下記 |
| 3 | 実装済み | 下記 |
| 4 | 実装済み | 下記 |
| 5 | 実装済み | 下記 |

順 1(REST の基盤)の実装結果:

- `presentation/http/auth.py` の `IdTokenAuthenticator.authenticate(authorization)` が、
  検証済みのメールを返す。失敗は `Unauthorized`。検証処理(`IdTokenVerifier`)は
  コンストラクタで受け取る。同期処理のため `asyncio.to_thread` で呼ぶ。
- `infrastructure/google_id_token_verifier.py` の `GoogleIdTokenVerifier` が、
  公開鍵を取得して 1 時間キャッシュし、Google SDK で検証する。不正なトークンは
  `InvalidIdToken`(`presentation/http/auth.py` で定義)にし、認証側が `Unauthorized` に変換する。
  `core/` での組み立ては、認証を使うルートの追加時に行う。
- `BodyLimitMiddleware` は、パスと上限の対応表と既定の上限を受け取る形にした。
  パスの定数は `presentation/http/paths.py` に置く。
- CORS は `FRONTEND_ORIGIN` が設定されている場合に、最も外側で有効にする。
- 必須設定(`ID_TOKEN_AUDIENCE` など)の起動時の検査は、ルートを登録する順 3 で行う。
  順 1 では呼び出し元がなく、検査を入れると、infra(順 2)の前に起動できなくなるため。
- 依存に `google-auth[requests]` を追加した。`python-multipart` は順 3 で追加する。

順 2(infra)の実装結果:

- `modules/document_ai/` に、OCR プロセッサ(`OCR_PROCESSOR`、`us`)と
  `roles/documentai.apiUser` を置いた。ロケーションはルートの変数 `document_ai_location`(既定 `us`)。
- プロセッサのバージョンは固定していない(既定のバージョンを使う)。
  事前の検証で必要になれば、改めて決める。
- backend に `DOCUMENT_AI_PROJECT_ID`、`DOCUMENT_AI_LOCATION`、`DOCUMENT_AI_PROCESSOR_ID`、
  `FRONTEND_ORIGIN`、`ID_TOKEN_AUDIENCE` を追加した。`ID_TOKEN_AUDIENCE` は
  `google_client_id` と同じ値で、frontend の `VITE_GOOGLE_CLIENT_ID` と同じ値にする前提である。
- `documentai.googleapis.com` を有効化した。Cloud Run の設定は変えていない。
- `terraform fmt` と `terraform validate` は通した。`plan` と `apply` は未実施。

順 3(`POST /transcriptions`)の実装結果:

- 設計どおりのファイル構成で実装した。`errors.py` には、順 3 で使う 5 つだけを置いた。
  `TooManyPages` と `MAX_PAGES` は順 4 で追加する。
- `TranscribeImage` は、MIME タイプ(大文字小文字とパラメータを除いて比較)、空、
  サイズの順に検証する。`execute` は `async`。
- 同時実行の上限は `DocumentAiRecognizer` が持つ。上限に達したら待たせず
  `RecognitionRateLimited` を送出し、429 になる。`Retry-After` は 10 秒の固定値。
- ルートは `custom_route` で登録した。FastMCP の OAuth は `custom_route` に掛からないため、
  ルートの先頭で `IdTokenAuthenticator` を呼ぶ。OAuth が有効なアプリでも、MCP のトークンなしで
  ID トークンだけで呼べることをテストで確認した。CORS と本文の上限(6 MiB)も、このルートに掛かる。
- multipart は `request.form(max_files=1, max_fields=1)` で読む。`image` がファイルでない、
  形式が不正、multipart でない場合は 422。
- 起動時に、`DOCUMENT_AI_PROJECT_ID`、`DOCUMENT_AI_PROCESSOR_ID`、`ID_TOKEN_AUDIENCE`、
  `FRONTEND_ORIGIN`、`AUTH_ALLOWED_EMAILS` が欠けていれば `ValueError` で起動しない。
  ローカルで起動する場合も、これらの設定が必要になる。
- `TextRecognizer` は本文の文字列だけを返す。座標は、縦書きの検証の結果で必要になった場合に足す。
- 実際の Document AI を呼ぶテストは `tests/integration/test_document_ai_recognizer.py`。
  `DOCUMENT_AI_TEST_IMAGE` などが未設定ならスキップする。**手動実行は未実施**。
- 依存に `google-cloud-documentai` と `python-multipart` を追加した。

順 4(整形と `POST /transcripts/format`)の実装結果:

- 設計どおりのファイル構成で実装した。`Transcript.from_pages(pages)` がページ数の上限を守り、
  整形済みの本文と失敗ページの位置を作る。`format_transcript` はそれを呼ぶ薄い関数である。
- ルートは JSON を pydantic で検証する。形式の誤り、`pages` が 1000 を超える、
  失敗したページに本文がある場合は 422(入力の内容はエラーに含めない)。本文が 16 MiB を超える場合は
  ミドルウェアが 413 を返す。整形は CPU を使うため `asyncio.to_thread` で実行する。
- 整形ルールは、設計の 8 つに対して、次の判断を加えた。いずれも実サンプルでの確認が必要である。
  - **見出しの判定(ルール 4〜6 に必要):** 文が終わっておらず(文末の記号、読点、コロンなどで終わらない)、
    ページの行の長さの中央値の 50% 未満の行を見出しとする。見出しは前後と分けて 1 つの段落にし、
    ページをまたぐ連結の対象にしない。設計は「見出しでもない場合」と書くだけで、基準を定めていなかった。
  - **文末の記号:** 設計の `。！？」』）` に、英文用の `. ! ?`(半角)を加えた。
  - 空のページ(失敗ではない)は飛ばし、前後のページの連結を妨げない。
  - 段落の先頭の全角空白(字下げ)は、出力から除く。
  - 出力は末尾に改行を付けない。
  - 正規化は、制御文字(改行以外)と幅のない書式文字(ゼロ幅スペース、BOM など)を除く。
    半角カナは、濁点と半濁点を直前の文字と合わせて変換する。
  - ページ番号の記号に、全角のマイナス(`－`)も含める。
  - ヘッダーとフッターの判定は、数字だけが違う行を同じとして数える。そのため、
    数字以外が同じで 3 ページ以上かつ 30% 以上に現れる先頭・末尾の行は、本文でも除かれる。
    4 行以下のページは全行が対象になる。
- 性能は、1000 ページ・合計 150 万文字で約 0.6 秒だった。上限を
  8 MiB から 16 MiB に上げた際の手元の計測では、16 MiB の本文の解析と整形は約 2〜4 秒で、
  Cloud Run のタイムアウト(60 秒)に収まる。ピークメモリ(プロセス全体)は、日本語の文章で
  約 170 MiB、記号や短い行ばかりの極端な入力で約 280 MiB だった。アプリ全体の読み込みや
  同時実行は含まないため、極端な入力が 2 件重なると 512 MiB に近づく可能性がある。
- 整形ルールのテストは、実サンプルではなく、ルールごとに作った入力と期待値である。
  設計は「実サンプルから作った入力」としていたため、**事前の検証のあとに差し替える**必要がある。

順 5(frontend)の実装結果は [frontend/transcription.md](../frontend/transcription.md) にまとめた。
設計との差分は次のとおり。

- 仮想スクロールは、既存の依存にライブラリがないため、固定の行の高さで自前実装した(依存は増やしていない)。
- 保存済みの結果を消す「ブラウザに保存した結果を削除」ボタンを足した(設計になかった)。
- 一覧のクリアと、処理の中止を足した。
- 500 は再試行しない(設計の「429、502、ネットワーク断」のとおり)。
- テストの依存に `fake-indexeddb` を追加した。
- ブラウザでの動作確認と、実際の backend との結合は**未実施**。

## 未確定事項

| 項目 | 確認の方法 |
| --- | --- |
| 縦書きの読み順と、行頭の空白の扱い | 事前の検証 |
| 受け付ける画像形式、1 分あたりの上限、1000 ページあたりの料金 | 公式ドキュメント |
| `custom_route` に認証とミドルウェアがどう掛かるか | 順 3 で確認済み(上記)。ミドルウェア(CORS、本文の上限)は、ルートがない状態でも `http_app(middleware=...)` で効くことをテストで確認済み。認証は `custom_route` に掛からない前提で、ルート内で `IdTokenAuthenticator` を呼ぶ |
| frontend の Google クライアント ID と、MCP 側の `GOOGLE_CLIENT_ID` が同じかどうか | デプロイの手順は同じ Secrets を使う前提。実環境の値は未確認 |
| 仮想スクロールのライブラリ | 既存の依存の確認 |
| frontend の Google クライアント ID と、MCP 側の `GOOGLE_CLIENT_ID` が同じかどうか | `auth.md` と設定の確認 |
| 仮想スクロールのライブラリ | 既存の依存になく、自前で実装した(確定) |
