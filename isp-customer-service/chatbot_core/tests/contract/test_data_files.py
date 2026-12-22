"""Files that parallel tasks append to: each one still parses and no ID repeats.

Two tasks adding golden cases at the end of the same file, or a row to the task table or STATUS,
meet in a merge conflict; a hand resolution can interleave both sides (the golden file stopped
parsing on `develop`, and task and STATUS rows were left twice). Only the eval reads the golden
files, so nothing else would notice. The table check is `scripts/check_doc_tables.py`, which the
pre-commit hook `doc-table-keys` also runs.
"""

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

FUNCTION = "Duomenų failai po sujungimo"

ROOT = Path(__file__).resolve().parents[3]
GOLDEN = sorted((ROOT / "chatbot_core/src/agent/eval/perception").glob("cases*.json"))
TASKS = ROOT / "docs/tasks/README.md"
STATUS = ROOT / "docs/STATUS.md"

_spec = importlib.util.spec_from_file_location(
    "check_doc_tables", ROOT / "scripts" / "check_doc_tables.py"
)
check = importlib.util.module_from_spec(_spec)
sys.modules["check_doc_tables"] = check
_spec.loader.exec_module(check)


def _cases(data):
    if isinstance(data, dict):
        return data.get("cases") or []
    return data


@pytest.mark.parametrize("path", GOLDEN, ids=lambda p: p.name)
def test_a_golden_file_parses_and_its_ids_are_unique(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    ids = [c["id"] for c in _cases(data) if isinstance(c, dict) and "id" in c]
    repeated = sorted({i for i in ids if ids.count(i) > 1})
    assert not repeated, f"{path.name}: repeated ids {repeated}"


def test_golden_files_are_found():
    assert GOLDEN


def test_the_task_list_has_task_rows():
    assert re.findall(r"^\| (T\d+) \|", TASKS.read_text(encoding="utf-8"), flags=re.M)


@pytest.mark.parametrize("path", [TASKS, STATUS], ids=lambda p: p.relative_to(ROOT).as_posix())
def test_each_table_row_key_appears_once(path):
    repeated = check.repeated_keys(path.read_text(encoding="utf-8"))
    rel = path.relative_to(ROOT).as_posix()
    assert not repeated, "\n".join(
        f"{rel}:{line}: repeated key '{key}' (first at line {first})"
        for line, key, first in repeated
    )
