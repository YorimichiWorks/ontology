# 認証と保護

## 共通の認可ルール

認証後、MCP と REST は `presentation/auth/access_policy.py` で確認済みメールから
権限を決める。両方のリストに登録された場合は AGENT を優先する。

| 登録先 | 権限 | MCP | REST |
| --- | --- | --- | --- |
| `AUTH_SERVICE_ACCOUNT_EMAILS` | AGENT | 下記の読み取り4ツールのみ | 拒否 |
| `AUTH_ALLOWED_EMAILS` のみ | USER | 公開中の全ツール（現在は読み取り4つ） | 読み書き可 |
| 未登録またはメール未確認 | なし | 拒否 | 拒否 |

ID トークンでは `email_verified` に真偽値の true を要求する。
Google OAuth 経由の MCP では文字列の "true" も受け付ける。

## 利用者の MCP 認証

- Google の OAuth を使う。
- ツールを使えるのは、確認済みのメールアドレスが `AUTH_ALLOWED_EMAILS` に
  ある利用者だけである。大文字と小文字は区別しない。
- 認証結果を受け取る URL は `AUTH_ALLOWED_REDIRECT_URIS` にあるものだけを
  許可する。既定は ChatGPT のリダイレクト先である。
- OAuth の登録情報とトークンは、暗号化して Firestore に保存する。

## サービスアカウントからの MCP 呼び出し

agent はブラウザで OAuth できないため、Google の ID トークンでも `/mcp` を呼べる。

- `AUTH_SERVICE_ACCOUNT_EMAILS`(JSON の配列)にあるサービスアカウントだけを通す。
  未設定なら OAuth だけを受け付ける。本番は Terraform が agent の
  `ontology-agent-runtime` を指定する。
- `aud` が `AUTH_BASE_URL` と一致することを検証する。署名、有効期限、`iss` は
  `google-auth` が確認し、`email_verified` が `true` であることも確認する。
- 使えるツールは `search_graph`、`list_tags`、`list_notes`、`list_sources` だけである。
  MCP のツールはこの4つで、どれも読み取り専用である。
- ID トークンは REST では使えない。REST は `aud` に frontend の
  クライアント ID を要求する。

## 起動の条件

| `GOOGLE_CLIENT_ID` | `HOST` | 結果 |
| --- | --- | --- |
| 未設定 | ループバック | 認証なしで起動する |
| 未設定 | それ以外 | 起動しない |
| 設定あり | 任意 | 認証ありで起動する。必要な設定が欠けていれば起動しない |

認証なしでの公開を、設定漏れで起こさないためである。

## 回数の制限

認証が有効な場合、`/register`、`/authorize`、`/token` を制限する。
認証前に呼び出せて、保存や外部通信が発生するためである。

| 対象 | 1分あたりの既定値 | 設定 |
| --- | --- | --- |
| 接続元ごと(3つのパスの合計) | 20 回 | `AUTH_RATE_LIMIT_PER_MINUTE` |
| `/register`(全接続元の合計) | 30 回 | `AUTH_REGISTER_LIMIT_PER_MINUTE` |

- 超えた場合は 429 と `Retry-After` を返す。
- 接続元は、IPv4 はアドレス、IPv6 は /64 で区別する。
- `X-Forwarded-For` は、Cloud Run が付ける末尾の値だけを使う。
  それより前の値はクライアントが自由に指定できる。
- 回数はプロセスのメモリに持つため、最大インスタンス数1を前提とする。

## リクエストボディの上限

| 対象 | 既定の上限 | 設定 |
| --- | --- | --- |
| MCP のエンドポイント | 1 MiB | `MCP_MAX_BODY_BYTES` |
| `POST /api/v1/transcriptions` | 6 MiB | `TRANSCRIPTION_MAX_BODY_BYTES` |
| `POST /api/v1/transcripts/format` | 16 MiB | `TRANSCRIPT_FORMAT_MAX_BODY_BYTES` |
| `/api/v1/notes`、`/api/v1/sources` 以下の追加と更新 | 256 KiB | `KNOWLEDGE_MAX_BODY_BYTES` |
| それ以外(OAuth など) | 64 KiB | `HTTP_MAX_BODY_BYTES` |

超える場合は 413 を返す。MCP は OAuth などより大きい上限にしている。
小さくしすぎると、[入力の上限](data-model.md#入力の上限)内のリクエストも拒否される。

## frontend からの REST 呼び出し

REST は、MCP の OAuth ではなく、frontend が取得した Google の
ID トークンで認証する([transcription.md](transcription.md))。

- REST API と MCP の HTTP 応答には共通ミドルウェアで `X-Content-Type-Options: nosniff` を付ける。
- `FRONTEND_ORIGIN` のオリジンだけを CORS で許可する。プリフライト(OPTIONS)は
  認証の前に CORS ミドルウェアが処理する。`Retry-After` は読み取れるよう公開する。
- `ID_TOKEN_AUDIENCE`(frontend の Google クライアント ID)を `aud` として検証する。
  署名、有効期限、`iss` は `google-auth` が確認する。
- `email_verified` が `true` で、メールが `AUTH_ALLOWED_EMAILS` にある利用者だけを通す。
  大文字小文字は区別しない。
- Google の公開鍵は 1 時間キャッシュし、トークンの検証のたびに取得しない。
- `GET /api/v1/me` は、frontend がログイン時に利用の可否を確認する。許可しない利用者
  (メール未確認を含む)は 403、トークンがない・不正な場合は 401 を返す。
  文字起こし、検査、ノート・資料・タグも `require_user` で同じ判定を行う。
  401 の場合のみ `WWW-Authenticate: Bearer` を返す。
- CORS は `GET`、`POST`、`PATCH`、`DELETE` を許可する。
- 公開鍵の取得に失敗してトークンを検証できない場合、REST は 503 を返す。
  取得の接続と読み取りのタイムアウトは、それぞれ 5 秒である。
  MCP のサービスアカウント認証は 503 を返せないため 401 にする。
  どちらも警告ログ `id_token_verification_unavailable` に、原因の型名だけを残す。

## 設定手順

[infra/README.md](../../../infra/README.md) を参照する。
