"""Behavior tests for the issue lifecycle parser and structural validators."""
from validate_klawing import (
    issue_ids,
    issue_table_rows,
    markdown_table_rows,
    parse_issue_heading,
    validate_issue_references,
    validate_issue_table,
    validate_retired_registry,
)


def test_issue_heading_parser_extracts_identity_and_status():
    assert parse_issue_heading("### Проблема #17 · Управление рикошетом · Частично") == (
        17,
        "Управление рикошетом",
        "Частично",
    )


def test_issue_id_collection_ignores_plain_prose_references():
    source = """
# Gameplay
A reference to GDD #17 is not a card.
### Проблема #17 · Управление рикошетом · Частично
"""
    assert issue_ids(source) == {17}


def test_issue_reference_validator_ignores_unrelated_hash_numbers():
    errors = validate_issue_references(
        "Цветовой токен #123 — обычный текст; см. вопрос #18.",
        "",
        {17},
        set(),
        set(),
    )
    assert errors == ["GDD contains dangling issue reference 18"]


def test_markdown_table_parser_preserves_escaped_pipe_characters():
    assert list(markdown_table_rows(r"| **Обсуждение** | Абсолютное значение \\\|r\\\| в формуле. |")) == [
        ["**Обсуждение**", r"Абсолютное значение \\\|r\\\| в формуле."]
    ]


def test_issue_card_parser_accepts_blank_lines_between_schema_rows():
    source = [
        "### Проблема #17 · Synthetic issue · Частично",
        "| **Проблема** | Description |",
        "",
        "| **Вопрос** | Question |",
        "",
        "| **Обсуждение** | Discussion |",
        "",
        "| **Итог** | Outcome |",
    ]
    assert len(issue_table_rows(source, 0)) == 4


def test_markdown_table_parser_skips_separator_rows_and_preserves_cells():
    source = """
| **Проблема** | Concrete issue |
| --- | --- |
| **Вопрос** | A decision |
"""
    assert list(markdown_table_rows(source)) == [
        ["**Проблема**", "Concrete issue"],
        ["**Вопрос**", "A decision"],
    ]


def test_issue_card_validator_detects_missing_and_reordered_rows():
    malformed = [
        ["**Проблема**", "Description"],
        ["**Обсуждение**", "Discussion"],
        ["**Вопрос**", "Question"],
        ["**Итог**", "Outcome"],
    ]
    errors = validate_issue_table(malformed)
    assert errors == ["issue rows must follow Problem, Question, Discussion, Outcome order"]


def test_retired_registry_validator_detects_duplicate_and_reused_ids():
    registry = {
        "format": "klawing-retired-questions",
        "schemaVersion": 1,
        "questions": [
            {"id": 7, "documentId": "gdd", "reason": "reason", "replacement": "rule", "retiredIn": "2.0.0"},
            {"id": 7, "documentId": "tdd", "reason": "reason", "replacement": "rule", "retiredIn": "2.0.0"},
        ],
    }
    errors = validate_retired_registry(registry, {7})
    assert "retired question IDs must be unique" in errors
    assert "retired issue IDs are reused as active cards: [7]" in errors
