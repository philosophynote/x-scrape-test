"""Unit tests for main module."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Mapping
from unittest.mock import MagicMock

import pytest

from main import (
    AccountCredentials,
    Post,
    _account_key,
    _account_suffixes,
    _coerce_datetime,
    _extract_content,
    _load_accounts_from_env,
    format_post,
    parse_args,
)


class TestParseArgs:
    """Tests for parse_args function."""

    def test_parse_args_basic(self) -> None:
        """Test basic argument parsing."""
        args = parse_args(["test query"])
        assert args.query == "test query"
        assert args.limit == 10
        assert args.no_url is False

    def test_parse_args_with_limit(self) -> None:
        """Test argument parsing with custom limit."""
        args = parse_args(["test query", "--limit", "20"])
        assert args.query == "test query"
        assert args.limit == 20

    def test_parse_args_with_no_url(self) -> None:
        """Test argument parsing with no-url flag."""
        args = parse_args(["test query", "--no-url"])
        assert args.query == "test query"
        assert args.no_url is True

    def test_parse_args_all_options(self) -> None:
        """Test argument parsing with all options."""
        args = parse_args(["python since:2024-01-01", "--limit", "5", "--no-url"])
        assert args.query == "python since:2024-01-01"
        assert args.limit == 5
        assert args.no_url is True


class TestAccountKey:
    """Tests for _account_key function."""

    def test_account_key_no_suffix(self) -> None:
        """Test account key generation without suffix."""
        key = _account_key("USERNAME", "")
        assert key == "TWSCRAPE_USERNAME"

    def test_account_key_with_suffix(self) -> None:
        """Test account key generation with suffix."""
        key = _account_key("USERNAME", "_2")
        assert key == "TWSCRAPE_USERNAME_2"

    def test_account_key_password(self) -> None:
        """Test account key generation for password."""
        key = _account_key("PASSWORD", "_BOT")
        assert key == "TWSCRAPE_PASSWORD_BOT"


class TestAccountSuffixes:
    """Tests for _account_suffixes function."""

    def test_account_suffixes_single(self) -> None:
        """Test suffix extraction with single account."""
        values = {"TWSCRAPE_USERNAME": "user1"}
        suffixes = _account_suffixes(values)
        assert suffixes == [""]

    def test_account_suffixes_multiple(self) -> None:
        """Test suffix extraction with multiple accounts."""
        values = {
            "TWSCRAPE_USERNAME": "user1",
            "TWSCRAPE_USERNAME_2": "user2",
            "TWSCRAPE_USERNAME_BOT": "user3",
        }
        suffixes = _account_suffixes(values)
        assert suffixes == ["", "_2", "_BOT"]

    def test_account_suffixes_empty(self) -> None:
        """Test suffix extraction with no accounts."""
        values: dict[str, str] = {}
        suffixes = _account_suffixes(values)
        assert suffixes == []

    def test_account_suffixes_other_keys(self) -> None:
        """Test suffix extraction ignores other keys."""
        values = {
            "TWSCRAPE_USERNAME": "user1",
            "TWSCRAPE_PASSWORD": "pass1",
            "OTHER_KEY": "value",
        }
        suffixes = _account_suffixes(values)
        assert suffixes == [""]


class TestLoadAccountsFromEnv:
    """Tests for _load_accounts_from_env function."""

    def test_load_single_account(self) -> None:
        """Test loading a single account."""
        values = {
            "TWSCRAPE_USERNAME": "testuser",
            "TWSCRAPE_PASSWORD": "testpass",
        }
        accounts = _load_accounts_from_env(values)
        assert len(accounts) == 1
        assert accounts[0].username == "testuser"
        assert accounts[0].password == "testpass"
        assert accounts[0].suffix == ""

    def test_load_multiple_accounts(self) -> None:
        """Test loading multiple accounts."""
        values = {
            "TWSCRAPE_USERNAME": "user1",
            "TWSCRAPE_PASSWORD": "pass1",
            "TWSCRAPE_USERNAME_2": "user2",
            "TWSCRAPE_PASSWORD_2": "pass2",
        }
        accounts = _load_accounts_from_env(values)
        assert len(accounts) == 2
        assert accounts[0].username == "user1"
        assert accounts[1].username == "user2"

    def test_load_account_with_email(self) -> None:
        """Test loading account with email."""
        values = {
            "TWSCRAPE_USERNAME": "testuser",
            "TWSCRAPE_PASSWORD": "testpass",
            "TWSCRAPE_EMAIL": "test@example.com",
        }
        accounts = _load_accounts_from_env(values)
        assert len(accounts) == 1
        assert accounts[0].email == "test@example.com"
        assert accounts[0].email_password == "testpass"

    def test_load_account_with_auth_token(self) -> None:
        """Test loading account with auth token."""
        values = {
            "TWSCRAPE_USERNAME": "testuser",
            "TWSCRAPE_AUTH_TOKEN": "token123",
        }
        accounts = _load_accounts_from_env(values)
        assert len(accounts) == 1
        assert accounts[0].auth_token == "token123"

    def test_load_account_with_cookies_json_object(self) -> None:
        """Test loading account with cookies as JSON object."""
        cookies_dict = {"session": "abc123", "csrf": "xyz789"}
        values = {
            "TWSCRAPE_USERNAME": "testuser",
            "TWSCRAPE_COOKIES_JSON": json.dumps(cookies_dict),
        }
        accounts = _load_accounts_from_env(values)
        assert len(accounts) == 1
        assert isinstance(accounts[0].cookies, Mapping)
        assert accounts[0].cookies == cookies_dict

    def test_load_account_with_cookies_json_string(self) -> None:
        """Test loading account with cookies as JSON string."""
        values = {
            "TWSCRAPE_USERNAME": "testuser",
            "TWSCRAPE_COOKIES_JSON": json.dumps("session=abc123; csrf=xyz789"),
        }
        accounts = _load_accounts_from_env(values)
        assert len(accounts) == 1
        assert isinstance(accounts[0].cookies, str)
        assert accounts[0].cookies == "session=abc123; csrf=xyz789"

    def test_load_account_invalid_cookies_json(self) -> None:
        """Test loading account with invalid cookies JSON."""
        values = {
            "TWSCRAPE_USERNAME": "testuser",
            "TWSCRAPE_COOKIES_JSON": "invalid json",
        }
        with pytest.raises(RuntimeError, match="COOKIES_JSON の解析に失敗しました"):
            _load_accounts_from_env(values)

    def test_load_account_no_username(self) -> None:
        """Test loading account without username."""
        values = {"TWSCRAPE_PASSWORD": "testpass"}
        accounts = _load_accounts_from_env(values)
        assert len(accounts) == 0


class TestCoerceDatetime:
    """Tests for _coerce_datetime function."""

    def test_coerce_datetime_from_datetime(self) -> None:
        """Test coercing datetime from datetime object."""
        dt = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        result = _coerce_datetime(dt)
        assert result == dt

    def test_coerce_datetime_from_iso_string(self) -> None:
        """Test coercing datetime from ISO string."""
        result = _coerce_datetime("2024-01-01T12:00:00+00:00")
        assert result == datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

    def test_coerce_datetime_from_iso_string_with_z(self) -> None:
        """Test coercing datetime from ISO string with Z suffix."""
        result = _coerce_datetime("2024-01-01T12:00:00Z")
        assert result == datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

    def test_coerce_datetime_from_timestamp_int(self) -> None:
        """Test coercing datetime from integer timestamp."""
        timestamp = 1704110400  # 2024-01-01 12:00:00 UTC
        result = _coerce_datetime(timestamp)
        assert result == datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

    def test_coerce_datetime_from_timestamp_float(self) -> None:
        """Test coercing datetime from float timestamp."""
        timestamp = 1704110400.5
        result = _coerce_datetime(timestamp)
        assert result == datetime(2024, 1, 1, 12, 0, 0, 500000, tzinfo=timezone.utc)

    def test_coerce_datetime_from_invalid_string(self) -> None:
        """Test coercing datetime from invalid string returns current time."""
        result = _coerce_datetime("invalid")
        assert isinstance(result, datetime)
        assert result.tzinfo == timezone.utc

    def test_coerce_datetime_from_none(self) -> None:
        """Test coercing datetime from None returns current time."""
        result = _coerce_datetime(None)
        assert isinstance(result, datetime)
        assert result.tzinfo == timezone.utc


class TestExtractContent:
    """Tests for _extract_content function."""

    def test_extract_content_raw_content(self) -> None:
        """Test extracting content from rawContent attribute."""
        tweet = MagicMock()
        tweet.rawContent = "This is the raw content"
        result = _extract_content(tweet)
        assert result == "This is the raw content"

    def test_extract_content_fallback_to_content(self) -> None:
        """Test extracting content falls back to content attribute."""
        tweet = MagicMock()
        del tweet.rawContent
        tweet.content = "This is the content"
        result = _extract_content(tweet)
        assert result == "This is the content"

    def test_extract_content_fallback_to_text(self) -> None:
        """Test extracting content falls back to text attribute."""
        tweet = MagicMock()
        del tweet.rawContent
        del tweet.content
        tweet.text = "This is the text"
        result = _extract_content(tweet)
        assert result == "This is the text"

    def test_extract_content_fallback_to_full_text(self) -> None:
        """Test extracting content falls back to full_text attribute."""
        tweet = MagicMock()
        del tweet.rawContent
        del tweet.content
        del tweet.text
        tweet.full_text = "This is the full text"
        result = _extract_content(tweet)
        assert result == "This is the full text"

    def test_extract_content_no_content(self) -> None:
        """Test extracting content when no valid attribute exists."""
        tweet = MagicMock()
        del tweet.rawContent
        del tweet.content
        del tweet.text
        del tweet.full_text
        result = _extract_content(tweet)
        assert result == ""

    def test_extract_content_empty_string(self) -> None:
        """Test extracting content when attributes are empty strings."""
        tweet = MagicMock()
        tweet.rawContent = ""
        tweet.content = "Valid content"
        result = _extract_content(tweet)
        assert result == "Valid content"


class TestFormatPost:
    """Tests for format_post function."""

    def test_format_post_with_url(self) -> None:
        """Test formatting post with URL."""
        post = Post(
            created_at=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            username="testuser",
            content="This is a test post",
            url="https://x.com/testuser/status/123456",
        )
        result = list(format_post(post, show_url=True))
        assert len(result) == 2
        assert result[0] == "[2024-01-01 12:00] @testuser\nThis is a test post"
        assert result[1] == "https://x.com/testuser/status/123456"

    def test_format_post_without_url(self) -> None:
        """Test formatting post without URL."""
        post = Post(
            created_at=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            username="testuser",
            content="This is a test post",
            url="https://x.com/testuser/status/123456",
        )
        result = list(format_post(post, show_url=False))
        assert len(result) == 1
        assert result[0] == "[2024-01-01 12:00] @testuser\nThis is a test post"

    def test_format_post_multiline_content(self) -> None:
        """Test formatting post with multiline content."""
        post = Post(
            created_at=datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            username="testuser",
            content="Line 1\nLine 2\nLine 3",
            url="https://x.com/testuser/status/123456",
        )
        result = list(format_post(post, show_url=True))
        assert len(result) == 2
        assert result[0] == "[2024-01-01 12:00] @testuser\nLine 1\nLine 2\nLine 3"


class TestAccountCredentials:
    """Tests for AccountCredentials dataclass."""

    def test_account_credentials_minimal(self) -> None:
        """Test creating AccountCredentials with minimal fields."""
        cred = AccountCredentials(username="testuser")
        assert cred.username == "testuser"
        assert cred.password is None
        assert cred.email is None
        assert cred.suffix == ""

    def test_account_credentials_full(self) -> None:
        """Test creating AccountCredentials with all fields."""
        cred = AccountCredentials(
            username="testuser",
            password="testpass",
            email="test@example.com",
            email_password="emailpass",
            phone="+1234567890",
            auth_token="token123",
            cookies={"session": "abc"},
            suffix="_2",
        )
        assert cred.username == "testuser"
        assert cred.password == "testpass"
        assert cred.email == "test@example.com"
        assert cred.email_password == "emailpass"
        assert cred.phone == "+1234567890"
        assert cred.auth_token == "token123"
        assert cred.cookies == {"session": "abc"}
        assert cred.suffix == "_2"


class TestPost:
    """Tests for Post dataclass."""

    def test_post_creation(self) -> None:
        """Test creating Post instance."""
        dt = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        post = Post(
            created_at=dt,
            username="testuser",
            content="Test content",
            url="https://x.com/testuser/status/123",
        )
        assert post.created_at == dt
        assert post.username == "testuser"
        assert post.content == "Test content"
        assert post.url == "https://x.com/testuser/status/123"
