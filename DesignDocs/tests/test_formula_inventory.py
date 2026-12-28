"""Structural checks for the rendered TDD equation inventory."""
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]


def test_numbered_equations_render_as_unique_contiguous_mathml_blocks():
    document = BeautifulSoup((ROOT / "data" / "TDD.html").read_text(encoding="utf-8"), "html.parser")
    formulas = document.select('#doc-content math[display="block"]')
    numbers = []

    for formula in formulas:
        semantics = formula.find("semantics", recursive=False)
        assert semantics is not None
        assert semantics.find("annotation", attrs={"encoding": "application/x-tex"}) is not None
        expression = semantics.find("mrow", recursive=False)
        assert expression is not None
        children = [child for child in expression.children if getattr(child, "name", None)]
        if len(children) >= 3:
            suffix = children[-3:]
            if [node.name for node in suffix] == ["mo", "mn", "mo"] and [node.get_text(strip=True) for node in suffix] == ["(", suffix[1].get_text(strip=True), ")"]:
                number = suffix[1].get_text(strip=True)
                if number.isdecimal():
                    numbers.append(int(number))

    assert numbers == list(range(1, 117))


def test_every_block_formula_has_valid_mathml_structure():
    document = BeautifulSoup((ROOT / "data" / "TDD.html").read_text(encoding="utf-8"), "html.parser")
    formulas = document.select('#doc-content math[display="block"]')
    assert formulas
    for formula in formulas:
        assert formula.find("semantics", recursive=False) is not None
        assert formula.find("mrow") is not None
        assert formula.find("annotation", attrs={"encoding": "application/x-tex"}) is not None
