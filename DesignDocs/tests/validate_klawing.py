#!/usr/bin/env python3
"""Validate Klawing-only mathematical and presentation invariants."""
from __future__ import annotations

import re
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
TDD_SOURCE = ROOT / "data" / "source" / "TDD.md"
GDD_SOURCE = ROOT / "data" / "source" / "GDD.md"
TDD_HTML = ROOT / "data" / "TDD.html"
CSS = ROOT / "editor" / "assets" / "css" / "design-docs.css"


def main() -> int:
    source = TDD_SOURCE.read_text(encoding="utf-8")
    tdd = source
    gdd = GDD_SOURCE.read_text(encoding="utf-8")
    html = BeautifulSoup(TDD_HTML.read_text(encoding="utf-8"), "html.parser")
    css = CSS.read_text(encoding="utf-8")
    errors: list[str] = []

    if "SoilingAfterOwnClean" in source or "SoilingAfterSelfShot" in source:
        if not re.search(r"Индекс этапа\s+<math[^>]*>.*?</math>.*?значения `0`, `1` и `2`.*?скалярных состоян", source, re.S):
            errors.append("Staged soiling states must define the complete scalar-state index domain i = 0, 1, 2.")
        if re.search(r"c_\{\text\{dirt\}\}\^\{\text\{(?:cln|ss)\}\}", source):
            errors.append("Soiling state labels must not be split-word superscript indices.")

    launch_formula = next((
        math for math in html.select("#doc-content math[display='block']")
        if math.find("annotation") and "lnch" in math.find("annotation").get_text()
    ), None)
    if not launch_formula:
        errors.append("The launch-speed rule must remain a standalone block MathML formula.")
    if not re.search(r"p\.math-equation math[^}]*font-size\s*:\s*3(?:\.0+)?em", css):
        errors.append("Standalone Klawing equations must use the enlarged 3x presentation scale.")
    if not re.search(r'table\[data-table-kind="symbols"\] math[^}]*font-size\s*:\s*1\.8em', css):
        errors.append("The mathematical symbol table must use enlarged inline notation.")

    if "C_{full,c}=A_{cur,c}-FullEnemyAreaTarget_c=0" not in tdd:
        errors.append("Fully enemy-painted cells must preserve exact area equality.")
    if "PlatformFullEnemyCellMovementFuelCost" not in gdd or "<mn>108</mn>" not in tdd:
        errors.append("Movement fuel cost for fully enemy-painted cells must be documented.")
    if "PlatformCellSplitStretchRatio" not in gdd or "PlatformCellMergeCompressionRatio" not in gdd:
        errors.append("Adaptive split/merge thresholds must be configurable.")
    if "TensionVisualIntensity_i=clamp" not in tdd or "<mn>111</mn>" not in tdd:
        errors.append("Anchor strain must be normalized into a bounded visual intensity.")
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print("Klawing-specific formula and notation checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
