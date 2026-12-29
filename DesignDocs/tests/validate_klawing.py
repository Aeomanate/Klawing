"""Validate document schemas and cross-reference integrity without prose-presence tests."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GDD = ROOT / "data" / "source" / "GDD.md"
TDD = ROOT / "data" / "source" / "TDD.md"
REGISTRY = ROOT / "data" / "reviews" / "retired_questions.json"
ISSUE_LABELS = ("Проблема", "Вопрос", "Обсуждение", "Итог")
TICK = chr(96)


def parse_issue_heading(line: str):
    match = re.match(r"^### Проблема #(\d+)\s+·\s+(.+?)\s+·\s+(Отсутствует|Частично|Решено)\s*$", line)
    if not match:
        return None
    return int(match.group(1)), match.group(2).strip(), match.group(3)


def issue_ids(source: str) -> set[int]:
    return {parsed[0] for line in source.splitlines() if (parsed := parse_issue_heading(line)) is not None}


def parse_table_row(line: str):
    value = line.strip()
    if not value.startswith("|"):
        return None
    value = value[1:]
    if value.endswith("|"):
        backslashes = len(value[:-1]) - len(value[:-1].rstrip("\\"))
        if backslashes % 2 == 0:
            value = value[:-1]
    cells = []
    current = []
    escaped = False
    for character in value:
        if character == "|" and not escaped:
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(character)
        if character == "\\" and not escaped:
            escaped = True
        else:
            escaped = False
    cells.append("".join(current).strip())
    if cells and all(set(cell) <= {"-", ":", " "} for cell in cells):
        return None
    return cells


def markdown_table_rows(source: str):
    for line in source.splitlines():
        cells = parse_table_row(line)
        if cells is not None:
            yield cells


def issue_table_rows(lines: list[str], heading_index: int) -> list[list[str]]:
    rows = []
    for line in lines[heading_index + 1:]:
        if not line.strip():
            continue
        cells = parse_table_row(line)
        if cells is None:
            if line.strip().startswith("|"):
                continue
            if rows:
                break
            continue
        rows.append(cells)
    return rows


def validate_issue_table(rows: list[list[str]]) -> list[str]:
    errors = []
    if len(rows) != 4:
        errors.append(f"expected four issue rows, got {len(rows)}")
    if any(len(row) != 2 for row in rows):
        errors.append("each issue row must have exactly two cells")
    labels = [row[0].strip("* ").strip() for row in rows if row]
    if labels != list(ISSUE_LABELS):
        errors.append("issue rows must follow Problem, Question, Discussion, Outcome order")
    return errors


def validate_issue_document(source: str, name: str) -> list[str]:
    errors = []
    lines = source.splitlines()
    seen = set()
    for index, line in enumerate(lines):
        if not line.startswith("### Проблема #"):
            continue
        parsed = parse_issue_heading(line)
        if parsed is None:
            errors.append(f"{name}:{index + 1}: malformed issue heading")
            continue
        issue_id, title, status = parsed
        if issue_id in seen:
            errors.append(f"{name}:{index + 1}: duplicate issue ID {issue_id}")
        seen.add(issue_id)
        if not title:
            errors.append(f"{name}:{index + 1}: empty issue title")
        if status == "Решено":
            errors.append(f"{name}:{index + 1}: resolved issue must be retired, not displayed")
        errors.extend(f"{name}:{index + 1}: {problem}" for problem in validate_issue_table(issue_table_rows(lines, index)))
    return errors


def validate_retired_registry(registry: dict, active_ids: set[int]) -> list[str]:
    errors = []
    if registry.get("format") != "klawing-retired-questions" or registry.get("schemaVersion") != 1:
        errors.append("retired-question registry schema is unsupported")
    retired = registry.get("questions")
    if not isinstance(retired, list):
        return errors + ["retired-question registry must contain a questions array"]
    ids = []
    for item in retired:
        if not isinstance(item, dict) or not isinstance(item.get("id"), int):
            errors.append("each retired question must be an object with an integer ID")
            continue
        ids.append(item["id"])
        if item.get("documentId") not in {"gdd", "tdd"}:
            errors.append(f"retired question {item['id']} has an invalid document ID")
        if not all(item.get(field) for field in ("reason", "replacement", "retiredIn")):
            errors.append(f"retired question {item['id']} lacks retirement metadata")
    if len(ids) != len(set(ids)):
        errors.append("retired question IDs must be unique")
    reused = set(ids) & active_ids
    if reused:
        errors.append(f"retired issue IDs are reused as active cards: {sorted(reused)}")
    return errors


def section_table_rows(source: str, heading: str):
    active = False
    for line in source.splitlines():
        if line.startswith(heading):
            active = True
            continue
        if active and line.startswith("## ") and not line.startswith(heading):
            break
        if active:
            cells = parse_table_row(line)
            if cells is not None:
                yield cells


def validate_gdd_parameters(source: str) -> tuple[list[str], set[str]]:
    errors = []
    keys = set()
    headers = None
    tables = 0
    for row in section_table_rows(source, "## Параметры игры"):
        if len(row) != 9:
            errors.append(f"GDD parameter row has {len(row)} columns; expected 9")
            continue
        if row[0].strip("* ") == "Параметр" and row[1].strip("* ") == "JSON key":
            if headers is None:
                headers = row
            elif row != headers:
                errors.append("GDD parameter tables use inconsistent column schemas")
            tables += 1
            continue
        value_cell = row[1]
        if len(value_cell) < 2 or value_cell[0] != TICK or value_cell[-1] != TICK:
            continue
        key = value_cell[1:-1]
        if key in keys:
            errors.append(f"duplicate tester-facing parameter key: {key}")
        keys.add(key)
        value = row[3].strip()
        if not value or value in {"—", "-"}:
            errors.append(f"parameter {key} has no concrete default")
        if not row[4].strip() or row[4].strip() in {"—", "-"}:
            errors.append(f"parameter {key} has no allowed range")
        if row[5] not in {"Сервер", "Клиент"}:
            errors.append(f"parameter {key} has an invalid authority")
        if row[6] not in {"Старт", "Матч"}:
            errors.append(f"parameter {key} has an invalid lifecycle")
    if tables == 0:
        errors.append("GDD contains no nine-column tester-parameter table")
    return errors, keys


def validate_tdd_parameters(source: str, gdd_keys: set[str]) -> list[str]:
    errors = []
    for row in section_table_rows(source, "## Технические параметры реализации"):
        if len(row) < 3 or "Параметр" in row[0]:
            continue
        baseline = row[2].strip()
        if not baseline or baseline in {"—", "-"}:
            errors.append(f"TDD implementation parameter has no concrete baseline: {row[0]}")
        match = re.search(r"\*\*([^*]+)\*\*", row[0])
        if match and match.group(1) in gdd_keys:
            errors.append(f"TDD duplicates tester-facing GDD parameter: {match.group(1)}")
    return errors


def validate_issue_references(gdd: str, tdd: str, active_gdd: set[int], active_tdd: set[int], retired: set[int]) -> list[str]:
    errors = []
    active = active_gdd | active_tdd
    for name, source in (("GDD", gdd), ("TDD", tdd)):
        for match in re.finditer(r"(?:вопрос(?:е|у)?|проблем(?:а|е|у))\s+#?(\d+)\b", source, re.IGNORECASE):
            issue_id = int(match.group(1))
            if issue_id in retired:
                errors.append(f"{name} references retired issue ID {issue_id}")
            elif issue_id not in active:
                errors.append(f"{name} contains dangling issue reference {issue_id}")
        for match in re.finditer(r"\bGDD\s+#?(\d+)\b", source):
            if int(match.group(1)) not in active_gdd:
                errors.append(f"{name} references missing GDD issue {match.group(1)}")
        for match in re.finditer(r"\bTDD\s+#?(\d+)\b", source):
            if int(match.group(1)) not in active_tdd:
                errors.append(f"{name} references missing TDD issue {match.group(1)}")
    return errors


def run() -> None:
    gdd = GDD.read_text(encoding="utf-8")
    tdd = TDD.read_text(encoding="utf-8")
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    gdd_ids = issue_ids(gdd)
    tdd_ids = issue_ids(tdd)
    active_ids = gdd_ids | tdd_ids
    errors = []
    errors.extend(validate_issue_document(gdd, "GDD"))
    errors.extend(validate_issue_document(tdd, "TDD"))
    errors.extend(validate_retired_registry(registry, active_ids))
    retired_ids = {item["id"] for item in registry.get("questions", []) if isinstance(item, dict) and isinstance(item.get("id"), int)}
    errors.extend(validate_issue_references(gdd, tdd, gdd_ids, tdd_ids, retired_ids))
    parameter_errors, gdd_keys = validate_gdd_parameters(gdd)
    errors.extend(parameter_errors)
    errors.extend(validate_tdd_parameters(tdd, gdd_keys))
    if errors:
        raise SystemExit("\n".join(errors))
    print("Document structure, issue lifecycle, references, and parameter schemas passed.")


if __name__ == "__main__":
    run()
