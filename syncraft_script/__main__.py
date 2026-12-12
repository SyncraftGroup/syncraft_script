"""Tiny command-line helper: ``python -m syncraft_script status``."""

from __future__ import annotations

import json
import sys

from . import Server, _t


def main() -> int:
    server = Server()
    if len(sys.argv) == 1 or sys.argv[1] == "status":
        print(json.dumps(server.status(), indent=2, ensure_ascii=False))
        return 0
    if sys.argv[1] == "logs":
        count = int(sys.argv[2]) if len(sys.argv) > 2 else 50
        print("\n".join(server.logs(count)))
        return 0
    if sys.argv[1] == "command":
        if len(sys.argv) < 3:
            print(
                _t(
                    "usage: python -m syncraft_script command <line>",
                    "用法：python -m syncraft_script command <指令>",
                ),
                file=sys.stderr,
            )
            return 2
        output = server.command(" ".join(sys.argv[2:]))
        if output:
            print(output)
        return 0
    print(
        _t(
            "usage: python -m syncraft_script [status|logs [n]|command <line>]",
            "用法：python -m syncraft_script [status|logs [n]|command <指令>]",
        ),
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
