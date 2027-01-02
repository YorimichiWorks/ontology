# frontend の全体像

## 目的と利用者

ナレッジグラフを、ブラウザから検索・閲覧・編集するための画面を提供する。
利用者は Google アカウントでログインする。画面の機能は今後追加していく。

現状は、ログイン画面と、サイドバー付きの全体レイアウト(ホーム、ナレッジ、検査、画面キャプチャ、文字起こし、Markdown変換、設定)がある。
設定ではテーマ(ライト/ダーク/システム)を選べる。
画面キャプチャは、共有したウィンドウを自動で撮影して ZIP か Google Drive に保存する([screen-capture.md](screen-capture.md))。
ナレッジ画面([knowledge.md](knowledge.md))は、ノート、資料、タグの検索と閲覧、ノートと資料の追加・更新・削除、タグの削除ができる。
[Markdown変換](../backend/markdown-conversion.md)では、書籍のテキストを送信し、章見出しを付けたファイルを取得できる。
文字起こし画面([transcription.md](transcription.md))、検査画面([inspection.md](inspection.md))、ナレッジ画面は、backend の REST API で動く。
開発時は、モックでも動かせる([api-contract.md](api-contract.md))。

## システム構成

```mermaid
graph LR
    U[利用者] -->|HTTPS| FE[Cloud Run<br>frontend<br>静的ファイルを配信]
    U -->|ログイン| G[Google ログイン]
    U -->|REST + Bearer ID トークン| BE[backend]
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
        knowledge["knowledge/"]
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

現在ある機能は `screen-capture/`([screen-capture.md](screen-capture.md))、`transcription/`、`markdown-conversion/`、`inspection/`([inspection.md](inspection.md))、`knowledge/`([knowledge.md](knowledge.md))。

```
application/frontend/
├── src/
│   ├── main.tsx          # エントリーポイント(モックの起動、認証手段の選択)
│   ├── index.css         # Tailwind の読み込み、テーマの色(CSS 変数)
│   ├── app/              # 画面全体の組み立て
│   │   ├── providers/    #   Theme、Motion、Tooltip、Auth、Api、QueryClient の Provider
│   │   ├── layout/       #   AppShell(サイドバー + 本体)、Sidebar / MobileSidebar、nav-items.ts
│   │   ├── pages/        #   機能に属さない画面(ログイン、ホーム、設定、404)
│   │   ├── router.tsx    #   ルート定義。機能のページはここに登録する
│   │   └── RequireAuth.tsx
│   ├── features/<機能>/  # 機能ごとの components / hooks / api / pages / index.ts
│   ├── api/              # HTTP クライアント、ApiError、MSW のモック
│   ├── auth/             # AuthClient(Google / モック)、セッションの保存
│   ├── config/           # 環境変数の読み込みと検証
│   └── shared/
│       ├── ui/           # 共通 UI 部品。shadcn/ui の部品(小文字のファイル名)もここに置く
│       └── lib/utils.ts  # cn()(Tailwind のクラス結合)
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

## UI とレイアウト

| 用途 | ライブラリ |
| --- | --- |
| スタイル | Tailwind CSS v4(`@tailwindcss/vite`)。色は `src/index.css` の CSS 変数で定義する |
| UI 部品 | shadcn/ui(Radix UI + Tailwind)。部品は `src/shared/ui/` にコピーして持つ |
| アニメーション | Motion(`motion/react`) |
| アイコン | lucide-react |
| フォント | Inter(`@fontsource-variable/inter` で同梱し、外部 CDN を使わない) |

### 全体レイアウト

ログイン後の画面は `app/layout/AppShell.tsx` が組み立てる。左にサイドバー、右に上部バーと
ページ本体を置き、ページ本体だけがルートに応じて切り替わる。

- サイドバーの中身(ロゴ、ナビ、テーマ、ユーザーメニュー)は `SidebarContent.tsx` にまとめ、
  画面幅に応じて次の2つの外枠で包む。境目は 768px(Tailwind の `md`、`use-sidebar.ts` の `MOBILE_QUERY`)。

  | 画面幅 | 外枠 | 動き |
  | --- | --- | --- |
  | 768px 以上 | `Sidebar.tsx` | 展開(256px)とアイコンだけの列(68px)を切り替える。状態は `localStorage`(`ontology.sidebar.expanded`)に保存する |
  | 768px 未満 | `MobileSidebar.tsx` | 普段は隠し、本体の上に重なるドロワーとして開く。開閉は保存せず、毎回閉じた状態から始める |

- 開閉は上部バーのボタンか `Ctrl+B`(macOS は `⌘+B`)で行う。入力欄(`input`、`textarea`、
  `select`、`contenteditable`)の中と、日本語の変換中は `Ctrl+B` を奪わない。
- ドロワーは、リンクの選択、背景のクリック、`Esc`、閉じるボタン、ページの移動、768px 以上への
  画面幅の変化で閉じる。開いている間は本体に `inert` を付けて操作できなくし、`<html>` の
  スクロールを止める。開いたら先頭のリンクに、閉じたら開閉ボタンにフォーカスを移す。
  Radix の Dialog(shadcn/ui の Sheet)は CSP の制約(後述)のため使わず、自前で実装している。
- 折りたたみ時は、各アイコンにツールチップでページ名を出す。リンクには `aria-label` を付けている。
  展開時はツールチップを `open={false}` で開かないようにする(見た目だけ隠すと、ツールチップが
  `Esc` を先に処理し、ドロワーが閉じなくなる)。
- 現在のページは、Motion の `layoutId` で動くハイライトで示す。
- 「ナレッジ」の下には、サブ項目の「一覧・検索」(`/knowledge`)と「新規作成」
  (`/knowledge/new/notes`)を小さく並べる。作成ページでは「新規作成」、それ以外のナレッジの画面では
  「一覧・検索」を選択中にし、親の項目はアイコンの色だけで示す。サイドバーを折りたたむと、
  `icon` を持つサブ項目(「新規作成」)だけをアイコンで出し、ほかの画面では親の項目を選択中にする。
  `keepSearch` を持つサブ項目(「新規作成」)は、親の項目の画面から移るときに、URL の検索条件を
  引き継ぐ。
- サイドバーの `NavLink` はツールチップのトリガー(`asChild`)を兼ねる。Radix の `Slot` は
  `className` を文字列として結合するため、`NavLink` の `className` に関数を渡さない。選択中の
  見た目は `aria-[current=page]:` で切り替える。
- ページを切り替えると、本体が `AnimatePresence` でフェードする。OS の「視差効果を減らす」が
  有効なら、移動のアニメーションを止める(`MotionConfig reducedMotion="user"`)。
- サイドバー下部に、テーマの切り替えと、ユーザーメニュー(メールアドレス、ログアウト)を置く。

### テーマ

`app/providers/ThemeProvider.tsx` が、`<html>` の `dark` クラスを付け外しする。設定は
`light` / `dark` / `system` で、`localStorage`(`ontology.theme`)に保存する。未設定は `system`。

### shadcn/ui の部品を足す

`components.json` で出力先を `@/shared/ui` に向けているので、`npx shadcn@latest add <部品>` で
`src/shared/ui/` に追加できる。追加後は次を確認する。

- import が `@/shared/lib/utils` を指していること。
- 本番の CSP(`style-src 'self'`)では、`<style>` 要素を動的に挿入する部品が動かない。
  Radix の Dialog / Sheet / modal なメニューはスクロールロックのために `<style>` を挿入するため、
  使うときは CSP の対応を検討する。`DropdownMenu` は既定を `modal={false}` にしている。
- Motion の `AnimatePresence mode="popLayout"` も `<style>` を挿入するため使わない。

### ページの追加(サイドバーに出す場合)

1. ページのコンポーネントを作る(機能のページは `features/<機能>/pages/`)。
2. `app/router.tsx` の `AppShell` の子にルートを追加する。
3. `app/layout/nav-items.ts` に、パス、ラベル、説明、アイコン(lucide-react)を追加する。
   ホームのショートカットカードにも自動で並ぶ。下にサブ項目を出すときは `children` に指定する
   (ホームには並ばない)。

## 機能の追加手順

1. `src/features/<機能>/` を作り、`components/`、`hooks/`、`api/`、`pages/`、`index.ts` を必要な分だけ置く。
2. API 呼び出しは `useApiClient()` で HTTP クライアントを受け取って書く。
3. [api-contract.md](api-contract.md) に、使うエンドポイントを追記する。
4. 実 API が未実装の間は、`src/api/mocks/handlers.ts` にモックを足す。
5. `app/router.tsx` の `AppShell` の子に、機能の `pages` を登録する。サイドバーに出すなら
   `app/layout/nav-items.ts` にも追加する。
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
| `VITE_GOOGLE_API_KEY` | 文字列 | 任意。Google Picker 用。空なら Drive への保存を表示しない |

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
  Google Drive への保存に使う接続先と、Picker のスタイルのハッシュも許可する。
  フォーム送信は同一オリジンに限定し、画像は同一オリジンと `data:`、`blob:` のみ許可する。
  `img-src` の `blob:` は、画面キャプチャのサムネイルの表示に使う([screen-capture.md](screen-capture.md#csp))。
  API オリジンは環境変数 `API_ORIGIN` で渡す。Dockerfile が `VITE_API_BASE_URL` から設定し、
  Cloud Run の実行時環境変数で上書きもできる。インラインスクリプトや新しい外部オリジンを
  足すときは、`nginx.conf.template` の CSP も更新する。
- キャッシュは `/assets/` を `immutable`(1年)、それ以外を `no-cache` にする。
- インフラは Terraform(`infra/gcp/environment/frontend.tf`)、デプロイは GitHub Actions の
  `Deploy frontend` で行う。公開範囲と権限は [infra/access-control.md](../../infra/access-control.md)、
  手順は [infra/README.md](../../../infra/README.md#frontend-のデプロイ) を参照する。
- 実行時に変えられるのは `API_ORIGIN`(CSP の `connect-src`)だけで、Terraform が backend の URL を設定する。
  `VITE_API_BASE_URL`、`VITE_GOOGLE_CLIENT_ID`、`VITE_GOOGLE_API_KEY` を変えるときは、イメージをビルドし直す。

## Markdownの比較・編集・履歴

`/markdown-conversion` で変換が成功すると、左に読み取り専用の原文、右に編集できるMarkdownを表示する。CodeMirror MergeViewで原文から削除した箇所を赤、追加した箇所を緑で示す。「前の差分」「次の差分」で移動できる。差分計算は2秒を超えると打ち切り、その場合は変更していない箇所まで着色されることがある。スクロールバーの位置には差分の目印を重ねて表示し、左半分の赤が削除、右半分の緑が追加を表す。章構成と原文保持の検証結果は自動変換時点のもの。

- 変換時に原文とv1をブラウザのIndexedDBへ保存する。同じファイル名でも変換ごとに別の書籍として扱う。「保存した書籍」から日時を確認して再開できる。
- 編集後に「保存」を押すと版が1つ増える。「バージョン履歴」で版を選んで内容を確認し、「最新版にする」でその内容を新しい版として追加する。過去の版は残る。ダウンロードには未保存の編集も含む。
- 他のタブが先に保存した場合は競合を表示する。手元の編集をダウンロードしてから書籍を開き直す。
- ブラウザの同じプロファイル、同じオリジン、同じログインメールアドレスで再開する。ログアウトしても端末にはデータが残る。共有端末での利用に注意する。サイトデータの消去やブラウザによる容量整理で失われるため、必要な版はダウンロードしておく。
- 初回変換時のサーバー側の保存は従来どおり。編集・履歴・復元ではサーバーに送信しない。
