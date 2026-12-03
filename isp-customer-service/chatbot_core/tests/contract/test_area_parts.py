"""Every diagnosis module says which part of the area it tests (`-m analysis`, `-m solution`)."""

import re
from pathlib import Path

import pytest

from tests.function_report import PART_MARKS

FUNCTION = "Testų grupės"
MODULES = sorted((Path(__file__).parents[1] / "diagnosis").glob("test_*.py"))


@pytest.mark.parametrize("path", MODULES, ids=lambda p: p.stem)
def test_diagnosis_module_names_its_part(path):
    line = re.search(r"^PART_OF_AREA = \((.+)\)$", path.read_text(encoding="utf-8"), re.M)
    assert line, "add PART_OF_AREA"
    assert set(re.findall(r'"(\w+)"', line[1])) <= set(PART_MARKS)
