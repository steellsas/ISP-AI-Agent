"""Files that parallel tasks append to: each one still parses and no ID repeats.

Two tasks adding golden cases at the end of the same file, or a row to the task table, meet in a
merge conflict; a hand resolution can interleave both sides (the golden file stopped parsing on
`develop`, and a task row was left twice). Only the eval reads the golden files, so nothing else
would notice.
"""

import json
import re
from pathlib import Path

import pytest

FUNCTION = "Duomenų failai po sujungimo"

ROOT = Path(__file__).resolve().parents[3]
GOLDEN = sorted((ROOT / "chatbot_core/src/agent/eval/perception").glob("cases*.json"))
TASKS = ROOT / "docs/tasks/README.md"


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


def test_each_task_has_one_row():
    rows = re.findall(r"^\| (T\d+) \|", TASKS.read_text(encoding="utf-8"), flags=re.M)
    assert rows
    repeated = sorted({t for t in rows if rows.count(t) > 1})
    assert not repeated, f"docs/tasks/README.md: tasks listed twice {repeated}"
