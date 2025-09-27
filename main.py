from __future__ import annotations

import argparse
import importlib.machinery
import importlib.util
import sys
from dataclasses import dataclass
from datetime import datetime
from types import ModuleType
from typing import Iterable, Iterator, Sequence


def _apply_importlib_compat() -> None:
    """Provide deprecated importlib hooks required by snscrape on Python 3.13."""

    finder_cls = importlib.machinery.FileFinder
    if hasattr(finder_cls, "find_module"):
        return

    def find_module(self: importlib.machinery.FileFinder, fullname: str, path=None):
        spec = self.find_spec(fullname, path)
        if spec is None or spec.loader is None:
            return None
        loader = spec.loader
        if not hasattr(loader, "load_module"):

            def load_module(name: str) -> ModuleType:  # type: ignore[override]
                module = importlib.util.module_from_spec(spec)
                module.__loader__ = spec.loader
                module.__spec__ = spec
                sys.modules[name] = module
                spec.loader.exec_module(module)
                return module

            loader.load_module = load_module  # type: ignore[attr-defined]
        return loader

    finder_cls.find_module = find_module  # type: ignore[attr-defined]


_apply_importlib_compat()

try:
    import snscrape.modules.twitter as sntwitter  # type: ignore[import]
except ImportError as exc:  # pragma: no cover - import guard
    raise RuntimeError(
        "snscrape を利用するには `UV_CACHE_DIR=.uv-cache uv sync` を実行してください。"
    ) from exc


@dataclass(slots=True)
class Post:
    """snscrape で取得した X (旧 Twitter) のポスト情報。"""

    created_at: datetime
    username: str
    content: str
    url: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """コマンドライン引数を解析して返します。"""

    parser = argparse.ArgumentParser(
        description="snscrape で X のポストを検索し、上位の結果を表示します。"
    )
    parser.add_argument(
        "query",
        help="snscrape のクエリ文字列 (例: 'python since:2024-01-01')",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="表示するポスト数の上限 (デフォルト: 10)",
    )
    parser.add_argument(
        "--no-url",
        action="store_true",
        help="出力にポスト URL を含めない",
    )
    return parser.parse_args(list(argv) if argv is not None else None)


def fetch_posts(query: str, limit: int) -> Iterator[Post]:
    """クエリに一致するポストを最大 *limit* 件まで取得して返します。"""

    scraper = sntwitter.TwitterSearchScraper(query)
    for index, tweet in enumerate(scraper.get_items()):
        if index >= limit:
            break
        if tweet.user is None:
            continue
        yield Post(
            created_at=tweet.date,
            username=tweet.user.username,
            content=tweet.rawContent,
            url=f"https://x.com/{tweet.user.username}/status/{tweet.id}",
        )


def format_post(post: Post, show_url: bool) -> Iterable[str]:
    """ポストを表示用の文字列に整形して返します。"""

    timestamp = post.created_at.strftime("%Y-%m-%d %H:%M")
    header = f"[{timestamp}] @{post.username}"
    yield f"{header}\n{post.content}"
    if show_url:
        yield post.url


def main(argv: Sequence[str] | None = None) -> None:
    """CLI のエントリーポイント。"""

    args = parse_args(argv)
    has_results = False
    for post in fetch_posts(args.query, args.limit):
        has_results = True
        for line in format_post(post, not args.no_url):
            print(line)
        print()
    if not has_results:
        print("条件に一致するポストは見つかりませんでした。")


def run(argv: Sequence[str] | None = None) -> None:
    """`python main.py` で呼び出すためのラッパー。"""

    main(argv)


if __name__ == "__main__":
    run(sys.argv[1:])
