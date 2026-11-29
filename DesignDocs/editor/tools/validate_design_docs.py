#!/usr/bin/env python3
"""Validate a DesignDocs project instance using only its manifest and shared rules."""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
from markdown_source import load_source, main_content
from reviews.store import load_reviews, review_state_hash
from runtime.project_paths import EDITOR_ROOT, resolve_project_root

try:
    ROOT = resolve_project_root()
except FileNotFoundError:
    ROOT = None
DATA_ROOT = ROOT / "data" if ROOT else None
ERRORS: list[str] = []
WARNINGS: list[str] = []


def fail(message: str) -> None:
    ERRORS.append(message)


def norm(node) -> str:
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip() if node else ""


def math_source(math_node) -> str:
    annotation = math_node.find("annotation")
    return annotation.get_text(" ", strip=True) if annotation else norm(math_node)


def is_simple_index_range(math_node) -> bool:
    source = math_source(math_node)
    source = re.sub(r"\s+", "", source)
    return bool(re.fullmatch(r"i=0…[0-9]+", source))


def simple_script_index(node) -> str | None:
    if node.name in {"mi", "mn", "mtext"}:
        return node.get_text("", strip=True)
    if node.name == "mrow" and not node.find("mo"):
        leaves = node.find_all(["mi", "mn", "mtext"])
        if len(leaves) == 1:
            return leaves[0].get_text("", strip=True)
    return None


def has_parameter_explanation(node) -> bool:
    if node is None:
        return False
    table = node.find("table") if node.name != "table" else node
    if table:
        headers = " ".join(norm(cell) for cell in table.find_all(["th", "td"])[:6])
        if re.search(r"обозначение|параметр|смысл|поле программы", headers, re.I):
            return True
    text = norm(node)
    if len(text) < 25:
        return False
    if re.search(r"\b(здесь|где|обозначение|параметр|переменная|индекс)\b", text, re.I):
        return True
    return text.count("—") >= 2 or text.count("–") >= 2


def expected_release_version(project: dict) -> str:
    document_version = str(project.get("documentVersion", ""))
    document_component = document_version.split(".")[-1]
    return f"{project.get('solutionVersion', '')}.{project.get('editorVersion', '')}.{document_component}"


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"Invalid JSON {path.relative_to(ROOT)}: {exc}")
        return None


def validate_document(project: dict, doc: dict) -> set[str]:
    output = DATA_ROOT / doc["output"]
    source = DATA_ROOT / doc["source"]
    if not output.is_file():
        fail(f"Missing generated document: {doc['output']}")
        return set()
    if not source.is_file():
        fail(f"Missing content source: data/{doc['source']}")
        return set()

    source_text = source.read_text(encoding="utf-8")
    # Parse every raw MathML element as XML. HTML parsing alone silently accepts
    # malformed annotation text (for example an unescaped ampersand), which can
    # leave browser math rendering broken while the document appears valid.
    for math_index, match in enumerate(re.finditer(r"<math\b.*?</math>", source_text, re.S), start=1):
        try:
            math_root = ET.fromstring(match.group(0))
            if math_root.tag.rsplit("}", 1)[-1] != "math":
                fail(f"{doc['source']}: MathML element {math_index} has an invalid root")
        except ET.ParseError as exc:
            line_number = source_text.count("\n", 0, match.start()) + 1
            fail(f"{doc['source']}:{line_number}: malformed MathML element {math_index}: {exc}")
    source_revision = re.search(r"^(?:Ревизия|Revision|Content revision)\s+(\d+\.\d+)", source_text, re.M)
    expected_revision = str(doc.get("version", project.get("documentVersion", "")))
    if not source_revision or source_revision.group(1) != expected_revision:
        actual_revision = source_revision.group(1) if source_revision else "missing"
        fail(f"{doc['source']}: visible source revision must match manifest version {expected_revision!r}; got {actual_revision!r}")

    # Keep mathematical variables in MathML. Code spans are reserved for literal
    # program identifiers, JSON keys, and configuration names.
    math_code_allowlist = {"TargetPosition_i", "AnchorWorldPosition_i"}
    math_symbol_code = {"i", "p", "P", "m", "M", "n", "N", "j", "dt", "ε", "λ", "A", "B", "aA", "aB"}
    math_like_code = re.compile(r"(?:[A-Za-zΑ-Ωα-ω∇Δ][A-Za-z0-9Α-Ωα-ωΔ]*_(?:[A-Za-z0-9]+|\{[^}]+\})(?:\^[A-Za-z0-9]+)?(?:\([^`]+\))?|[A-Za-zΑ-Ωα-ω][₀-₉ᵢ]+)")
    in_fence = False
    for line_number, line in enumerate(source_text.splitlines(), start=1):
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if line.count("`") % 2:
            fail(f"{doc['source']}:{line_number}: inline code delimiters must open and close on the same line")
        for code_span in re.findall(r"`([^`]+)`", line):
            if code_span in math_symbol_code or (code_span not in math_code_allowlist and math_like_code.search(code_span)):
                fail(f"{doc['source']}:{line_number}: mathematical symbol {code_span!r} must use inline MathML, not a code span")

    if "DD:anchor-id=" in source_text or "data-anchor-id=" in source_text:
        fail(f"{doc['source']}: generated review IDs must not be stored in canonical Markdown")
    if re.search(r"<(?:table|thead|tbody|tr|th|td|ul|ol|li|div|p|h[1-6]|span)\b", source_text, re.I):
        fail(f"{doc['source']}: canonical content must use Markdown blocks/tables/lists, not HTML document blocks")
    allowed_math_tags = {"br", "math", "semantics", "annotation", "mrow", "mi", "mn", "mo", "mtext", "mspace", "msub", "msubsup", "msup", "mfrac", "msqrt", "mtable", "mtr", "mtd", "munderover", "munder"}
    source_tags = set(re.findall(r"<([A-Za-z][A-Za-z0-9:-]*)\b", source_text))
    if source_tags - allowed_math_tags:
        fail(f"{doc['source']}: unexpected HTML tags in canonical Markdown: {sorted(source_tags - allowed_math_tags)}")
    if not re.search(r"^#{1,6}\s+", source_text, re.M):
        fail(f"{doc['source']}: Markdown headings are missing")

    soup = BeautifulSoup(output.read_text(encoding="utf-8"), "html.parser")
    source_soup = load_source(source)
    doc_id = doc["id"]
    meta_expect = {
        "project-id": project["projectId"],
        "design-doc-id": doc_id,
        "document-title": doc["title"],
        "document-version": str(doc.get("version", "0.1")),
        "solution-version": str(project.get("solutionVersion", "1")),
        "editor-version": str(project.get("editorVersion", "1")),
        "release-version": str(project.get("releaseVersion", "")),
        "workspace-version": str(project.get("releaseVersion", "")),
    }
    for name, expected in meta_expect.items():
        meta = soup.find("meta", attrs={"name": name})
        if not meta or meta.get("content") != expected:
            fail(f"{doc['output']}: meta {name} should be {expected!r}")

    body = soup.body
    if not body or body.get("data-project-id") != project["projectId"] or body.get("data-document-id") != doc_id:
        fail(f"{doc['output']}: body project/document metadata mismatch")
    if body and (body.get("data-release-version") != project.get("releaseVersion")
                 or body.get("data-workspace-version") != project.get("releaseVersion")
                 or body.get("data-document-version") != str(doc.get("version", ""))):
        fail(f"{doc['output']}: body version metadata mismatch")
    if not any(urlsplit(node.get("href", "")).path == "../editor/assets/css/design-docs.css"
               for node in soup.find_all("link")):
        fail(f"{doc['output']}: shared stylesheet is missing")
    seed_node = soup.select_one('#review-seed')
    if seed_node is None:
        fail(f"{doc['output']}: generated document is missing its review seed")
    else:
        try:
            seed_patches = json.loads(seed_node.string or seed_node.get_text() or '[]')
            if not isinstance(seed_patches, list):
                raise ValueError('review seed must be an array')
            expected = load_reviews(ROOT, project['projectId'], doc_id, str(project.get('documentVersion', '')))
            expected_ids = {item.get('id') for item in expected if item.get('id')}
            actual_ids = {item.get('id') for item in seed_patches if isinstance(item, dict) and item.get('id')}
            if actual_ids != expected_ids:
                fail(f"{doc['output']}: embedded review seed does not match data/reviews/{doc_id.upper()}.json")
            if soup.body.get('data-review-state-hash') != review_state_hash(expected):
                fail(f"{doc['output']}: review-state hash is stale")
        except Exception as error:
            fail(f"{doc['output']}: invalid review state: {error}")
    required_scripts = [
        "../editor/assets/js/document-language.js",
        "../editor/assets/js/image-viewer.js",
        "../editor/assets/js/external-links.js",
        "../editor/assets/js/review-index.js",
        "../editor/assets/js/review-editor.js",
        "../editor/assets/js/translation-dom-adapter.js",
        "../editor/assets/js/translation-context.js",
        "../editor/assets/js/translation-renderer.js",
        "../editor/assets/js/translation-table-dom.js",
        "../editor/assets/js/translation-cache.js",
        "../editor/assets/js/translation-ui.js",
    ]
    for script_path in required_scripts:
        if not any(urlsplit(node.get("src", "")).path == script_path
                   for node in soup.find_all("script")):
            fail(f"{doc['output']}: required editor module is missing: {script_path}")
    for node in soup.find_all(["script", "link"]):
        ref = node.get("src") or node.get("href")
        if not ref or node.name == "link" and node.get("rel") == ["canonical"]:
            continue
        if ref.startswith(("http://", "https://", "//", "file://", "/")):
            fail(f"{doc['output']}: external/absolute runtime asset: {ref}")
        asset_path = urlsplit(ref).path
        if not (output.parent / asset_path).resolve().is_file():
            fail(f"{doc['output']}: missing runtime asset: {ref}")

    main = soup.select_one('#doc-content') or soup
    # Translation is initiated once from the document toolbar; individual blocks retain targets only.
    if main.select_one('[data-translate-button]'):
        fail(f"{doc['output']}: per-block translation controls should not be generated")

    # Every navigable section heading must expose the same generated ID as its review anchor.
    for heading in main.select('h1[data-anchor-id]'):
        if heading.get('id') != heading.get('data-anchor-id'):
            fail(f"{doc['output']}: h1 {heading.get('data-anchor-id')} must use the same HTML id")

    # Formulae are standalone block MathML. Inline MathML is reserved for symbols and simple index ranges.
    script_glyphs = re.compile(r'[\u2070-\u2079\u207a-\u207f\u2080-\u208e\u1d62-\u1d6a]')
    for text_node in main.find_all(string=True):
        if text_node.find_parent(['math', 'code', 'pre', 'script', 'style', 'a']):
            continue
        raw_text = str(text_node)
        if '=' in raw_text:
            fail(f"{doc['output']}: unstyled '=' outside MathML/code/link: {raw_text.strip()[:120]!r}")
        if script_glyphs.search(raw_text):
            fail(f"{doc['output']}: Unicode pseudo-subscript/superscript outside MathML/code: {raw_text.strip()[:120]!r}")

    relation_tokens = {'=', '<', '>', '≤', '≥', '∈', '≈', '≠', '→', '←', '↔', '⇒', '⇔'}
    for math_node in main.select('math[display="inline"]'):
        source = math_source(math_node)
        operators = {operator.get_text('', strip=True) for operator in math_node.find_all('mo')}
        has_relation = bool(operators & relation_tokens) or bool(re.search(r'(?<!\\)(?:=|\\leq|\\geq|\\in|\\approx|\\neq|\\to|\\rightarrow)', source))
        has_complex_structure = bool(math_node.find(['mfrac', 'msqrt', 'mtable', 'munder', 'munderover']))
        if (has_relation and not is_simple_index_range(math_node)) or has_complex_structure:
            fail(f"{doc['output']}: standalone formula is incorrectly inline: {source[:160]!r}")

    for math_node in main.select('math[display="block"]'):
        equation = math_node.find_parent('p')
        if not equation or 'math-equation' not in (equation.get('class') or []):
            fail(f"{doc['output']}: block MathML must have its own math-equation paragraph")
            continue
        if len(equation.find_all('math', recursive=True)) != 1:
            fail(f"{doc['output']}: each math-equation paragraph must contain exactly one formula")
        visible_siblings = [child for child in equation.contents if getattr(child, 'name', None) != 'math' and str(child).strip()]
        if visible_siblings:
            fail(f"{doc['output']}: math-equation paragraph contains prose beside the formula")

    for equation in main.select('p.math-equation'):
        math_node = equation.find('math', recursive=False)
        if not math_node or math_node.get('display') != 'block':
            fail(f"{doc['output']}: equation block {equation.get('data-anchor-id')} must contain one block MathML formula")

    # Every consecutive formula group must be followed by parameter definitions or a symbol table.
    review_wrappers = main.select('.reviewable-wrap')
    for wrapper in review_wrappers:
        equation = wrapper.find('p', class_='math-equation', recursive=False)
        if not equation:
            continue
        previous = wrapper.find_previous_sibling(class_='reviewable-wrap')
        if previous and previous.find('p', class_='math-equation', recursive=False):
            continue
        last = wrapper
        following = last.find_next_sibling(class_='reviewable-wrap')
        while following and following.find('p', class_='math-equation', recursive=False):
            last = following
            following = last.find_next_sibling(class_='reviewable-wrap')
        if not has_parameter_explanation(following):
            formula = equation.find('math')
            fail(f"{doc['output']}: formula group has no parameter explanation immediately below: {math_source(formula)[:120] if formula else 'unknown formula'}")

    # All real sub/superscript labels are limited to four letters; compound exponents are expressions, not labels.
    for formula in main.select('#doc-content math'):
        for tag in ('msub', 'msup', 'msubsup'):
            for script in formula.find_all(tag):
                children = script.find_all(recursive=False)
                for index_node in children[1:]:
                    index_text = simple_script_index(index_node)
                    if index_text is None:
                        continue
                    letters = re.sub(r'[^A-Za-zА-Яа-яЁё]', '', index_text)
                    if len(letters) > 4:
                        fail(f"{doc['output']}: mathematical index exceeds four letters: {index_text!r}")

    # Summations must declare both lower and upper bounds; an unbounded sigma is ambiguous.
    for formula in main.select('#doc-content math'):
        for sigma in formula.find_all('mo'):
            if sigma.get_text('', strip=True) != '∑':
                continue
            parent = sigma.parent
            if parent and parent.name in {'munderover', 'msubsup'}:
                children = parent.find_all(recursive=False)
                if len(children) != 3 or not norm(children[1]) or not norm(children[2]):
                    fail(f"{doc['output']}: summation must define lower and upper index bounds: {math_source(formula)[:140]}")
            else:
                fail(f"{doc['output']}: summation symbol has no explicit lower/upper bounds: {math_source(formula)[:140]}")

    # Generic tables use equal widths. Tester-parameter tables use compact metadata columns.
    for table in main.select('table'):
        cells = table.find('tr').find_all(['th', 'td'], recursive=False) if table.find('tr') else []
        column_count = len(cells)
        colgroup = table.find('colgroup', recursive=False)
        columns = colgroup.find_all('col', recursive=False) if colgroup else []
        if column_count and len(columns) != column_count:
            fail(f"{doc['output']}: table {table.get('data-anchor-id')} has no matching generated colgroup")
        widths = []
        for column in columns:
            match = re.search(r'width\s*:\s*([0-9.]+)%', column.get('style', ''))
            if not match:
                fail(f"{doc['output']}: table {table.get('data-anchor-id')} has a column without a percentage width")
                continue
            widths.append(float(match.group(1)))
        if widths and abs(sum(widths) - 100.0) > 0.05:
            fail(f"{doc['output']}: table {table.get('data-anchor-id')} column widths must sum to 100%: {widths}")
        if table.get('data-content-widths') != 'true':
            fail(f"{doc['output']}: table {table.get('data-anchor-id')} is missing content-weighted width metadata")
        if widths and table.get('data-table-kind') == 'parameters' and len(widths) == 9:
            if max(widths) - min(widths) < 5 or widths[7] <= widths[2] or widths[8] <= widths[2]:
                fail(f"{doc['output']}: tester-parameter table must keep compact metadata and wider explanatory columns: {widths}")
        elif widths and max(widths) - min(widths) > 0.01:
            fail(f"{doc['output']}: non-parameter tables must have equal column widths: {widths}")
        if not re.search(r'--table-min-width\s*:\s*[0-9.]+ch', table.get('style', '')):
            fail(f"{doc['output']}: table {table.get('data-anchor-id')} is missing its calculated minimum width")
        for row in table.find_all('tr'):
            for cell in row.find_all(['th', 'td'], recursive=False):
                if not cell.get_text(' ', strip=True):
                    fail(f"{doc['output']}: table {table.get('data-anchor-id')} contains an empty cell")

    # Every [S#] marker in rendered text must be a working hyperlink to its source.
    for text_node in main.find_all(string=re.compile(r'\[S\d+\]')):
        link = text_node.find_parent('a', class_='source-reference-link')
        if not link or not str(link.get('href', '')).startswith(('http://', 'https://')):
            fail(f"{doc['output']}: source marker is not linked: {str(text_node).strip()[:80]!r}")

    anchors = [node.get("data-anchor-id") for node in soup.select("[data-anchor-id]") if node.get("data-anchor-id")]
    counts = Counter(anchors)
    duplicate = [anchor for anchor, count in counts.items() if count > 1]
    if duplicate:
        fail(f"{doc['output']}: duplicate anchors: {duplicate[:8]}")
    if not anchors:
        fail(f"{doc['output']}: no review anchors")
    wrong_prefix = [anchor for anchor in anchors if not anchor.startswith(f"{doc_id}-a")]
    if wrong_prefix:
        fail(f"{doc['output']}: anchors have wrong prefix: {wrong_prefix[:8]}")
    source_anchors = {n.get("data-anchor-id") for n in source_soup.select("[data-anchor-id]") if n.get("data-anchor-id")}
    missing_source = source_anchors - set(anchors)
    if missing_source:
        fail(f"{doc['output']}: source anchors missing from generated HTML: {sorted(missing_source)[:8]}")

    for image in soup.select("img[src]"):
        src = image.get("src", "")
        if src.startswith(("http://", "https://", "file://", "/")):
            fail(f"{doc['output']}: image must be a project-relative local asset: {src}")
        if not (DATA_ROOT / src).is_file():
            fail(f"{doc['output']}: missing image asset: {src}")
        if not image.get("alt"):
            fail(f"{doc['output']}: image has no alt text: {src}")

    expected_issue_count = len(re.findall(r"^### Проблема #\d+\b", source_text, re.M))
    actual_issue_count = len(soup.select('table[data-table-kind="issue"]'))
    if actual_issue_count != expected_issue_count:
        fail(f"{doc['output']}: expected {expected_issue_count} issue tables from source headings, found {actual_issue_count}")

    for index, table in enumerate(soup.select('table[data-table-kind="issue"]'), start=1):
        rows = table.find_all("tr")
        if any(len(row.find_all(["th", "td"], recursive=False)) != 2 for row in rows):
            fail(f"{doc['output']}: issue table {index} is not two columns")
            continue
        labels = [norm(row.find(["th", "td"])) for row in rows]
        if len(rows) == 5:
            expected = ["Статус решения", "Проблема", "Вопрос", "Обсуждение", "Итог"]
            if labels[0] != expected[0] or not re.fullmatch(r"Проблема #\d+", labels[1]) or labels[2:] != expected[2:]:
                fail(f"{doc['output']}: issue table {index} labels are invalid: {labels}")
            problem_value = norm(rows[1].find_all(["th", "td"], recursive=False)[1])
            if len(problem_value) < 20 or problem_value.startswith("#"):
                fail(f"{doc['output']}: issue table {index} has no explicit problem description")
            status = norm(rows[0].find_all(["th", "td"], recursive=False)[1]).lower()
        elif len(rows) == 4 and labels == ["Проблема", "Вопрос", "Обсуждение", "Итог"]:
            status = str(table.get('data-issue-status', '')).lower()
            table_wrap = table.find_parent('div', class_='reviewable-wrap')
            heading_wrap = table_wrap.find_previous_sibling(class_='reviewable-wrap') if table_wrap else None
            issue_heading = heading_wrap.find(['h3', 'h4']) if heading_wrap else None
            if not issue_heading or not issue_heading.select_one('.issue-number') or not issue_heading.select_one('.issue-status-badge'):
                fail(f"{doc['output']}: issue table {index} needs a numbered/status heading")
        else:
            fail(f"{doc['output']}: issue table {index} has unsupported row layout: {labels}")
            continue
        if status not in {"отсутствует", "частично", "решено"}:
            fail(f"{doc['output']}: issue table {index} has unsupported status {status!r}")

    parameter_keys = []
    for index, table in enumerate(soup.select('table[data-table-kind="parameters"]'), start=1):
        rows = table.find_all("tr")
        expected_columns = 9 if doc_id == "gdd" else 3
        if not rows or any(len(row.find_all(["th", "td"], recursive=False)) != expected_columns for row in rows):
            fail(f"{doc['output']}: parameter table {index} must have {expected_columns} columns")
            continue
        if doc_id == "gdd":
            headers = [norm(cell) for cell in rows[0].find_all(["th", "td"], recursive=False)]
            expected_headers = ["Параметр", "JSON key", "Ед.", "Значение", "Диапазон изменения", "Сторона", "Изменение", "Эффект для игрока", "Зачем менять / какое ощущение искать"]
            if headers != expected_headers:
                fail(f"{doc['output']}: GDD parameter table {index} has invalid headers: {headers}")
        for row in rows[1:]:
            cells = row.find_all(["th", "td"], recursive=False)
            if cells and not cells[0].find(["strong", "b"]):
                fail(f"{doc['output']}: parameter name is not bold: {norm(cells[0])[:100]}")
            if doc_id == "gdd" and len(cells) == 9:
                key_code = cells[1].find("code")
                key = norm(key_code) if key_code else ""
                if not key_code or not key:
                    fail(f"{doc['output']}: GDD parameter row is missing its exact JSON key: {norm(cells[0])[:100]}")
                else:
                    parameter_keys.append(key)
                if not norm(cells[4]):
                    fail(f"{doc['output']}: GDD parameter row is missing an allowed range: {norm(cells[0])[:100]}")
                if norm(cells[5]) not in {"Сервер", "Клиент"}:
                    fail(f"{doc['output']}: GDD parameter must identify server/client ownership: {norm(cells[0])[:100]}")
                if norm(cells[6]) not in {"Старт", "Матч"}:
                    fail(f"{doc['output']}: GDD parameter must identify start/runtime lifecycle: {norm(cells[0])[:100]}")
                effect_text = norm(cells[7])
                if len(effect_text) < 35:
                    fail(f"{doc['output']}: GDD parameter effect is not sufficiently explanatory: {norm(cells[0])[:100]}")
                technical_terms = re.compile(r"\b(?:XPBD|TargetMesh|Q16\.16|EventId|compliance|lumped mass|swept path|hash|idempotent|матриц(?:а|ы)|тензор)\b", re.I)
                if technical_terms.search(effect_text):
                    fail(f"{doc['output']}: GDD parameter effect uses implementation jargon: {norm(cells[0])[:100]}")
    if doc_id == "gdd" and len(parameter_keys) != len(set(parameter_keys)):
        duplicates = sorted(key for key, count in Counter(parameter_keys).items() if count > 1)
        fail(f"{doc['output']}: duplicate JSON keys in GDD parameter tables: {duplicates}")

    for kind in ("glossary", "abbreviations"):
        for table in soup.select(f'table[data-table-kind="{kind}"]'):
            for row in table.find_all("tr")[1:]:
                cells = row.find_all(["th", "td"], recursive=False)
                if cells and not cells[0].find(["strong", "b"]):
                    fail(f"{doc['output']}: {kind} key is not bold: {norm(cells[0])[:100]}")

    if doc.get("requiresMathML") and not soup.select("math"):
        fail(f"{doc['output']}: MathML is required by project.json but no math elements were found")
    return set(anchors)


def _table_groups(soup):
    groups = {}
    for table in soup.select("table[data-table-kind]"):
        groups.setdefault(table["data-table-kind"], []).append(table)
    return groups


def validate_reviews(project: dict, docs: dict[str, set[str]]) -> None:
    review_dir = DATA_ROOT / "reviews"
    expected_files = {f"{document_id.upper()}.json" for document_id in docs}
    allowed_files = expected_files | {"retired_questions.json", "GDD.reading.json"}
    actual_files = {path.name for path in review_dir.glob("*.json")}
    missing_files = expected_files - actual_files
    unexpected_files = actual_files - allowed_files
    if missing_files:
        fail(f"Missing current review states: {sorted(missing_files)}")
    if unexpected_files:
        fail(f"Unsupported JSON files in review directory: {sorted(unexpected_files)}")
    retired_registry = review_dir / "retired_questions.json"
    if retired_registry.is_file():
        retired_data = load_json(retired_registry)
        if not isinstance(retired_data, dict) or retired_data.get("format") != "klawing-retired-questions" or retired_data.get("schemaVersion") != 1:
            fail("retired_questions.json: expected klawing-retired-questions schema v1")
        elif not isinstance(retired_data.get("questions"), list):
            fail("retired_questions.json: questions must be an array")
    for doc_id in docs:
        path = review_dir / f"{doc_id.upper()}.json"
        if not path.is_file():
            fail(f"Missing current review state: {path.relative_to(ROOT)}")
            continue
        data = load_json(path)
        if not isinstance(data, dict):
            continue
        if data.get("format") != "designdocs-reviews" or data.get("schemaVersion") != 1:
            fail(f"{path.name}: expected compact designdocs-reviews schema v1")
            continue
        if data.get("projectId") != project["projectId"] or data.get("documentId") != doc_id:
            fail(f"{path.name}: project/document identity mismatch")
        if set(data) != {"format", "schemaVersion", "projectId", "documentId", "patches"}:
            fail(f"{path.name}: review envelope contains redundant or unsupported metadata")
        seen_patches = set()
        seen_messages = set()
        for number, patch in enumerate(data.get("patches", []), start=1):
            if not isinstance(patch, dict):
                fail(f"{path.name}: patch {number} is not an object")
                continue
            patch_id = patch.get("id")
            if not patch_id or patch_id in seen_patches:
                fail(f"{path.name}: missing/duplicate patch ID at item {number}")
            seen_patches.add(patch_id)
            if set(patch) - {"id", "kind", "status", "target", "discussion", "createdAt", "updatedAt"}:
                fail(f"{path.name}: patch {patch_id} contains redundant fields")
            if patch.get("status") not in {"open", "accepted", "rejected"}:
                fail(f"{path.name}: patch {patch_id} has invalid status")
            if patch.get("kind") not in {"suggestion", "correction", "question", "note", "decision"}:
                fail(f"{path.name}: patch {patch_id} has invalid kind")
            target = patch.get("target", {})
            if set(target) - {"chapterTitle", "chapterNumber", "paragraphNumber", "sectionPath", "blockText", "blockHash", "blockType", "selectedText", "manualChapterTitle"}:
                fail(f"{path.name}: patch {patch_id} target contains generated/redundant metadata")
            if "anchorId" in target or any("anchorId" in item for item in target.get("sectionPath", [])):
                fail(f"{path.name}: patch {patch_id} stores a generated HTML anchor")
            for message in patch.get("discussion", []):
                message_id = message.get("id")
                if not message_id or message_id in seen_messages:
                    fail(f"{path.name}: missing/duplicate message ID in patch {patch_id}")
                seen_messages.add(message_id)
                if set(message) != {"id", "authorRole", "author", "text", "createdAt"}:
                    fail(f"{path.name}: message {message_id} contains redundant fields")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, help="Host documentation project root")
    args = parser.parse_args()
    global ROOT, DATA_ROOT
    ROOT = resolve_project_root(args.project_root)
    DATA_ROOT = ROOT / "data"
    project_path = DATA_ROOT / "project.json"
    project = load_json(project_path)
    if not isinstance(project, dict):
        return 1
    required = ["projectId", "projectName", "solutionVersion", "editorVersion", "documentVersion", "releaseVersion", "documents", "releaseDocumentIds", "sectionRelations"]
    missing = [key for key in required if key not in project]
    if missing:
        fail(f"data/project.json lacks: {missing}")
        return 1
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", project["projectId"]):
        fail("projectId must be a lowercase slug")
    for version_key in ("solutionVersion", "editorVersion"):
        if not re.fullmatch(r"\d+", str(project.get(version_key, ""))):
            fail(f"{version_key} must be one numeric release component")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(project.get("releaseVersion", ""))):
        fail("releaseVersion must have exactly three numeric components")
    translation_config_path = ROOT / "designdocs.config.json"
    if not translation_config_path.is_file():
        translation_config_path = ROOT / "designdocs.config.example.json"
    if not translation_config_path.is_file():
        fail("Missing root configuration and its example")
    else:
        try:
            root_config = json.loads(translation_config_path.read_text(encoding="utf-8"))
            llama_config = root_config.get("llamaServer", {})
            translation_settings = root_config.get("translation", {})
            workspace_config = root_config.get("workspace", {})
            if not project.get("sourceLanguage") or not project.get("targetLanguages"):
                fail("Project language direction must be defined in data/project.json")
            available = {str(project.get("sourceLanguage")), *map(str, project.get("targetLanguages", []))}
            if project.get("defaultTargetLanguage") not in available:
                fail("defaultTargetLanguage must be one of sourceLanguage or targetLanguages")
            if project.get("defaultTargetLanguage") == project.get("sourceLanguage"):
                fail("defaultTargetLanguage must select a translation target, not the source language")
            if project.get("defaultTargetLanguage") != "uk":
                fail("Ukrainian must be the default target language")
            if not {"uk", "ru"}.issubset(available):
                fail("Both Ukrainian and Russian must be available in the language picker")
            allowed_config = {"translation", "llamaServer", "workspace"}
            if set(root_config) != allowed_config:
                fail(f"Root configuration must stay minimal; unexpected/missing keys: {sorted(set(root_config) ^ allowed_config)}")
            if not isinstance(llama_config.get("executable", ""), str):
                fail("llamaServer.executable must be a string path; an empty value disables automatic startup")
            if llama_config.get("host") != "127.0.0.1":
                fail("llamaServer.host must remain on loopback (127.0.0.1)")
            if not isinstance(llama_config.get("port"), int) or not 1 <= llama_config["port"] <= 65535:
                fail("llamaServer.port must be a valid TCP port")
            if not isinstance(llama_config.get("model", ""), str):
                fail("llamaServer.model must be a string; an empty value disables automatic startup")
            if set(llama_config) != {"executable", "host", "port", "model", "arguments", "environment", "startupTimeoutSeconds", "requestTimeoutSeconds"}:
                fail("llamaServer must contain only the executable, model, runtime flags, host/port, and timeouts")
            if not isinstance(llama_config.get("arguments"), list):
                fail("llamaServer.arguments must be an array of model/runtime flags")
            environment = llama_config.get("environment")
            if not isinstance(environment, dict) or not all(
                isinstance(key, str) and isinstance(value, str) for key, value in environment.items()
            ):
                fail("llamaServer.environment must be an object of string values")
            if any(flag in {"--host", "--port", "--cors-origins", "-hf", "--model", "-m"} for flag in llama_config.get("arguments", [])):
                fail("llamaServer.arguments duplicates a dedicated config field")
            if set(workspace_config) != {"host", "port"}:
                fail("workspace config must contain only host and port")
            if set(translation_settings) != {"temperature", "maxTokens", "tableRowsPerRequest"}:
                fail("translation config must contain only generation and table-batch settings")
            if not isinstance(translation_settings.get("temperature"), (int, float)) or not isinstance(translation_settings.get("maxTokens"), int):
                fail("translation.temperature and translation.maxTokens must be numeric")
            if workspace_config.get("host") not in {"127.0.0.1", "localhost"}:
                fail("workspace.host must remain on loopback")
            if not isinstance(workspace_config.get("port"), int) or not 1 <= workspace_config["port"] <= 65535:
                fail("workspace.port must be a valid TCP port")
        except Exception as exc:
            fail(f"Invalid translation config JSON: {exc}")
    example_config = load_json(ROOT / "designdocs.config.example.json")
    if isinstance(example_config, dict):
        if set(example_config) != {"translation", "llamaServer", "workspace"}:
            fail("designdocs.config.example.json must contain only the three config sections")
        if example_config.get("llamaServer", {}).get("executable") != "":
            fail("The committed config example must not contain a machine-specific executable path")
        if example_config.get("llamaServer", {}).get("environment") != {}:
            fail("The committed config example must not contain machine-specific environment defaults")
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8") if (ROOT / ".gitignore").is_file() else ""
    if "/designdocs.config.json" not in gitignore:
        fail("Machine-local designdocs.config.json must be ignored by Git")
    if "/.local/" not in gitignore:
        fail("Machine-local translation database and snapshots under .local/ must be ignored by Git")
    for module in ("translation-context.js", "translation-dom-adapter.js", "translation-renderer.js", "translation-table-dom.js", "translation-cache.js", "translation-ui.js", "document-language.js", "image-viewer.js", "external-links.js"):
        if not (EDITOR_ROOT / "assets" / "js" / module).is_file():
            fail(f"Missing translation/document module: {module}")
    if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?", str(project.get("documentVersion", ""))):
        fail("documentVersion must be a numeric document revision such as 0.30")
    if project.get("releaseVersion") != expected_release_version(project):
        fail(f"releaseVersion must equal solution.editor.document: expected {expected_release_version(project)!r}")
    required_host_files = [
        "README.md", "AGENTS.md", "index.html", "Start_DesignDocs.bat",
        "designdocs.config.example.json", ".gitignore",
        "changelog/README.md", f"changelog/{project.get('releaseVersion', '')}.md",
        "data/project.json", "data/reviews/README.md", "data/translation/cache/README.md",
    ]
    for rel in required_host_files:
        if not (ROOT / rel).is_file():
            fail(f"Missing host-project component: {rel}")
    required_editor_files = [
        "README.md", "AGENTS_TEMPLATE.md", "FRAMEWORK.md", "pyproject.toml", ".gitignore",
        "AI_REVIEW_PROTOCOL.md", "TRANSLATION_ARCHITECTURE.md",
        "docs/README.md", "docs/USAGE.md", "docs/LLAMA_CPP_SETUP.md",
        "requirements.txt", "requirements-dev.txt", "assets/css/design-docs.css",
        "assets/js/review-index.js", "assets/js/review-editor.js",
        "assets/schema/review-state.schema.json", "assets/schema/translation-export.schema.json",
        "assets/schema/project-manifest.schema.json",
        "assets/templates/document-shell.html", "tools/build_docs.py", "tools/create_project.py",
        "tools/start_workspace.py", "tools/runtime/configuration.py", "tools/runtime/project_paths.py",
        "tools/runtime/llama_server.py", "tools/reviews/__init__.py", "tools/reviews/store.py",
        "tests/test_configuration.py", "tests/test_reviews.py", "tests/test_project_paths.py", "tools/translation/__init__.py", "tools/translation/prompt.py",
        "tools/translation/validation.py", "tools/translation/provider.py", "tools/translation/block.py",
        "tools/translation/table.py", "tools/translation/languages.py", "tools/translation/cache_store.py",
        "tests/test_translation.py", "tests/test_translation_cache_store.py",
        "tools/validate_design_docs.py", "tests/test_markdown_source.py", "tests/test_table_classification.py", "tests/test_create_project.py",
        "templates/project-root/.gitignore", "templates/project-root/Start_DesignDocs.bat",
        "templates/project-root/designdocs.config.example.json", "templates/project-root/index.html",
    ]
    for rel in required_editor_files:
        if not (EDITOR_ROOT / rel).is_file():
            fail(f"Missing Aeo DesignFlow component: {rel}")
    template_root = EDITOR_ROOT / "templates" / "project-root"
    for template_name in (".gitignore", "Start_DesignDocs.bat", "designdocs.config.example.json", "index.html"):
        host_file = ROOT / template_name
        template_file = template_root / template_name
        if host_file.is_file() and template_file.is_file() and host_file.read_bytes() != template_file.read_bytes():
            fail(f"Host integration file {template_name} differs from its canonical Aeo DesignFlow template")
    if (ROOT / "USAGE.md").exists() or (ROOT / "LLAMA_CPP_SETUP.md").exists():
        fail("Editor-specific guides must remain under editor/docs/")
    allowed_root = {"README.md", "index.html", "Start_DesignDocs.bat", "AGENTS.md", "designdocs.config.json", "designdocs.config.example.json", "changelog", "data", "docs", "editor", "tests", ".gitignore", ".gitlab-ci.yml"}
    unexpected_root = sorted(item.name for item in ROOT.iterdir() if item.name not in allowed_root and item.name != "__pycache__")
    if unexpected_root:
        fail(f"Unexpected items in workspace root: {unexpected_root}")
    if not (DATA_ROOT / "res").is_dir():
        fail("data/res directory is required for project-owned resources")
    for schema_path in (EDITOR_ROOT / "assets" / "schema" / "review-state.schema.json",
                        EDITOR_ROOT / "assets" / "schema" / "translation-export.schema.json",
                        EDITOR_ROOT / "assets" / "schema" / "project-manifest.schema.json"):
        schema = load_json(schema_path)
        if not isinstance(schema, dict) or schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            fail(f"Invalid or unsupported JSON schema: {schema_path.relative_to(ROOT)}")
    if (DATA_ROOT / "media").exists():
        fail("Project media must be stored under data/res/")
    if (DATA_ROOT / "reviews" / "archive").exists():
        fail("Timestamped review snapshots are redundant; Git stores review-state history")
    docs_meta = project.get("documents") or []
    page_ids = {str(item.get("id")) for item in docs_meta if isinstance(item, dict)}
    if len(page_ids) != len(docs_meta):
        fail("Document/page IDs must be unique and every registry item must be an object")
    for page in docs_meta:
        parent_id = page.get("parentId")
        if parent_id is not None and (parent_id not in page_ids or parent_id == page.get("id")):
            fail(f"Invalid parentId for document page {page.get('id')!r}")
        if not isinstance(page.get("navGroup", page.get("navLabel", "")), str):
            fail(f"navGroup must be a string for document page {page.get('id')!r}")
        if not isinstance(page.get("navOrder", 0), int):
            fail(f"navOrder must be an integer for document page {page.get('id')!r}")
    index_text = (ROOT / "index.html").read_text(encoding="utf-8")
    landing_output = docs_meta[0].get("output") if docs_meta and isinstance(docs_meta[0], dict) else None
    if not landing_output or f"data/{landing_output}" not in index_text:
        fail("index.html must open the first document declared in data/project.json")

    configured_ids = {item.get("id") for item in docs_meta if isinstance(item, dict)}
    release_ids = project.get("releaseDocumentIds", [])
    if not isinstance(release_ids, list) or not release_ids or not set(release_ids).issubset(configured_ids):
        fail("releaseDocumentIds must list configured documents that ship together")
    docs: dict[str, set[str]] = {}
    for doc in docs_meta:
        if not all(doc.get(key) for key in ["id", "title", "source", "output", "version"]):
            fail(f"Incomplete document entry in data/project.json: {doc}")
            continue
        if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?", str(doc.get("version", ""))):
            fail(f"Document {doc.get('id')} version must be numeric major.minor[.patch]")
        if str(doc.get("version")) != str(project.get("documentVersion")):
            fail(f"Document {doc.get('id')} must use shared documentVersion {project.get('documentVersion')!r}")
        docs[doc["id"]] = validate_document(project, doc)
    if not docs:
        fail("No valid documents were configured")
    gdd_doc = next((item for item in docs_meta if item.get("id") == "gdd"), None)
    tdd_doc = next((item for item in docs_meta if item.get("id") == "tdd"), None)
    if gdd_doc and tdd_doc:
        gdd_source = DATA_ROOT / gdd_doc["source"]
        tdd_source = DATA_ROOT / tdd_doc["source"]
        if gdd_source.is_file() and tdd_source.is_file():
            gdd_text = gdd_source.read_text(encoding="utf-8")
            tdd_text = tdd_source.read_text(encoding="utf-8")
            gdd_keys = set(re.findall(r"^\|\s*\*\*[^|]+\*\*\s*\|\s*`([^`]+)`\s*\|", gdd_text, re.M))
            technical_section = re.search(
                r"^## Технические параметры реализации\s*\n(.*?)(?=^# |\Z)",
                tdd_text,
                re.M | re.S,
            )
            if technical_section:
                technical_keys = set(re.findall(r"^\|\s*\*\*[^|]+\*\*\s*\|\s*`([^`]+)`\s*\|", technical_section.group(1), re.M))
                duplicated_keys = sorted(gdd_keys & technical_keys)
                if duplicated_keys:
                    fail(f"TDD duplicates tester-facing GDD parameter definitions: {duplicated_keys}")
    release_versions = {str(item.get("version")) for item in docs_meta if item.get("id") in set(release_ids)}
    if len(release_versions) != 1 or release_versions != {str(project.get("documentVersion"))}:
        fail("All documents in releaseDocumentIds must share the current documentVersion")
    # Cross-document relations are undirected and keyed by authored chapter titles.
    document_map = {item["id"]: item for item in docs_meta if item.get("id")}
    heading_maps: dict[str, dict[str, str]] = {}
    built_heading_maps: dict[str, dict[str, str]] = {}
    for doc in docs_meta:
        path = DATA_ROOT / doc.get("source", "")
        if not path.is_file():
            continue
        source_soup = load_source(path)
        source_main = main_content(source_soup)
        heading_maps[doc["id"]] = {}
        for heading in source_main.select("h1"):
            title_key = norm(heading).casefold().replace('ё', 'е')
            if title_key in heading_maps[doc["id"]]:
                fail(f"{doc['source']}: duplicate H1 chapter title {norm(heading)!r}")
            heading_maps[doc["id"]][title_key] = norm(heading)
        output_path = DATA_ROOT / doc.get("output", "")
        if output_path.is_file():
            built = BeautifulSoup(output_path.read_text(encoding="utf-8"), "html.parser")
            built_heading_maps[doc["id"]] = {
                h.get("data-anchor-id"): norm(h).casefold().replace('ё', 'е')
                for h in built.select('#doc-content h1[data-anchor-id]')
            }
    relation_edges = set()
    covered = {doc_id: set() for doc_id in document_map}
    expected_targets = {doc_id: {} for doc_id in document_map}
    for relation in project.get("sectionRelations", []):
        left, right = relation.get("from", {}), relation.get("to", {})
        left_doc, right_doc = left.get("documentId"), right.get("documentId")
        left_title = str(left.get("title") or left.get("anchorId") or '').casefold().replace('ё', 'е')
        right_title = str(right.get("title") or right.get("anchorId") or '').casefold().replace('ё', 'е')
        if left_doc not in document_map or right_doc not in document_map or left_doc == right_doc:
            fail(f"Invalid section relation: {relation}")
            continue
        if left_title not in heading_maps.get(left_doc, {}) or right_title not in heading_maps.get(right_doc, {}):
            fail(f"Section relation points to a missing chapter title: {relation}")
            continue
        edge = (left_doc, left_title, right_doc, right_title)
        if edge in relation_edges:
            fail(f"Duplicate section relation: {edge}")
        relation_edges.add(edge)
        covered[left_doc].add(left_title)
        covered[right_doc].add(right_title)
        expected_targets[left_doc].setdefault(left_title, set()).add((right_doc, right_title))
        expected_targets[right_doc].setdefault(right_title, set()).add((left_doc, left_title))
    for doc_id, titles_for_doc in heading_maps.items():
        missing_links = sorted(set(titles_for_doc) - covered.get(doc_id, set()))
        if missing_links:
            fail(f"{doc_id} has h1 chapters without a mutual counterpart: {missing_links}")
        output_path = DATA_ROOT / document_map[doc_id]["output"]
        if output_path.is_file():
            built = BeautifulSoup(output_path.read_text(encoding="utf-8"), "html.parser")
            title_to_heading = {
                norm(h).casefold().replace('ё', 'е'): h
                for h in built.select('#doc-content h1[data-anchor-id]')
            }
            for title_key in titles_for_doc:
                heading = title_to_heading.get(title_key)
                if not heading or not heading.get("data-related-sections"):
                    fail(f"{doc_id}:{titles_for_doc[title_key]} has no built cross-document navigation metadata")
                    continue
                try:
                    targets = json.loads(heading["data-related-sections"])
                    actual = set()
                    for target in targets:
                        destination_doc = target.get("documentId")
                        destination_anchor = target.get("anchorId")
                        destination_title = built_heading_maps.get(destination_doc, {}).get(destination_anchor)
                        actual.add((destination_doc, destination_title))
                        destination_path = DATA_ROOT / document_map.get(destination_doc, {}).get("output", "__missing__")
                        if destination_doc not in document_map or destination_title not in heading_maps.get(destination_doc, {}):
                            fail(f"{doc_id}:{titles_for_doc[title_key]} points to a missing destination {destination_doc}:{destination_anchor}")
                        if target.get("href") != document_map.get(destination_doc, {}).get("output"):
                            fail(f"{doc_id}:{titles_for_doc[title_key]} has an incorrect destination document href")
                        if not destination_path.is_file():
                            fail(f"{doc_id}:{titles_for_doc[title_key]} destination document file is missing")
                    expected = expected_targets[doc_id].get(title_key, set())
                    if actual != expected:
                        fail(f"{doc_id}:{titles_for_doc[title_key]} cross-document links do not match the title-based manifest: expected {sorted(expected)}, got {sorted(actual)}")
                    if not targets:
                        fail(f"{doc_id}:{titles_for_doc[title_key]} has an empty cross-document target list")
                except Exception:
                    fail(f"{doc_id}:{titles_for_doc[title_key]} has invalid data-related-sections JSON")
    # Markdown files across the workspace must remain Markdown, not saved HTML fragments.
    structural_html = re.compile(r"<(?:table|thead|tbody|tr|th|td|div|p|h[1-6]|ul|ol|li)\b", re.I)
    for markdown_path in ROOT.rglob("*.md"):
        if "__pycache__" in markdown_path.parts:
            continue
        markdown_text = markdown_path.read_text(encoding="utf-8")
        if structural_html.search(markdown_text):
            fail(f"{markdown_path.relative_to(ROOT)}: Markdown file contains copied HTML document structure")
        if "DD:anchor-id=" in markdown_text or "data-anchor-id=" in markdown_text:
            fail(f"{markdown_path.relative_to(ROOT)}: generated IDs must not be stored in Markdown")

    validate_reviews(project, docs)

    for warning in WARNINGS:
        print(f"WARNING: {warning}")
    for error in ERRORS:
        print(f"ERROR: {error}")
    if ERRORS:
        print(f"FAILED: {len(ERRORS)} error(s), {len(WARNINGS)} warning(s)")
        return 1
    if ERRORS:
        for error in ERRORS:
            print(f"ERROR: {error}")
        print(f"FAILED: {len(ERRORS)} error(s), {len(WARNINGS)} warning(s)")
        return 1
    for doc_id, anchors in docs.items():
        print(f"OK {doc_id.upper()}: {len(anchors)} unique anchors")
    print("Project/content separation, local assets, tables, MathML and current review states validated.")
    print(f"PASSED: 0 errors, {len(WARNINGS)} warning(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
