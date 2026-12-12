# 文字起こし(frontend)

本のスクリーンショットを選び、backend の REST API で 1 枚ずつ文字起こしし、
ページ順に連結・整形したテキストファイルとして保存する画面。
API と整形ルールは [backend/transcription.md](../backend/transcription.md) を参照する。

- 画面: `/transcription`(サイドバーの「文字起こし」)
- ソース: `src/features/transcription/`

## 画面の流れ

1. 画像を選ぶ(ファイル選択、またはドラッグ&ドロップ)。一覧にファイル名の自然順で並ぶ。
2. 必要なら、行の「上へ」「下へ」ボタンで順序を直す。この順序が連結の順序になる。
3. 「文字起こしを開始」で、待機中の画像を処理する。
4. 完了したら「テキストを保存」で、`transcript-<日付>.txt` が保存される。

## 仕様

| 内容 | 仕様 |
| --- | --- |
| 受け付ける画像 | PNG、JPEG、WebP。5 MiB を超えるもの、空のもの、同じファイル(名前・サイズ・更新日時が同じ)、1000 枚を超える分は、理由を示して除外する。種類は `File.type` で判定し、拡張子では判定しない |
| 並び順 | 追加時はファイル名の自然順(数字を数として比べる)。あとから追加した分は、一覧の末尾に自然順で足す |
| 一覧の描画 | 固定の行の高さ(64px)で、見えている範囲と前後 6 行だけを描画する。ライブラリは使わない(既存の依存になく、固定高さで足りるため) |
| サムネイル | 行が表示されている間だけ `URL.createObjectURL` で作り、表示しなくなったら `revokeObjectURL` する |
| 送信 | 1 枚ずつ `POST /api/v1/transcriptions`(multipart)。並列 3 |
| 再試行 | 429、502、通信の失敗を、最大 3 回。待ち時間は 2、4、8 秒の指数バックオフで、`Retry-After`(秒)があればそれに従う。どちらも 60 秒が上限。ほかの 4xx と 500 は再試行しない |
| 状態 | 画像ごとに、待機中、処理中、完了、失敗。失敗は理由を一覧に出す |
| 失敗した画像 | 「失敗した画像を再試行」で、失敗した画像だけを送り直す |
| 中止 | 新しい画像を始めない。処理中の画像は完了を待つ |
| 保存 | 全ページを一覧の順序で `POST /api/v1/transcripts/format` に送り、返った本文を UTF-8 の `.txt`(BOM なし)にして保存させる |
| 未完了のまま保存 | 完了していない画像(失敗、未処理)があれば、確認を出す。承諾すると、その位置を失敗のページとして送り、整形結果に `[p.N 認識失敗]` が入る |
| 処理中の注意 | 閉じないよう案内を表示し、`beforeunload` で確認を出す。処理中だけ有効 |
| 401 | `onUnauthorized`(既存)でログイン画面へ戻る。キューは、残りの画像を送らずに止まる。その画像は待機中に戻す |

## 結果の保存と再開

- 認識に成功した画像ごとに、本文を IndexedDB(データベース `ontology-transcription`、ストア `results`)に保存する。
  キーは `ファイル名|サイズ|更新日時`。
- リロードや切断のあとは、同じ画像を選び直すと、保存済みの本文を再利用して「完了」で並べ、
  未処理の画像だけを送る。画像そのものは保存しないので、再選択は必要である。
- 保存済みの結果は自動では消えない。「ブラウザに保存した結果を削除」で消す。共用の端末では、
  使い終わったら削除する。
- IndexedDB が使えない(容量、プライベートモードなど)場合は、処理は続け、「ブラウザへの保存に
  失敗しました」と表示する。この場合、リロードすると結果は失われる。

## 構成

```
features/transcription/
├── api/transcription-api.ts      # 2 つのエンドポイントの呼び出し
├── hooks/use-transcription.ts    # 一覧、キュー、再試行、保存の状態
├── hooks/use-virtual-window.ts   # 一覧の描画範囲
├── lib/                          # accept-files、retry、run-pool、result-store、download、limits
├── components/                   # ImageDropzone、ImageList、ImageRow、ImageThumbnail
├── pages/TranscriptionPage.tsx
└── index.ts                      # TranscriptionPage だけを公開する
```

- 画像の上限(5 MiB、1000 枚)と並列数は `lib/limits.ts` にある。backend の上限と合わせる。
- `api/` の `http-client.ts` に `postForm`(multipart)を追加した。`Content-Type` は指定せず、
  境界の文字列つきでブラウザに付けさせる。`ApiError` には `Retry-After` の秒数
  (`retryAfterSeconds`)を載せる。
- nginx の CSP は、サムネイルのために `img-src` に `blob:` を足した。

## モック

`VITE_API_MODE=mock` では、`src/api/mocks/handlers.ts` が 2 つのエンドポイントに答える。
文字起こしは約 0.3 秒で、画像のファイル名に `busy` を含むと 429(`Retry-After: 1`)、
`fail` を含むと 502 を返す。整形は、ページを単純に連結するだけで、backend の整形ルールは再現しない。

## テスト

`tests/features/transcription/`(Vitest)。

| 対象 | 内容 |
| --- | --- |
| `accept-files` | 形式、サイズ、重複、1000 枚、自然順 |
| `retry`、`run-pool` | 再試行の条件と待ち時間、並列数が 3 を超えないこと、停止 |
| `result-store` | IndexedDB(`fake-indexeddb`)への保存、取得、上書き、削除 |
| `use-transcription` | 並列、1 枚ごとの保存、保存済みの再利用、再試行、失敗だけの再試行、401、並べ替え、保存時の確認、`beforeunload`、保存先の失敗、中止 |
| 画面 | 選択と除外の表示、並べ替え、1000 枚でも描画が限られること、処理から保存までの通し |
| `http-client` | `postForm`、`Retry-After` |

通信は、`HttpClient` の代わりを渡して確認している。MSW のハンドラーそのものはテストしておらず、
ブラウザでの動作確認が必要である。

## 既知の限界

- 処理中のタブを閉じると、処理中の分は失われる。サーバーにジョブを持たないためである。
- ID トークンの有効期限(通常 1 時間)が切れると、自動でログアウトされ、処理は止まる。
  再ログインして同じ画像を選び直せば、完了済みの分は再利用される。
- 「中止」は、再試行の待ち時間の最中には効かない(待ち終わってから止まる)。
