from __future__ import annotations

import argparse
import asyncio
import inspect
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Mapping, Sequence
from twscrape import API
from dotenv import dotenv_values

_ENV_PATH = Path(".env")
_ENV_PREFIX = "TWSCRAPE_"

_ENV_PARAM_TO_FIELD = {
    "username": "USERNAME",
    "password": "PASSWORD",
    "email": "EMAIL",
    "email_password": "EMAIL_PASSWORD",
    "phone": "PHONE",
    "auth_token": "AUTH_TOKEN",
    "cookies": "COOKIES_JSON",
}


@dataclass(slots=True)
class AccountCredentials:
    """`.env` ファイルから読み込んだアカウント情報。"""

    username: str
    password: str | None = None
    email: str | None = None
    email_password: str | None = None
    phone: str | None = None
    auth_token: str | None = None
    cookies: Mapping[str, str] | str | None = None
    suffix: str = ""


@dataclass(slots=True)
class Post:
    """twscrape で取得した X (旧 Twitter) のポスト情報。"""

    created_at: datetime
    username: str
    content: str
    url: str


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """コマンドライン引数を解析して返します。"""

    parser = argparse.ArgumentParser(
        description="twscrape で X のポストを検索し、上位の結果を表示します。"
    )
    parser.add_argument(
        "query",
        help="検索クエリ (例: 'python since:2024-01-01')",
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


def _load_env_values() -> dict[str, str]:
    env_values = dict(os.environ)
    file_values = {k: v for k, v in dotenv_values(_ENV_PATH).items() if v is not None}
    env_values.update(file_values)
    return env_values


def _account_key(field: str, suffix: str) -> str:
    base = f"{_ENV_PREFIX}{field}"
    return base if suffix == "" else f"{base}{suffix}"


def _account_suffixes(values: Mapping[str, str]) -> list[str]:
    base = f"{_ENV_PREFIX}USERNAME"
    suffixes: set[str] = set()
    for key in values:
        if key == base:
            suffixes.add("")
        elif key.startswith(f"{base}_"):
            suffixes.add(key[len(base) :])
    return sorted(suffixes, key=lambda suffix: (suffix != "", suffix))


def _load_accounts_from_env(values: Mapping[str, str]) -> list[AccountCredentials]:
    accounts: list[AccountCredentials] = []
    for suffix in _account_suffixes(values):
        username = values.get(_account_key("USERNAME", suffix))
        if not username:
            continue
        password = values.get(_account_key("PASSWORD", suffix))
        email = values.get(_account_key("EMAIL", suffix))
        email_password = values.get(_account_key("EMAIL_PASSWORD", suffix))
        phone = values.get(_account_key("PHONE", suffix))
        if email and email_password is None and password:
            email_password = password
        auth_token = values.get(_account_key("AUTH_TOKEN", suffix))
        cookies_raw = values.get(_account_key("COOKIES_JSON", suffix))
        cookies: Mapping[str, str] | str | None = None
        if cookies_raw:
            try:
                loaded = json.loads(cookies_raw)
            except json.JSONDecodeError as exc:  # pragma: no cover - defensive guard
                raise RuntimeError(
                    "COOKIES_JSON の解析に失敗しました。正しい JSON を指定してください。"
                ) from exc
            if isinstance(loaded, Mapping):
                cookies = {str(key): str(value) for key, value in loaded.items()}
            elif isinstance(loaded, str):
                cookies = str(loaded)
            else:  # pragma: no cover - defensive guard
                raise RuntimeError(
                    "COOKIES_JSON は JSON オブジェクトか文字列で指定してください。"
                )
        accounts.append(
            AccountCredentials(
                username=username,
                password=password,
                email=email,
                email_password=email_password,
                phone=phone,
                auth_token=auth_token,
                cookies=cookies,
                suffix=suffix,
            )
        )
    return accounts


async def _add_account_to_pool(pool: object, cred: AccountCredentials) -> None:
    add_account = getattr(pool, "add_account", None)
    if add_account is None:
        raise RuntimeError("twscrape の pool に add_account が見つかりません。")
    kwargs: dict[str, object] = {"username": cred.username}
    if cred.password is not None:
        kwargs["password"] = cred.password
    if cred.email is not None:
        kwargs["email"] = cred.email
    if cred.email_password is not None:
        kwargs["email_password"] = cred.email_password
    if cred.phone is not None:
        kwargs["phone"] = cred.phone
    if cred.auth_token is not None:
        kwargs["auth_token"] = cred.auth_token
    if cred.cookies is not None:
        cookies_value = cred.cookies
        if isinstance(cookies_value, Mapping):
            cookies_value = "; ".join(
                f"{key}={value}" for key, value in cookies_value.items()
            )
        kwargs["cookies"] = cookies_value
    try:
        signature = inspect.signature(add_account)
    except (TypeError, ValueError):  # pragma: no cover - fallback
        accepted = set(kwargs)
        required: set[str] = set()
    else:
        accepted = {
            name
            for name, parameter in signature.parameters.items()
            if name != "self"
            and parameter.kind
            not in {
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            }
        }
        required = {
            name
            for name, parameter in signature.parameters.items()
            if name != "self"
            and parameter.kind
            in {
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            }
            and parameter.default is inspect._empty
        }
    filtered_kwargs = {key: value for key, value in kwargs.items() if key in accepted}
    missing = [name for name in required if name not in filtered_kwargs]
    if missing:
        env_keys = {
            _account_key(_ENV_PARAM_TO_FIELD.get(name, name.upper()), cred.suffix)
            for name in missing
        }
        hint = ", ".join(sorted(env_keys))
        raise RuntimeError(
            "twscrape のアカウント情報が不足しています。"
            f".env に {hint} を設定してください。"
        )
    result = add_account(**filtered_kwargs)
    if inspect.isawaitable(result):
        await result


async def _prepare_api() -> API:
    api = API()
    values = _load_env_values()
    accounts = _load_accounts_from_env(values)
    if accounts:
        pool = getattr(api, "pool", None)
        if pool is None:
            raise RuntimeError("twscrape API に pool が存在しません。")
        for account in accounts:
            await _add_account_to_pool(pool, account)
        login_target = getattr(pool, "login_all", None)
    else:
        login_target = getattr(api, "login_all", None)
    if callable(login_target):
        login_result = login_target()
        if inspect.isawaitable(login_result):
            await login_result
    return api


def _coerce_datetime(value: object) -> datetime:
    """可能な限り *value* を `datetime` に変換する。"""

    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        text = value.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(text)
        except ValueError:
            pass
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    return datetime.now(tz=timezone.utc)


def _extract_content(tweet: object) -> str:
    """twscrape の Tweet から本文を取り出す。"""

    for attr in ("rawContent", "content", "text", "full_text"):
        value = getattr(tweet, attr, None)
        if isinstance(value, str) and value.strip():
            return value
    return ""


async def _collect_posts(query: str, limit: int) -> list[Post]:
    api = await _prepare_api()
    posts: list[Post] = []
    try:
        async for tweet in api.search(query):
            user = getattr(tweet, "user", None)
            if user is None:
                continue
            username = getattr(user, "username", "")
            tweet_id = getattr(tweet, "id", None)
            if not username or tweet_id is None:
                continue
            created_raw = getattr(tweet, "date", None)
            created_raw = created_raw or getattr(tweet, "created_at", None)
            posts.append(
                Post(
                    created_at=_coerce_datetime(created_raw),
                    username=username,
                    content=_extract_content(tweet),
                    url=f"https://x.com/{username}/status/{tweet_id}",
                )
            )
            if len(posts) >= limit:
                break
    finally:
        close = getattr(api, "close", None)
        if callable(close):
            result = close()
            if asyncio.iscoroutine(result):
                await result
    return posts


def fetch_posts(query: str, limit: int) -> list[Post]:
    """クエリに一致するポストを最大 *limit* 件取得して返します。"""

    try:
        return asyncio.run(_collect_posts(query, limit))
    except Exception as exc:  # pragma: no cover - runtime guard
        raise RuntimeError(f"twscrape の実行に失敗しました: {exc}") from exc


def format_post(post: Post, show_url: bool) -> Iterable[str]:
    """ポストを表示用の文字列に整形して返します。"""

    timestamp = post.created_at.strftime("%Y-%m-%d %H:%M")
    header = f"[{timestamp}] @{post.username}"
    yield f"{header}\n{post.content}"
    if show_url and post.url:
        yield post.url


def main(argv: Sequence[str] | None = None) -> None:
    """CLI のエントリーポイント。"""

    args = parse_args(argv)
    try:
        posts = fetch_posts(args.query, 5)
    except RuntimeError as exc:
        print(exc)
        return

    if not posts:
        print("条件に一致するポストは見つかりませんでした。")
        return

    for post in posts:
        for line in format_post(post, not args.no_url):
            print(line)
        print()


def run(argv: Sequence[str] | None = None) -> None:
    """`python main.py` で呼び出すためのラッパー。"""

    main(argv)


if __name__ == "__main__":
    run()
