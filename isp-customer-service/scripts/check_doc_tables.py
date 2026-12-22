"""Check that no markdown table in the task list or STATUS repeats a row key.

Parallel tasks append rows to `docs/tasks/README.md` and `docs/STATUS.md`; a merge of two
clean branches can leave the same row twice. The key is the first cell of a row (the task ID
in the task list, the area name in STATUS) and must be unique within its table.

Usage: python scripts/check_doc_tables.py [FILE ...]
With no files the two default documents are checked.
Exit codes: 0 no repeated keys, 1 a key repeats (file:line printed), 2 a file is missing.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FILES = (ROOT / "docs/tasks/README.md", ROOT / "docs/STATUS.md")

_FENCE = re.compile(r"^\s*(```|~~~)")
_SEPARATOR = re.compile(r"^\s*\|[\s:|-]*-[\s:|-]*\|?\s*$")


def _key(row: str) -> str:
    cell = row.strip()[1:].split("|", 1)[0].strip()
    if len(cell) > 4 and cell.startswith("**") and cell.endswith("**"):
        cell = cell[2:-2].strip()
    return cell


def repeated_keys(text: str) -> list[tuple[int, str, int]]:
    """Return (line, key, first line) for every row whose key already appeared in its table."""
    found: list[tuple[int, str, int]] = []
    seen: dict[str, int] = {}
    in_table = False
    fence: str | None = None
    for number, line in enumerate(text.splitlines(), start=1):
        opened = _FENCE.match(line)
        if fence is not None:
            if opened and opened.group(1) == fence:
                fence = None
            continue
        if opened:
            fence = opened.group(1)
            in_table = False
            continue
        if not line.lstrip().startswith("|"):
            in_table = False
            continue
        if not in_table:
            in_table = True
            seen = {}
            continue
        if _SEPARATOR.match(line):
            continue
        key = _key(line)
        if not key:
            continue
        if key in seen:
            found.append((number, key, seen[key]))
        else:
            seen[key] = number
    return found


def _display(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    paths = [Path(a) for a in args] or list(DEFAULT_FILES)
    status = 0
    for path in paths:
        if not path.is_file():
            print(f"{_display(path)}: file not found", file=sys.stderr)
            return 2
        for number, key, first in repeated_keys(path.read_text(encoding="utf-8")):
            print(f"{_display(path)}:{number}: repeated key '{key}' (first at line {first})")
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
