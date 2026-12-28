"""Structural checks for the rendered TDD equation inventory."""
import re
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]


def test_numbered_equations_render_with_unique_mathml_labels():
    document = BeautifulSoup((ROOT / "data" / "TDD.html").read_text(encoding="utf-8"), "html.parser")
    formulas = document.select('#doc-content math[display="block"]')
    numbers = []

    for formula in formulas:
        expression = formula.find("mrow")
        assert expression is not None
        label = formula.get("aria-label", "")
        match = re.search(r"\((\d+)\)\s*$", label)
        if match:
            numbers.append(int(match.group(1)))
            continue
        for row in formula.find_all("mrow"):
            children = [child for child in row.children if getattr(child, "name", None) and child.name != "mspace"]
            if len(children) >= 3:
                suffix = children[-3:]
                if (
                    [node.name for node in suffix] == ["mo", "mn", "mo"]
                    and suffix[0].get_text(strip=True) == "("
                    and suffix[2].get_text(strip=True) == ")"
                    and suffix[1].get_text(strip=True).isdecimal()
                ):
                    numbers.append(int(suffix[1].get_text(strip=True)))
                    break

    assert formulas
    assert numbers
    assert all(number > 0 for number in numbers)
    assert len(numbers) == len(set(numbers))
    assert min(numbers) == 1


def test_every_block_formula_has_valid_mathml_structure():
    document = BeautifulSoup((ROOT / "data" / "TDD.html").read_text(encoding="utf-8"), "html.parser")
    formulas = document.select('#doc-content math[display="block"]')
    assert formulas
    for formula in formulas:
        assert formula.find("mrow") is not None
        semantics = formula.find("semantics", recursive=False)
        if semantics is not None:
            assert semantics.find("annotation", attrs={"encoding": "application/x-tex"}) is not None
        else:
            assert formula.get("aria-label")
