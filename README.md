# x-scrape-test

`twscrape` を利用して X (旧 Twitter) のポストをキーワード検索するサンプルです。

## 環境構築

1. Python 3.13 系と [uv](https://github.com/astral-sh/uv) を用意します。
2. `.env` にアカウント情報を記載します。最低限 `TWSCRAPE_USERNAME` と `TWSCRAPE_PASSWORD`
   を指定し、メール認証が有効な場合は `TWSCRAPE_EMAIL` と
   `TWSCRAPE_EMAIL_PASSWORD` も設定してください。

   ```ini
   TWSCRAPE_USERNAME=your_username
   TWSCRAPE_PASSWORD=your_password
   TWSCRAPE_EMAIL=optional@example.com
   TWSCRAPE_EMAIL_PASSWORD=your_email_password  # 未設定の場合は PASSWORD を流用
   TWSCRAPE_COOKIES_JSON={"auth_token": "..."}  # または "auth_token=...; ct0=..." のような文字列
   ```

   複数アカウントを使う場合は末尾に `_1`, `_2` のように番号を付けてください
   (例: `TWSCRAPE_USERNAME_1`, `TWSCRAPE_PASSWORD_1`)。

3. 依存パッケージを同期します。

   ```bash
   UV_CACHE_DIR=.uv-cache uv sync
   ```

   ネットワーク制限がある環境ではインストールが失敗することがあります。その際は外部ネットワークに接続できる状態で再実行してください。

4. twscrape の CLI で追加設定が必要な場合は README を参照してください。
5. 仮想環境を有効化します。

   ```bash
   source .venv/bin/activate
   ```

6. サンプルスクリプトを実行します。

   ```bash
   uv run x-scrape-test "検索クエリ"
   # または
   python main.py "検索クエリ"
   ```

## リポジトリ構成

- `pyproject.toml` : 依存関係とビルド設定
- `main.py` : CLI ロジックの本体
- `src/x_scrape_test/__init__.py` : パッケージエクスポート用のラッパー
- `.env` : ローカルのアカウント情報 (git 管理対象外)
