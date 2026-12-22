"""The repeated-row check for doc tables (scripts/check_doc_tables.py) and its pre-commit hook:
what counts as a repeated key, what it must still let through, and which commits run it."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest
import yaml

FUNCTION = "Duomenų failai po sujungimo"

_SERVICE = Path(__file__).resolve().parents[3]
_REPO = _SERVICE.parent
_spec = importlib.util.spec_from_file_location(
    "check_doc_tables", _SERVICE / "scripts" / "check_doc_tables.py"
)
check = importlib.util.module_from_spec(_spec)
sys.modules["check_doc_tables"] = check
_spec.loader.exec_module(check)


def _table(*rows: str) -> list[str]:
    return ["| ID | Name |", "|---|---|", *rows]


def _text(*lines: str) -> str:
    return "\n".join(lines) + "\n"


class TestARepeatedKeyIsFound:
    def test_the_same_key_twice_in_one_table(self):
        text = _text(*_table("| T01 | a |", "| T02 | b |", "| T01 | c |"))
        assert check.repeated_keys(text) == [(5, "T01", 3)]

    def test_every_repeat_is_listed(self):
        text = _text(*_table("| T01 | a |", "| T01 | b |", "| T01 | c |"))
        assert check.repeated_keys(text) == [(4, "T01", 3), (5, "T01", 3)]

    def test_bold_and_plain_keys_are_the_same_key(self):
        text = _text(*_table("| **Understanding** | a |", "| Understanding | b |"))
        assert check.repeated_keys(text) == [(4, "Understanding", 3)]

    def test_spacing_around_the_key_does_not_hide_it(self):
        text = _text(*_table("|T01| a |", "|  T01  | b |"))
        assert check.repeated_keys(text) == [(4, "T01", 3)]

    def test_a_table_after_a_code_block_is_checked_again(self):
        text = _text("```", "| x |", "```", *_table("| T01 | a |", "| T01 | b |"))
        assert check.repeated_keys(text) == [(7, "T01", 6)]


class TestWhatIsNotARepeat:
    def test_the_same_key_in_two_tables(self):
        text = _text(*_table("| T01 | a |"), "", *_table("| T01 | b |"))
        assert check.repeated_keys(text) == []

    def test_tables_split_by_a_text_line(self):
        text = _text(*_table("| T01 | a |"), "Some text.", *_table("| T01 | b |"))
        assert check.repeated_keys(text) == []

    def test_a_header_with_the_same_first_cell_as_a_row(self):
        text = _text("| ID | Name |", "|---|---|", "| ID | a |")
        assert check.repeated_keys(text) == []

    @pytest.mark.parametrize("separator", ["|---|---|", "|:--|--:|", "| :---: | --- |"])
    def test_separator_rows_are_skipped(self, separator):
        text = _text("| ID | Name |", separator, "| T01 | a |", separator)
        assert check.repeated_keys(text) == []

    def test_an_empty_first_cell_twice(self):
        text = _text(*_table("|  | a |", "| | b |", "| T01 | c |"))
        assert check.repeated_keys(text) == []

    @pytest.mark.parametrize("fence", ["```", "```markdown", "~~~"])
    def test_a_table_inside_a_code_block(self, fence):
        close = fence[:3]
        text = _text(fence, *_table("| T01 | a |", "| T01 | b |"), close)
        assert check.repeated_keys(text) == []

    def test_a_tilde_line_does_not_close_a_backtick_block(self):
        text = _text("```", "~~~", *_table("| T01 | a |", "| T01 | b |"), "```")
        assert check.repeated_keys(text) == []

    def test_no_tables_at_all(self):
        assert check.repeated_keys("# Title\n\nText only.\n") == []


class TestTheCommandLine:
    def test_a_clean_file_exits_zero(self, tmp_path, capsys):
        doc = tmp_path / "clean.md"
        doc.write_text(_text(*_table("| T01 | a |", "| T02 | b |")), encoding="utf-8")
        assert check.main([str(doc)]) == 0
        assert capsys.readouterr().out == ""

    def test_a_repeat_exits_one_and_names_file_line_and_key(self, tmp_path, capsys):
        doc = tmp_path / "dup.md"
        doc.write_text(_text(*_table("| T36 | a |", "| T36 | b |")), encoding="utf-8")
        assert check.main([str(doc)]) == 1
        out = capsys.readouterr().out
        assert f"{doc}:4: repeated key 'T36' (first at line 3)" in out

    def test_a_missing_file_exits_two(self, tmp_path, capsys):
        assert check.main([str(tmp_path / "gone.md")]) == 2
        assert "file not found" in capsys.readouterr().err

    def test_no_arguments_checks_the_task_list_and_status(self):
        assert [p.relative_to(_SERVICE).as_posix() for p in check.DEFAULT_FILES] == [
            "docs/tasks/README.md",
            "docs/STATUS.md",
        ]


def _hook() -> dict:
    config = yaml.safe_load((_REPO / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    hooks = [h for repo in config["repos"] for h in repo["hooks"] if h["id"] == "doc-table-keys"]
    assert len(hooks) == 1
    return hooks[0]


class TestTheHook:
    def test_it_runs_the_script_on_the_default_files(self):
        hook = _hook()
        assert hook["entry"].endswith("isp-customer-service/scripts/check_doc_tables.py")
        assert hook["pass_filenames"] is False

    @pytest.mark.parametrize(
        "path",
        [
            "isp-customer-service/docs/STATUS.md",
            "isp-customer-service/docs/tasks/README.md",
            "isp-customer-service/docs/design/POKALBIO_SUTARTIS.md",
        ],
    )
    def test_it_runs_when_a_doc_changes(self, path):
        assert re.search(_hook()["files"], path)

    @pytest.mark.parametrize(
        "path",
        [
            "isp-customer-service/chatbot_core/src/agent/graph.py",
            "isp-customer-service/docs/data.yaml",
            "isp-customer-service/CLAUDE.md",
            "isp-customer-service/scripts/check_doc_tables.py",
            "README.md",
            ".pre-commit-config.yaml",
        ],
    )
    def test_it_does_not_run_for_other_files(self, path):
        assert not re.search(_hook()["files"], path)
