"""Structural checks for the rendered TDD equation inventory."""
import re
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]


def test_numbered_equations_render_as_unique_contiguous_mathml_blocks():
    document = BeautifulSoup((ROOT / "data" / "TDD.html").read_text(encoding="utf-8"), "html.parser")
    formulas = document.select('#doc-content math[display="block"]')
    numbers = []

    for formula in formulas:
        expression = formula.find("mrow")
        assert expression is not None
        label = formula.get("aria-label", "")
        match = re.search(r"\\((\\d+)\\)\\s*$", label)
        if match:
            numbers.append(int(match.group(1)))

    assert numbers == list(range(1, 117))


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
