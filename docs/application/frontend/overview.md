# frontend の全体像

## 目的と利用者

ナレッジグラフを、ブラウザから検索・閲覧・編集するための画面を提供する。
利用者は Google アカウントでログインする。画面の機能は今後追加していく。

現状は雛形だけで、機能の画面はない(ログイン、ログアウト、空のホームのみ)。
backend の REST API は未実装のため、モックで動かす([api-contract.md](api-contract.md))。

## システム構成

```mermaid
graph LR
    U[利用者] -->|HTTPS| FE[Cloud Run<br>frontend<br>静的ファイルを配信]
    U -->|ログイン| G[Google ログイン]
    U -->|REST + Bearer ID トークン| BE[backend<br>REST API は未実装]
    BE --> N[(Neo4j)]
```

- frontend は SPA で、ビルド済みの静的ファイルを nginx で配信する。
- API は、ブラウザから backend を直接呼ぶ。frontend のサーバーは API を中継しない。

## ソースの構成

```mermaid
flowchart TB
    subgraph app["app/ — 起動、ルーティング、Provider、全体レイアウト"]
        main["main.tsx / App.tsx / router.tsx"]
        providers["providers/ (Auth, Api, Query)"]
    end
    subgraph features["features/ — 機能単位(縦割り)"]
        search["search/"]
        listing["listing/"]
        more["…今後の機能"]
    end
    subgraph infra["下位層"]
        api["api/ — REST クライアント、モック"]
        auth["auth/ — Google ログイン、セッション"]
        config["config/ — 環境変数"]
    end
    shared["shared/ — 機能に依存しない UI 部品など"]

    app --> features
    app --> auth
    app --> api
    app --> config
    app --> shared
    features --> api
    features --> shared
    api --> config
    auth --> config
    api -.->|Bearer| BE[(backend)]
```

`search/` と `listing/` は、機能を足したときの例で、まだ存在しない。

```
application/frontend/
├── src/
│   ├── main.tsx          # エントリーポイント(モックの起動、認証手段の選択)
│   ├── app/              # 画面全体の組み立て
│   │   ├── providers/    #   AuthProvider、ApiProvider、QueryClientProvider
│   │   ├── pages/        #   機能に属さない画面(ログイン、ホーム)
│   │   ├── router.tsx    #   ルート定義。機能のページはここに登録する
│   │   └── RequireAuth.tsx
│   ├── features/<機能>/  # 機能ごとの components / hooks / api / pages / index.ts
│   ├── api/              # HTTP クライアント、ApiError、MSW のモック
│   ├── auth/             # AuthClient(Google / モック)、セッションの保存
│   ├── config/           # 環境変数の読み込みと検証
│   └── shared/           # 共通 UI 部品
└── tests/                # Vitest(src と同じ構成)
```

| パス | 責務 |
| --- | --- |
| `app/` | 機能をつなぎ合わせる。ルーティング、認証ガード、Provider の組み立て |
| `features/<機能>/` | 機能ごとの画面、データ取得、型。`index.ts` で公開するものだけを外に見せる |
| `api/` | REST の呼び出し方(Bearer の付与、エラーの変換)。業務の知識は持たない |
| `auth/` | ログイン手段とセッション。画面はログイン手段(Google かモックか)を知らない |
| `config/` | 環境変数を読み、不正な組み合わせを起動時に検出する |
| `shared/` | 機能に依存しない部品 |

## 依存ルール

ESLint の `no-restricted-imports`([eslint.config.js](../../../application/frontend/eslint.config.js))で
機械的に検査する。`@/` は `src/` を指す。

| 依存元 | import してはいけないもの | 理由 |
| --- | --- | --- |
| `shared/` | `app/`、`features/`、`api/`、`auth/` | どの機能からも使える部品に保つ |
| `api/`、`auth/`、`config/` | `app/`、`features/` | 下位層が上位層を知らない |
| `features/` | `app/`、`auth/`、ほかの `features/` | 機能同士を独立させ、追加・削除で他に影響しない |
| `app/` | `features/<機能>/` の `index.ts` 以外 | 機能の内部構造に依存しない |

- 複数の機能で使いたいものは `shared/` に出す。API に関わるものは `api/` に置く。
- 機能が認証の状態を知る必要はない。トークンの付与は `api/` が行う。
- ディレクトリは、具体的な機能が決まった時点で追加する。空のディレクトリは作らない。

## 機能の追加手順

1. `src/features/<機能>/` を作り、`components/`、`hooks/`、`api/`、`pages/`、`index.ts` を必要な分だけ置く。
2. API 呼び出しは `useApiClient()` で HTTP クライアントを受け取って書く。
3. [api-contract.md](api-contract.md) に、使うエンドポイントを追記する。
4. 実 API が未実装の間は、`src/api/mocks/handlers.ts` にモックを足す。
5. `app/router.tsx` の保護されたルートに、機能の `pages` を登録する。
6. `tests/` に、画面の振る舞いのテストを追加する。

## 開発と実行

| 作業 | コマンド(`application/frontend` で実行) |
| --- | --- |
| 依存のインストール | `mise run install` |
| 開発サーバー(モック API・モック認証) | `mise run dev` |
| Lint、書式、型検査 | `mise run check` |
| テスト | `mise run test` |
| ビルド | `mise run build` |

CI(`.github/workflows/ci.yml` の `frontend` ジョブ)では、lint、書式、型検査、テストを実行する。Node の版は `mise.toml` から読む。

環境変数は `.env.example` を `.env.local` にコピーして使う。

| 変数 | 値 | 内容 |
| --- | --- | --- |
| `VITE_API_MODE` | `mock` / `real` | `mock` は MSW でモックし、`real` は `VITE_API_BASE_URL` を呼ぶ |
| `VITE_API_BASE_URL` | URL | REST API の URL |
| `VITE_AUTH_MODE` | `mock` / `google` | `mock` はボタンだけでログインする |
| `VITE_GOOGLE_CLIENT_ID` | 文字列 | `google` のとき必須。起動時に検査する |

起動時に `loadConfig` が次を検査し、違反すれば例外で止める(typo でモックに落ちないようにする)。

- `VITE_API_MODE`、`VITE_AUTH_MODE` は上の表の値のみ(未設定は `mock`)。
- `VITE_API_MODE=real` のとき、`VITE_API_BASE_URL` は `http(s)` の絶対 URL(オリジンのみ。パスは `/api/v1/` から始める)。
- `VITE_AUTH_MODE=google` のとき、`VITE_GOOGLE_CLIENT_ID` は必須。
- 本番ビルド(`vite build`)では、どちらにも `mock` を使えない。ビルド成果物の確認も、モックでは `mise run dev` で行う。

## 配信

Cloud Run で nginx のコンテナを動かし、ビルド済みの静的ファイルを配信する。

- `Dockerfile` は、本番用に `VITE_API_MODE=real`、`VITE_AUTH_MODE=google` で
  ビルドする。`VITE_API_BASE_URL` と `VITE_GOOGLE_CLIENT_ID` はビルド引数で渡す
  (Vite がビルド時に埋め込むため、実行時の環境変数では変えられない)。
- nginx は Cloud Run の `PORT` で待ち受け、該当ファイルがないパスには
  `index.html` を返す(SPA のルーティング)。
- nginx は次のセキュリティヘッダーを全応答に付ける(Cache-Control だけは 2xx/3xx のみ)。
  `Content-Security-Policy`、`X-Content-Type-Options: nosniff`、`Referrer-Policy`、
  `Strict-Transport-Security`。`server_tokens` は無効にしている。
- CSP は Google Identity Services の要件(`accounts.google.com/gsi/` のスクリプト、スタイル、
  フレーム、接続)と、backend の API オリジンだけを許可し、`frame-ancestors 'none'` にする。
  API オリジンは環境変数 `API_ORIGIN` で渡す。Dockerfile が `VITE_API_BASE_URL` から設定し、
  Cloud Run の実行時環境変数で上書きもできる。インラインスクリプトや新しい外部オリジンを
  足すときは、`nginx.conf.template` の CSP も更新する。
- キャッシュは `/assets/` を `immutable`(1年)、それ以外を `no-cache` にする。
- インフラは Terraform(`infra/gcp/environment/frontend.tf`)、デプロイは GitHub Actions の
  `Deploy frontend` で行う。公開範囲と権限は [infra/access-control.md](../../infra/access-control.md)、
  手順は [infra/README.md](../../../infra/README.md#frontend-のデプロイ) を参照する。
- 実行時に変えられるのは `API_ORIGIN`(CSP の `connect-src`)だけで、Terraform が backend の URL を設定する。
  `VITE_API_BASE_URL` と `VITE_GOOGLE_CLIENT_ID` を変えるときは、イメージをビルドし直す。
