# Host-project tests

These checks depend on Klawing's current GDD/TDD data and stay outside the reusable Aeo DesignFlow editor.

- test_browser.py — browser integration for navigation, review creation, reading progress, translation rendering, and generated layout.
- test_reading_progress.py — behavior regressions for paragraph/table-row progress, edits, deletions, reordering, chapter isolation, and concurrent saves.
- validate_klawing.py — structural validation of issue cards, retired IDs, cross-references, and tester/technical parameter-table schemas. It does not assert prose phrases or literal parameter mentions.
- test_issue_lifecycle.py — unit tests for issue-heading, Markdown-table, and retired-registry parsers using isolated fixtures.
- test_formula_inventory.py — rendered MathML structure, unique numbering for every block formula, and intentional equation-number gaps.
- test_generated_diagrams.py — JSON scene reproducibility, document references, and five numeric geometry invariants.
- test_state_diagrams.py — Mermaid parser behavior and independent XML validation of shipped SVG assets.
- test_source_citations.py — bibliography and citation-link integrity.

The former platform-input, projectile/blob terminology, and poison-marker source-presence tests were removed: they asserted literal prose presence rather than exercising behavior. Their unresolved specifications remain in the GDD/TDD review and quality backlog.

Run from the project root after building both documents:

```powershell
python editor/tools/build_docs.py
pytest -q tests/
python tests/validate_klawing.py
python tests/test_browser.py
```
