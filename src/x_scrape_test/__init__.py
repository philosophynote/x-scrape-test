from __future__ import annotations

from typing import Sequence

from main import main as _main, run as _run

__all__ = ["main", "run"]


def main(argv: Sequence[str] | None = None) -> None:
    """Entry point used by `uv run x-scrape-test`."""

    _main(argv)


def run(argv: Sequence[str] | None = None) -> None:
    """Re-export of `main.run` for backwards compatibility."""

    _run(argv)
