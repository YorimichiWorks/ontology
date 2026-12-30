# frontend の認証

## 方式

Google ログイン(Google Identity Services)で ID トークン(JWT)を取得し、
REST API に `Authorization: Bearer <ID トークン>` で渡す。

```mermaid
sequenceDiagram
    participant U as 利用者
    participant FE as frontend
    participant G as Google
    participant BE as backend
    U->>FE: ログイン画面を開く
    FE->>G: ログインボタンを描画
    U->>G: Google アカウントで承認
    G-->>FE: ID トークン
    FE->>BE: GET /api/v1/me + Bearer ID トークン
    BE->>BE: 署名・aud・exp と許可メールを確認
    BE-->>FE: 200(トークン不正は 401、権限不足は 403)
    FE->>FE: セッションを sessionStorage に保存
    FE->>BE: REST + Bearer ID トークン
    BE->>BE: 同じ確認をする
```

## 方式の選定理由

認可コード + PKCE ではなく ID トークンを使う。Google の Web アプリケーション用
クライアントは、トークンの交換にクライアントシークレットを要求する。SPA は
シークレットを安全に持てないため、交換を行わない方式にした。

## 振る舞い

- 未ログインで保護された画面を開くと `/login` へ送り、ログイン後に元の画面へ戻す。
- backend の `GET /api/v1/me` が 200 を返した場合だけログインする。
  拒否された場合や確認できない場合は、ログイン画面に理由を表示する。
  このため、backend が停止しているとログインできない。
- 許可リストは backend だけが持つ。画面の JavaScript は誰でも取得できるため、
  守るデータと処理は backend に置く。
- ログイン後に許可リストから外した場合、画面は次の API 呼び出しか
  トークンの期限切れまで残る。
- セッションは `sessionStorage` に保存する。タブを閉じると消える。
- ID トークンの有効期限が切れたら自動でログアウトする。更新(リフレッシュ)はしない。
- API が 401 を返したら、セッションを破棄してログイン画面へ戻す。
- frontend は JWT の中身(メール、名前、有効期限)を表示用に読むだけで、
  署名は検証しない。トークンの検証と認可は backend が行う。

## 開発用のモック認証

`VITE_AUTH_MODE=mock` では、ボタンを押すだけでログインしたことになる。
トークンは `mock-token` で、backend には通らない。そのため、`VITE_API_MODE=real` と
組み合わせるとログインできない。本番のビルドでは `google` を使う。

## 未決定・今後の課題

- 有効期限(通常1時間)後の再ログインを、画面でどう案内するか。
