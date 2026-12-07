"""Where the engine still reads caller text (D-29) — a count per file under `decide/`.

A text place is a source line that matches raw text or a vocabulary: `.lower()`, `vocab(`,
`vocab_map(`, `re.` calls, `startswith(`, the text detectors (`detect_*`, `is_real_question`,
`is_bare_negation`, `is_backchannel`, …) and `in low…` substring checks. Comments and docstrings
are not counted. The number is a trend measure, not a proof: it must fall with every task that
moves a question into `agent/understanding/` (T20, T21, N2–N4) and reach 0 in N4.

    uv run python scripts/understanding_inventory.py            # per file, decide/ only
    uv run python scripts/understanding_inventory.py --lines    # every place with its line
    uv run python scripts/understanding_inventory.py --path chatbot_core/src/agent/closing.py
"""

from __future__ import annotations

import argparse
import io
import re
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECIDE = ROOT / "chatbot_core" / "src" / "agent" / "decide"

PATTERNS = [
    r"\.lower\(\)",
    r"\.casefold\(\)",
    r"\bvocab(?:_map)?\(",
    r"\bre\.(?:search|match|fullmatch|findall|finditer|sub|split|compile)\(",
    r"_RE\.(?:search|match|findall|sub)\(",
    r"\.startswith\(",
    r"\bdetect_\w+\(",
    r"\bis_(?:real_question|bare_negation|backchannel)\(",
    r"\bsays_same_number\(",
    r"\btoken_overlap\(",
    r"\bin\s+low\w*\b",
    r"\b_fold\(",
]
_MATCH = re.compile("|".join(f"(?:{p})" for p in PATTERNS))
# A flag read from the environment is not caller text.
_NOT_TEXT = re.compile(r"\bos\.(?:getenv|environ)\b")


def _code_lines(source: str) -> dict[int, str]:
    """The source lines with comments and docstrings blanked out."""
    lines = source.splitlines()
    blank: set[int] = set()
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError):
        tokens = []
    previous = None
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            row, col = tok.start
            lines[row - 1] = lines[row - 1][:col]
        elif tok.type == tokenize.STRING and (
            previous is None or previous.type in (tokenize.INDENT, tokenize.NEWLINE, tokenize.NL)
        ):
            blank.update(range(tok.start[0], tok.end[0] + 1))
        if tok.type not in (tokenize.NL, tokenize.COMMENT):
            previous = tok
    return {i + 1: line for i, line in enumerate(lines) if i + 1 not in blank}


def places(path: Path) -> list[tuple[int, str]]:
    """Every (line number, code) in the file that reads text."""
    found = []
    for number, line in _code_lines(path.read_text(encoding="utf-8")).items():
        if _MATCH.search(line) and not _NOT_TEXT.search(line):
            found.append((number, line.strip()))
    return found


def inventory(paths: list[Path]) -> dict[Path, list[tuple[int, str]]]:
    files: list[Path] = []
    for path in paths:
        files.extend(sorted(path.rglob("*.py")) if path.is_dir() else [path])
    return {f: places(f) for f in files}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--path", action="append", type=Path, help="file or folder (default decide/)"
    )
    parser.add_argument("--lines", action="store_true", help="print every place")
    args = parser.parse_args(argv)
    found = inventory([p.resolve() for p in args.path] if args.path else [DECIDE])
    total = 0
    for path, hits in sorted(found.items(), key=lambda kv: -len(kv[1])):
        if not hits:
            continue
        total += len(hits)
        print(f"{len(hits):5d}  {path.relative_to(ROOT).as_posix()}")
        if args.lines:
            for number, code in hits:
                print(f"       {number:5d}: {code[:110]}")
    print(f"{total:5d}  total")
    return 0


if __name__ == "__main__":
    sys.exit(main())
