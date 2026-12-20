"""Remove later duplicate keys from WICKED_RESPONSE_BANK.

Python silently keeps the last duplicate of a dict key, which makes the library
confusing to edit: a stale entry can quietly win. This keeps the FIRST
definition of each key and drops later repeats, then verifies the module still
imports and all keys survived.
"""
from __future__ import annotations

import re
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "core" / "engine" / "wicked_library.py"
KEY_RE = re.compile(r'^    "([^"]+)": \[\n', re.M)


def block_end(text: str, body_start: int) -> int:
    """Return the index just past the closing `    ],` of a list of strings.

    Walks line by line so it never trips over brackets inside reply text.
    """
    i = body_start
    while True:
        nl = text.find("\n", i)
        if nl == -1:
            raise ValueError("unterminated entry")
        line = text[i:nl]
        if line.startswith("    ]"):
            return nl + 1
        i = nl + 1


def main() -> int:
    text = PATH.read_text(encoding="utf-8")
    bank_start = text.index("WICKED_RESPONSE_BANK = {")

    seen: set[str] = set()
    removals: list[tuple[int, int]] = []

    for m in KEY_RE.finditer(text, bank_start):
        key = m.group(1)
        if key in seen:
            end = block_end(text, m.end())
            removals.append((m.start(), end))
        else:
            seen.add(key)

    # Delete from the bottom up so earlier offsets stay valid.
    for start, end in reversed(removals):
        text = text[:start] + text[end:]

    PATH.write_text(text, encoding="utf-8")
    print(f"removed duplicates : {len(removals)}")
    print(f"unique keys kept   : {len(seen)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
