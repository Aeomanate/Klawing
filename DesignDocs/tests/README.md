# Host-project tests

These checks depend on Klawing's current GDD/TDD content and therefore stay outside the reusable Aeo DesignFlow editor.

- [`test_browser.py`](test_browser.py) — browser integration against the actual GDD/TDD, review workflows, navigation, translation rendering, and generated layout. Requires Playwright Chromium.
- [`test_reading_progress.py`](test_reading_progress.py) — browser regressions for pure deletions, reorderings, additions, text edits, chapter renames, table-row changes, GDD/TDD paint-rule consistency, and diagram source/SVG consistency. Requires Playwright Chromium.
- [`validate_klawing.py`](validate_klawing.py) — Klawing-only formula, staged-soiling-index, and MathML presentation invariants.
- [`test_formula_inventory.py`](test_formula_inventory.py) — source-level regression checks for numbered formulas and dimensional conversions between GDD parameters and TDD coordinate units.
- [`test_issue_lifecycle.py`](test_issue_lifecycle.py) — retired question IDs, dangling cross-references, concrete parameter defaults, and blend-mode configuration.
- [`test_platform_input_contract.py`](test_platform_input_contract.py) — server-side input coalescing at fixed simulation ticks, normalized direction composition, analytic character damping, tick-boundary command acceptance, simultaneous character/platform command semantics, hidden-target aim-preview scope, and the distinction between TDD contracts and GDD parameters.

Run from the project root after building both documents:

```powershell
python editor/tools/build_docs.py
pytest -q tests/
python tests/validate_klawing.py
python tests/test_issue_lifecycle.py
python tests/test_browser.py
```
