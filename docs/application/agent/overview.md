# LINE からナレッジグラフに質問する

`application/agent` は LINE の個別トークを受け付け、Google ADK の
`knowledge` が Gemini と backend の MCP を使って回答する。
質問と検索結果が Gemini に送られる。許可した全員が同じグラフを検索できるため、
グラフの内容を共有してよい人だけを登録する。

## ローカルで試す

1. [backend の手順](../../../README.md) に沿って Neo4j と backend を起動する。
   ローカルでは `http://127.0.0.1:8000/mcp` を使う。
2. 以下を実行し、`.env` の `GOOGLE_API_KEY` に Gemini API キーを設定する。
   モデルの変更には `GEMINI_MODEL` を使う。

   ```sh
   cd application/agent
   uv sync --locked
   cp .env.sample .env
   ```

3. `mise run web` を実行し、http://127.0.0.1:8081 で knowledge を選ぶ。
   「登録されているタグを教えて」などで検索を試す。開発 UI は外部に公開しない。
4. LINE 用に `LINE_CHANNEL_SECRET`、`LINE_CHANNEL_ACCESS_TOKEN`、
   `LINE_ALLOWED_USER_IDS`（カンマ区切りの LINE userId）を設定する。
   `mise run dev` で起動し、HTTPS 経由でポート 8080 に到達できるようにする。
5. LINE Developers で `https://<公開ホスト>/api/v1/line/webhook` を登録し、
   接続確認後に Webhook を有効にする。許可したユーザーの個別トークから送信する。

LINE のチャネルごとに Webhook URL は一つ。
[既存のメンション検索](../backend/line-webhook.md) と併用する場合は別チャネルを使う。
同じチャネルの URL を切り替えると、既存のグループメンションに応答しなくなる。

## 認証と運用

- MCP は Streamable HTTP で接続する。リモートでは `MCP_URL` に HTTPS URL、
  `MCP_ACCESS_TOKEN` に [backend の OAuth](../backend/access-control.md) が
  発行した有効なアクセストークンを設定する。期限切れ時は差し替えて再起動する。
  Google のサービスアカウントの ID トークンによる接続や自動更新は未対応。
- ADK に公開するツールは search_graph、list_tags、list_notes、list_sources のみ。
  この制限はクライアント側に適用される。トークン自体は秘密として管理する。
- 署名不正は 401。グループ、許可外、テキスト以外、重複イベントは処理せず 200。
  受信後に FastAPI のバックグラウンド処理で回答を生成し、40 秒で打ち切る。
  生成失敗時は再試行を促す。LINE への送信失敗時の自動再送は行わない。
- 1 プロセス用。LINE の会話履歴と重複判定（24 時間、最大 1 万件）はメモリ上にあり、
  再起動で消える。処理中の停止で返信が失われる可能性がある。
  Cloud Run では応答後にも CPU を割り当てる設定が必要。
  複数インスタンスでの運用には共有ストレージと永続キューを用意する。
- `docker build -t ontology-agent .` でビルドできる。コンテナのポートは 8080。
  環境変数は実行時に渡す。コンテナ内の localhost はホストの backend を指さない。
- `uv run pytest`、`uv run ruff check .`、`uv run ruff format --check .` で検証する。
