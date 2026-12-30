"""Every standalone TDD equation must have one unique rendered number."""
from __future__ import annotations

import re
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_NUMBERS = set(range(1, 117)) - {15, 16}


def equation_number(formula) -> int | None:
    match = re.search(r"\((\d+)\)\s*$", formula.get("aria-label", ""))
    if match:
        return int(match.group(1))
    for row in formula.find_all("mrow"):
        children = [child for child in row.children
                    if getattr(child, "name", None) and child.name != "mspace"]
        if len(children) < 3:
            continue
        left, middle, right = children[-3:]
        if (left.name == "mo" and middle.name == "mn" and right.name == "mo"
                and left.get_text(strip=True) == "(" and right.get_text(strip=True) == ")"
                and middle.get_text(strip=True).isdecimal()):
            return int(middle.get_text(strip=True))
    return None


def test_every_tdd_block_formula_has_a_unique_number():
    document = BeautifulSoup(
        (ROOT / "data" / "TDD.html").read_text(encoding="utf-8"), "html.parser"
    )
    formulas = document.select('#doc-content math[display="block"]')
    assert formulas
    numbers = []
    for index, formula in enumerate(formulas, start=1):
        number = equation_number(formula)
        assert number is not None, f"Block formula {index} has no equation number: {formula}"
        assert number > 0
        numbers.append(number)
    assert len(numbers) == len(formulas)
    assert len(numbers) == len(set(numbers)), "Block formula numbers must be unique"
    assert set(numbers) == EXPECTED_NUMBERS


def test_every_block_formula_has_valid_mathml_structure():
    document = BeautifulSoup(
        (ROOT / "data" / "TDD.html").read_text(encoding="utf-8"), "html.parser"
    )
    formulas = document.select('#doc-content math[display="block"]')
    assert formulas
    for formula in formulas:
        assert formula.find("mrow") is not None
        semantics = formula.find("semantics", recursive=False)
        if semantics is not None:
            assert semantics.find("annotation", attrs={"encoding": "application/x-tex"}) is not None
        else:
            assert formula.get("aria-label")
