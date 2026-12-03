"""Run the Ham Radio Lookup terminal search."""

from __future__ import annotations

import sys

from ham_query_tui.app import HamQueryApp
from ham_query_tui.config import ConfigError, build_config


def main(argv: list[str] | None = None) -> int:
    try:
        config = build_config(argv)
    except ConfigError as exc:
        print(f"ham-query-tui: {exc}", file=sys.stderr)
        return 2
    HamQueryApp(config).run()
    return 0


def console_main() -> None:
    sys.exit(main())


if __name__ == "__main__":
    console_main()
