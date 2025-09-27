# x-scrape-test

`snscrape` を利用して X (旧 Twitter) のポストをキーワード検索するサンプルです。

## 環境構築

1. Python 3.13 系と [uv](https://github.com/astral-sh/uv) を用意します。
2. プロジェクト直下で依存関係を同期します。

   ```bash
   UV_CACHE_DIR=.uv-cache uv sync
   ```

   ネットワーク制限がある環境では `snscrape` の取得に失敗する場合があります。その場合はネットワークにアクセスできる状態で再実行してください。

3. 仮想環境を有効化します。

   ```bash
   source .venv/bin/activate
   ```

4. サンプルスクリプトを実行します。

   ```bash
   uv run x-scrape-test
   # または
   python main.py "検索クエリ"
   ```

## リポジトリ構成

- `pyproject.toml` : 依存関係とビルド設定
- `main.py` : CLI ロジックの本体
