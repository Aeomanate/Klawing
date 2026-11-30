#!/usr/bin/env python3
"""Build interactive HTML documents from project-owned content fragments."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag
from markdown_source import load_source, main_content
from reviews.store import load_reviews, review_state_hash
from reviews.reading import load_reading_state
from translation.languages import available_languages
from runtime.project_paths import EDITOR_ROOT, resolve_project_root

try:
    ROOT = resolve_project_root()
except FileNotFoundError:
    ROOT = None
DATA_ROOT = ROOT / 'data' if ROOT else None
PROJECT_FILE = DATA_ROOT / 'project.json' if DATA_ROOT else None
TEMPLATE_FILE = EDITOR_ROOT / 'assets' / 'templates' / 'document-shell.html'
KNOWN_TABLE_KINDS = {
    'issue', 'parameters', 'glossary', 'abbreviations', 'libraries',
    'strategies', 'changelog', 'symbols', 'reference', 'menu-actions', 'generic'
}

def text(node: Tag | None) -> str:
    return re.sub(r'\s+', ' ', node.get_text(' ', strip=True)).strip() if node else ''


def direct_cells(row: Tag) -> list[Tag]:
    return row.find_all(['th', 'td'], recursive=False)


def get_rows(table: Tag) -> list[Tag]:
    return table.find_all('tr')


def _parameter_column_min_widths(table: Tag, column_count: int) -> list[float]:
    """Estimate readable per-column widths for the nine-column tester configuration table."""
    rows = get_rows(table)
    if not rows or column_count <= 0:
        return [1.0] * max(0, column_count)

    headers = [text(cell).casefold() for cell in direct_cells(rows[0])]
    columns: list[list[str]] = [[] for _ in range(column_count)]
    for row in rows:
        for index, cell in enumerate(direct_cells(row)[:column_count]):
            columns[index].append(text(cell))

    def clamp(value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(maximum, value))

    widths: list[float] = []
    for index, values in enumerate(columns):
        header = headers[index] if index < len(headers) else ""
        tokens = [token for value in values for token in re.findall(r"[^\s]+", value)]
        longest_token = max((len(token) for token in tokens), default=0)
        average_body_length = (
            sum(len(value) for value in values[1:]) / max(1, len(values) - 1)
        )

        if index == 0:
            # Parameter labels wrap at spaces; size this column for the longest word.
            width = clamp(longest_token + 2, 10, 18)
        elif "json" in header or "ключ json" in header:
            # Account for the visual spaces inserted at CamelCase boundaries.
            longest_key = max((len(token) + len(re.findall(
                r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", token
            )) for token in tokens), default=0)
            # Keep each JSON identifier on one line; the table's own scroll container
            # handles long keys instead of splitting an identifier across rows.
            width = clamp(longest_key + 2, 12, 52)
        elif "ед." in header or "unit" in header:
            width = clamp(longest_token + 2, 5, 11)
        elif "знач" in header or "value" in header:
            width = clamp(longest_token + 2, 6, 13)
        elif "диапаз" in header or "range" in header:
            width = clamp(longest_token + 2, 9, 18)
        elif "сторон" in header or "authority" in header:
            width = clamp(longest_token + 2, 7, 12)
        elif "изменен" in header or "lifecycle" in header:
            width = clamp(longest_token + 2, 7, 12)
        elif any(marker in header for marker in ("эффект", "зачем", "effect", "intent", "purpose")):
            width = clamp(20 + average_body_length ** 0.5 * 1.1, 28, 36)
        else:
            width = clamp(max(longest_token + 2, len(header) + 2), 8, 20)
        widths.append(width)
    return widths


def calculate_column_widths(table: Tag, column_count: int) -> list[float]:
    """Use content-driven widths for tester parameters and equal widths for other tables."""
    if column_count <= 0:
        return []
    if classify_table(table) == "parameters" and column_count == 9:
        weights = _parameter_column_min_widths(table, column_count)
        total = sum(weights)
        return [round(weight * 100 / total, 3) for weight in weights]
    width = 100.0 / column_count
    return [round(width, 3)] * column_count


def classify_table(table: Tag) -> str:
    """Infer a semantic table kind from explicit metadata or bilingual header vocabulary."""
    rows = get_rows(table)
    cells = direct_cells(rows[0]) if rows else []
    headers = [text(cell).casefold().strip() for cell in cells]
    if table.get("data-table-kind") in KNOWN_TABLE_KINDS:
        return table["data-table-kind"]

    first = headers[0] if headers else ""
    second = headers[1] if len(headers) > 1 else ""
    header_text = " ".join(headers)

    if len(headers) == 2 and (
        headers == ["команда меню", "действие"]
        or headers == ["menu command", "action"]
    ):
        return "menu-actions"
    if len(rows) == 5 and len(cells) == 2 and any(
        marker in first for marker in ("статус решения", "decision status")
    ):
        return "issue"
    if len(rows) == 4 and len(cells) == 2:
        issue_labels = [text(direct_cells(row)[0]).casefold().strip() for row in rows]
        if issue_labels == ["проблема", "вопрос", "обсуждение", "итог"]:
            return "issue"
    if len(cells) in {7, 9} and first in {"параметр", "parameter"} and second in {"json key", "ключ json"}:
        return "parameters"
    if len(cells) == 3 and any(
        marker in first for marker in ("параметр", "parameter", "поле / параметр", "field / parameter")
    ):
        return "parameters"
    if len(cells) == 2 and any(
        marker in header_text for marker in ("термин", "определение", "term", "definition")
    ):
        return "glossary"
    if len(cells) == 2 and any(
        marker in first for marker in ("сокращение", "обозначение", "abbreviation", "symbol")
    ):
        return "abbreviations"
    if len(cells) == 3 and any(
        marker in first for marker in ("библиотека", "кандидат", "library", "candidate")
    ):
        return "libraries"
    if len(cells) == 3 and any(
        marker in first for marker in ("стратегия", "контракт", "strategy", "contract")
    ):
        return "strategies"
    if len(cells) == 2 and any(
        marker in first for marker in ("ревизия", "версия", "revision", "version")
    ):
        return "changelog"
    if len(cells) == 2 and any(
        marker in first for marker in ("инструмент", "проверка", "tool", "check")
    ):
        return "reference"
    return "generic"


def add_anchor(element: Tag, doc_id: str, kind: str, state: dict) -> str:
    existing = element.get('data-anchor-id')
    if existing:
        if not element.get('data-anchor-type'):
            element['data-anchor-type'] = kind
        if kind == 'heading':
            element['id'] = existing
        return existing
    while True:
        state['next'] += 1
        candidate = f"{doc_id}-a{state['next']:06d}"
        if candidate not in state['used']:
            break
    element['data-anchor-id'] = candidate
    element['data-anchor-type'] = kind
    if kind == 'heading':
        element['id'] = candidate
    state['used'].add(candidate)
    return candidate


def make_button(soup: BeautifulSoup, anchor_id: str) -> Tag:
    button = soup.new_tag('button', attrs={
        'type': 'button', 'class': 'review-add-btn', 'data-add-review': anchor_id,
        'aria-label': 'Add a review here', 'title': 'Add a review here'
    })
    button.string = '+'
    return button


def release_version(project: dict) -> str:
    """Return the three-component package version: solution.editor.document-revision."""
    if project.get('releaseVersion'):
        return str(project['releaseVersion'])
    docs = project.get('documents') or []
    document_version = str(project.get('documentVersion') or (docs[0].get('version', '0.1') if docs else '0.1'))
    document_component = document_version.split('.')[-1]
    return f"{project.get('solutionVersion', '1')}.{project.get('editorVersion', '1')}.{document_component}"


def set_meta(soup: BeautifulSoup, name: str, value: str) -> None:
    head = soup.head
    node = head.find('meta', attrs={'name': name})
    if node is None:
        node = soup.new_tag('meta', attrs={'name': name})
        head.append(node)
    node['content'] = value



def text_key(value: str) -> str:
    return re.sub(r'\s+', ' ', value).strip().casefold().replace('ё', 'е')


def generated_heading_index(source_path: Path, doc_id: str) -> dict[str, dict[str, str]]:
    """Recreate the exact ephemeral IDs that build_one will assign to this source."""
    soup = load_source(source_path)
    main = main_content(soup)
    state = {'next': 0, 'used': set()}
    for table in main.find_all('table'):
        add_anchor(table, doc_id, 'table', state)
        for row in get_rows(table):
            add_anchor(row, doc_id, 'table-row', state)
    blocks = main.select('h1,h2,h3,h4,h5,h6,p,blockquote,ul,ol,pre,figure,li')
    for node in blocks:
        if node.find_parent('table'):
            continue
        kind = 'heading' if node.name.startswith('h') else {
            'p': 'paragraph', 'blockquote': 'quote', 'ul': 'list', 'ol': 'list',
            'pre': 'code', 'figure': 'figure', 'li': 'list-item'
        }.get(node.name, 'block')
        add_anchor(node, doc_id, kind, state)
    index: dict[str, dict[str, str]] = {}
    for node in main.select('h1[data-anchor-id]'):
        key = text_key(text(node))
        if key in index:
            raise ValueError(f'{doc_id} contains duplicate H1 chapter title: {text(node)}')
        index[key] = {'anchorId': node.get('data-anchor-id'), 'title': text(node)}
    return index


def build_relation_index(project: dict, docs: list[dict]) -> dict[str, dict[str, list[dict]]]:
    """Resolve reciprocal section relations by chapter title to generated HTML IDs."""
    doc_map = {item['id']: item for item in docs}
    headings = {
        item['id']: generated_heading_index(DATA_ROOT / item['source'], item['id'])
        for item in docs
    }
    related: dict[str, dict[str, list[dict]]] = {doc_id: {} for doc_id in doc_map}
    seen = set()
    for relation in project.get('sectionRelations', []):
        source = relation.get('from', {})
        target = relation.get('to', {})
        source_doc, target_doc = source.get('documentId'), target.get('documentId')
        source_key = text_key(source.get('title') or source.get('anchorId') or '')
        target_key = text_key(target.get('title') or target.get('anchorId') or '')
        if source_doc not in doc_map or target_doc not in doc_map or source_doc == target_doc:
            raise ValueError(f'Invalid cross-document relation: {relation}')
        source_heading = headings[source_doc].get(source_key)
        target_heading = headings[target_doc].get(target_key)
        if not source_heading or not target_heading:
            raise ValueError(f'Cross-document relation points to a missing chapter: {relation}')
        source_anchor = source_heading['anchorId']
        target_anchor = target_heading['anchorId']
        identity = (source_doc, source_anchor, target_doc, target_anchor)
        if identity in seen:
            raise ValueError(f'Duplicate cross-document relation: {relation}')
        seen.add(identity)
        for current_doc, current_anchor, destination_doc, destination_anchor in [
            (source_doc, source_anchor, target_doc, target_anchor),
            (target_doc, target_anchor, source_doc, source_anchor),
        ]:
            related[current_doc].setdefault(current_anchor, []).append({
                'documentId': destination_doc,
                'href': doc_map[destination_doc]['output'],
                'anchorId': destination_anchor,
                'title': next(item['title'] for item in headings[destination_doc].values() if item['anchorId'] == destination_anchor),
                'navLabel': doc_map[destination_doc].get('navLabel', destination_doc.upper()),
            })
    for doc_id, index in headings.items():
        missing = sorted(item['title'] for item in index.values() if not related[doc_id].get(item['anchorId']))
        if missing:
            raise ValueError(f'{doc_id} has top-level chapters without cross-document relations: {missing}')
    return related


def load_review_seed(project: dict, document_id: str) -> list[dict]:
    """Materialize the append-only Git-tracked review records for this document."""
    return load_reviews(
        ROOT,
        str(project["projectId"]),
        document_id,
        str(project.get("documentVersion", "")),
    )


def inject_review_seed(soup: BeautifulSoup, project: dict, document_id: str) -> None:
    node = soup.select_one('#review-seed')
    if node is None:
        raise ValueError('Document shell is missing #review-seed')
    patches = load_review_seed(project, document_id)
    payload = json.dumps(patches, ensure_ascii=False, separators=(',', ':'))
    node.string = payload.replace('</', '<\\/')
    soup.body['data-review-state-hash'] = review_state_hash(patches)
    reading_node = soup.select_one('#reading-seed')
    if reading_node is None:
        raise ValueError('Document shell is missing #reading-seed')
    reading_state = load_reading_state(
        ROOT, str(project['projectId']), document_id, str(project.get('documentVersion', ''))
    )
    reading_json = json.dumps(reading_state, ensure_ascii=False, separators=(',', ':'))
    reading_node.string = reading_json.replace('</', '<\\/')
    reading_canonical = (json.dumps(reading_state, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    soup.body['data-reading-state-hash'] = hashlib.sha256(reading_canonical).hexdigest()


def _load_anchored_source(doc: dict, data_root: Path) -> tuple[str, Tag, Path, str]:
    doc_id = doc['id']
    source_path = (data_root / doc['source']).resolve()
    content_root = data_root.resolve()
    if content_root not in source_path.parents:
        raise ValueError(f"Source path must stay inside data/: {doc['source']}")
    output_path = (data_root / doc['output']).resolve()
    if data_root not in output_path.parents:
        raise ValueError(f"Generated output must stay inside workspace: {doc['output']}")
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    if source_path.suffix.lower() != '.md':
        raise ValueError(f'Canonical source must be Markdown, got: {source_path.name}')

    source_revision = hashlib.sha256(source_path.read_bytes()).hexdigest()
    source_soup = load_source(source_path)
    source_main = main_content(source_soup)
    if source_main is None:
        raise ValueError(f"No <main> or <body> in {source_path}")

    # Generate disposable HTML anchors at build time; canonical Markdown stays free of paragraph IDs.
    existing_source = [node.get('data-anchor-id') for node in source_main.select('[data-anchor-id]') if node.get('data-anchor-id')]
    duplicate_source = sorted({item for item in existing_source if existing_source.count(item) > 1})
    if duplicate_source:
        raise ValueError(f"Duplicate source anchors in {doc_id}: {duplicate_source[:6]}")
    source_state = {'next': 0, 'used': set(existing_source)}
    for source_table in source_main.find_all('table'):
        source_table['data-table-kind'] = classify_table(source_table)
        add_anchor(source_table, doc_id, 'table', source_state)
        for source_row in get_rows(source_table):
            add_anchor(source_row, doc_id, 'table-row', source_state)
    for source_block in source_main.select('h1,h2,h3,h4,h5,h6,p,blockquote,ul,ol,pre,figure,li'):
        if source_block.find_parent('table'):
            continue
        kind = {
            'h1':'heading','h2':'heading','h3':'heading','h4':'heading','h5':'heading','h6':'heading',
            'p':'paragraph','blockquote':'quote','ul':'list','ol':'list','pre':'code','figure':'figure','li':'list-item'
        }.get(source_block.name, 'block')
        add_anchor(source_block, doc_id, kind, source_state)
    # All generated IDs are disposable and are recreated deterministically from Markdown order.

    return doc_id, source_main, output_path, source_revision


def _configure_language_selector(soup: BeautifulSoup, project: dict) -> tuple[str, list[str], str]:
    source_language = str(project.get('sourceLanguage', 'en'))
    target_languages = [str(item) for item in project.get('targetLanguages', []) if str(item) != source_language]
    default_language = str(project.get('defaultTargetLanguage') or source_language)
    if default_language not in {source_language, *target_languages} or default_language == source_language:
        raise ValueError(f"defaultTargetLanguage {default_language!r} must be an available translation target.")
    soup.html['lang'] = source_language
    selector = soup.select_one('#language-switch')
    if selector is not None:
        selector.clear()
        for language in available_languages(project):
            suffix = ' · source' if language['role'] == 'source' else ' · translation'
            option = soup.new_tag('option', value=language['code'])
            label = language['name'] if language['name'] == language['englishName'] else f"{language['name']} ({language['englishName']})"
            option.string = f"{label}{suffix}"
            selector.append(option)
    return source_language, target_languages, default_language


def _set_document_metadata(soup: BeautifulSoup, project: dict, doc: dict,
                           source_language: str, default_language: str,
                           target_languages: list[str], source_revision: str) -> None:
    doc_id = doc['id']
    body = soup.body
    body['class'] = ['design-doc', f'doc-{doc_id}']
    body['data-project-id'] = project['projectId']
    body['data-project-name'] = project['projectName']
    body['data-document-id'] = doc_id
    body['data-document-title'] = doc['title']
    body['data-document-file'] = doc['output']
    body['data-document-version'] = str(doc.get('version', '0.1'))
    body['data-solution-version'] = str(project.get('solutionVersion', '1'))
    body['data-editor-version'] = str(project.get('editorVersion', '1'))
    body['data-release-version'] = release_version(project)
    body['data-source-revision'] = str(doc.get('version', '0.1'))
    body['data-source-content-hash'] = source_revision
    body['data-source-language'] = source_language
    body['data-target-language'] = default_language
    body['data-default-language'] = default_language
    body['data-target-languages'] = ','.join(target_languages)
    body['data-workspace-version'] = release_version(project)
    inject_review_seed(soup, project, doc_id)

    soup.title.string = f"{project['projectName']} — {doc['title']}"
    metadata = {
        'project-id': project['projectId'], 'design-doc-id': doc_id,
        'document-title': doc['title'], 'document-version': str(doc.get('version', '0.1')),
        'solution-version': str(project.get('solutionVersion', '1')),
        'editor-version': str(project.get('editorVersion', '1')),
        'release-version': release_version(project),
        'source-revision': str(doc.get('version', '0.1')),
        'source-content-hash': source_revision, 'workspace-version': release_version(project),
        'requires-mathml': 'true' if doc.get('requiresMathML') else 'false',
    }
    for name, value in metadata.items():
        set_meta(soup, name, value)

    soup.select_one('#project-name').string = project['projectName']
    soup.select_one('#project-brand')['href'] = project['documents'][0]['output']
    soup.select_one('#workspace-version').string = (
        f"Release {release_version(project)} · Solution {project.get('solutionVersion', '1')} · "
        f"Aeo DesignFlow {project.get('editorVersion', '1')} · "
        f"{doc.get('navLabel', doc_id.upper())} {doc.get('version', '0.1')}"
    )


def _populate_document_navigation(soup: BeautifulSoup, doc: dict, all_docs: list[dict]) -> None:
    nav = soup.select_one('#document-nav')
    for entry in sorted(all_docs, key=lambda item: int(item.get('navOrder', 0))):
        link = soup.new_tag('a', href=entry['output'])
        link['data-doc-link'] = entry['id']
        link['data-nav-group'] = entry.get('navGroup', entry.get('navLabel', entry['id'].upper()))
        if entry.get('parentId'):
            link['data-parent-id'] = entry['parentId']
            link['class'] = ['nav-child']
        link.string = entry.get('navLabel', entry['id'].upper())
        if entry['id'] == doc['id']:
            link['aria-current'] = 'page'
            link['class'] = list(dict.fromkeys((link.get('class') or []) + ['active']))
        nav.append(link)


def _append_source_content(soup: BeautifulSoup, source_main: Tag, doc_id: str) -> tuple[Tag, dict]:
    main = soup.select_one('#doc-content')
    main['data-doc-id'] = doc_id
    for child in list(source_main.contents):
        if isinstance(child, str) and not child.strip():
            continue
        main.append(child.extract())

    for heading in main.find_all(['h2', 'h3', 'h4']):
        heading_text = text(heading)
        # Canonical headings put the concise title immediately after the number
        # and the status at the end. Accept the former status-first form as a
        # compatibility path for existing translated projects.
        title_status = re.match(
            r"(?:Проблема|Issue)\s+#(\d+)\s*(?:[—-]|·)\s*(.+?)\s*(?:[—-]|·)\s*(Отсутствует|Частично|Решено|Missing|Partial|Resolved)\s*$",
            heading_text, re.I
        )
        status_title = re.match(
            r"(?:Проблема|Issue)\s+#(\d+)\s*(?:[—-]|·)\s*(Отсутствует|Частично|Решено|Missing|Partial|Resolved)\s*(?:[—-]|·)\s*(.+)",
            heading_text, re.I
        )
        if title_status:
            issue_number, issue_title, raw_status = title_status.group(1, 2, 3)
        elif status_title:
            issue_number, raw_status, issue_title = status_title.group(1, 2, 3)
        else:
            continue
        heading['class'] = list(dict.fromkeys((heading.get('class') or []) + ['issue-heading']))
        heading.clear()
        number = soup.new_tag('span', attrs={'class': 'issue-number'})
        number.string = f"Проблема #{issue_number}"
        title = soup.new_tag('span')
        title.string = issue_title
        heading.extend([number, ' ', title])
        status = raw_status.casefold()
        status_map = {
            'отсутствует': 'отсутствует', 'missing': 'отсутствует',
            'частично': 'частично', 'partial': 'частично',
            'решено': 'решено', 'resolved': 'решено',
        }
        status = status_map.get(status)
        issue_table = heading.find_next('table')
        if status and issue_table:
            issue_table['data-issue-status'] = status
            badge = soup.new_tag('span', attrs={'class': 'issue-status-badge', 'data-status': status})
            badge.string = status.capitalize()
            heading.append(' ')
            heading.append(badge)
        elif issue_table:
            rows = get_rows(issue_table)
            cells = direct_cells(rows[0]) if rows else []
            if len(cells) >= 2 and text(cells[0]).casefold() in {'статус решения', 'decision status'}:
                status = text(cells[1]).casefold()
                issue_table['data-issue-status'] = status
                badge = soup.new_tag('span', attrs={'class': 'issue-status-badge', 'data-status': status})
                badge.string = text(cells[1]).capitalize()
                heading.append(' ')
                heading.append(badge)

    existing = [node.get('data-anchor-id') for node in main.select('[data-anchor-id]') if node.get('data-anchor-id')]
    duplicates = sorted({item for item in existing if existing.count(item) > 1})
    if duplicates:
        raise ValueError(f"Duplicate generated anchors in {doc_id}: {duplicates[:6]}")
    suffixes = [int(match.group(1)) for anchor in existing if (match := re.search(r'-a(\d+)$', anchor))]
    return main, {'next': max(suffixes, default=0), 'used': set(existing)}


def _prepare_document_shell(project: dict, doc: dict, all_docs: list[dict], shell_text: str,
                            source_main: Tag, source_revision: str) -> tuple[BeautifulSoup, Tag, dict, str, list[str]]:
    soup = BeautifulSoup(shell_text, 'html.parser')
    source_language, target_languages, default_language = _configure_language_selector(soup, project)
    _set_document_metadata(soup, project, doc, source_language, default_language,
                           target_languages, source_revision)
    _populate_document_navigation(soup, doc, all_docs)
    main, state = _append_source_content(soup, source_main, doc['id'])
    return soup, main, state, source_language, target_languages


def _decorate_tables(soup: BeautifulSoup, main: Tag, doc_id: str, state: dict) -> list[Tag]:
    # Tables receive semantic classes, content-weighted column layouts, row indices and review controls.
    tables = list(main.find_all('table'))
    for index, table in enumerate(tables, start=1):
        kind = classify_table(table)
        table['data-table-kind'] = kind
        table['class'] = list(dict.fromkeys((table.get('class') or []) + ['doc-table', f'table-{kind}']))
        table['data-table-index'] = str(index)
        table_id = add_anchor(table, doc_id, 'table', state)
        rows = get_rows(table)
        colgroup = table.find('colgroup', recursive=False)
        if colgroup:
            colgroup.decompose()
        ncols = max((len(direct_cells(row)) for row in rows), default=0)
        widths = calculate_column_widths(table, ncols)
        if widths:
            colgroup = soup.new_tag('colgroup')
            for width in widths:
                colgroup.append(soup.new_tag('col', attrs={'style': f'width:{width:.3f}%'}))
            table.insert(0, colgroup)
            tokens = []
            for cell in table.find_all(['th', 'td']):
                value = re.sub(r'https?://\S+', '', text(cell))
                tokens.extend(re.findall(r'[^\s]+', value))
            longest = max((len(token) for token in tokens), default=0)
            # Nine-column tester tables use the sum of their content-derived minimums.
            # Long descriptions wrap; compact metadata stays narrow; the wrapper scrolls if needed.
            if kind == "parameters" and ncols == 9:
                min_width_ch = max(112, sum(_parameter_column_min_widths(table, ncols)))
            else:
                min_width_ch = max(68, ncols * 28, longest * ncols + ncols * 4)
            table['style'] = f'--table-min-width: {min_width_ch}ch'
            table['data-content-widths'] = 'true'
            table['data-column-widths'] = ','.join(f'{width:.3f}' for width in widths)
        # CamelCase identifiers are visually separated without changing their text content.
        for code in table.find_all('code'):
            identifier = code.get_text()
            if re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', identifier):
                parts = re.split(r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', identifier)
                if len(parts) > 1:
                    code.clear()
                    for part_index, part in enumerate(parts):
                        segment = soup.new_tag('span', attrs={'class': 'camel-part'})
                        segment.string = part
                        code.append(segment)

        for row_index, row in enumerate(rows, start=1):
            add_anchor(row, doc_id, 'table-row', state)
            row['data-row-index'] = str(row_index)
            cells = direct_cells(row)
            if kind == 'issue' and len(cells) == 2:
                cells[0]['class'] = list(dict.fromkeys((cells[0].get('class') or []) + ['issue-key']))
                cells[1]['class'] = list(dict.fromkeys((cells[1].get('class') or []) + ['issue-value']))
                label = text(cells[0]).lower()
                if any(marker in label for marker in ('статус решения', 'decision status')):
                    row['data-issue-status'] = text(cells[1]).lower()
            elif kind in {'parameters', 'glossary', 'abbreviations', 'libraries', 'strategies', 'changelog', 'symbols', 'reference'} and row_index > 1 and cells:
                cells[0]['class'] = list(dict.fromkeys((cells[0].get('class') or []) + ['table-key']))
                if not cells[0].find(['strong', 'b']):
                    strong = soup.new_tag('strong')
                    for child in list(cells[0].contents):
                        strong.append(child.extract())
                    cells[0].append(strong)
        thead = table.find('thead', recursive=False)
        if thead:
            for th in thead.find_all('th'):
                th['scope'] = 'col'

        scroll = table.find_parent('div', class_='table-scroll')
        if scroll is None:
            scroll = soup.new_tag('div', attrs={'class': 'table-scroll'})
            table.wrap(scroll)
        wrapper = soup.new_tag('div', attrs={
            'class': ['reviewable-wrap', 'table-reviewable-wrap', f'table-wrap-{kind}'],
            'data-review-anchor': table_id,
        })
        scroll.wrap(wrapper)
        wrapper.append(make_button(soup, table_id))
        table['data-translation-target'] = 'true'

    return tables


def _decorate_blocks(soup: BeautifulSoup, main: Tag, doc_id: str, state: dict) -> None:
    # Add anchors and review affordances to prose, headings, lists, quotes and figures.
    blocks = list(main.select('h1,h2,h3,h4,h5,h6,p,blockquote,ul,ol,pre,figure'))
    for element in blocks:
        if element.find_parent('table'):
            continue
        if element.find_parent(class_='reviewable-wrap'):
            continue
        kind = {
            'h1':'heading','h2':'heading','h3':'heading','h4':'heading','h5':'heading','h6':'heading',
            'p':'paragraph','blockquote':'quote','ul':'list','ol':'list','pre':'code','figure':'figure'
        }.get(element.name, 'block')
        anchor_id = add_anchor(element, doc_id, kind, state)
        wrapper = soup.new_tag('div', attrs={'class': 'reviewable-wrap', 'data-review-anchor': anchor_id})
        element.wrap(wrapper)
        wrapper.append(make_button(soup, anchor_id))
        if element.name == 'p' and re.match(r'^Рисунок\s+[A-ZА-ЯЁ0-9-]+', text(element), re.IGNORECASE):
            element['class'] = list(dict.fromkeys((element.get('class') or []) + ['figure-caption']))
            previous = element.find_previous_sibling('p')
            if previous and previous.find('img'):
                previous['class'] = list(dict.fromkeys((previous.get('class') or []) + ['figure-image']))
        elif element.name == 'p' and element.find('img') and not text(element):
            element['class'] = list(dict.fromkeys((element.get('class') or []) + ['figure-image']))

        source_reference_entry = (
            element.name == 'p'
            and re.match(r'^\[S\d+\]', text(element)) is not None
            and re.search(r'https?://', text(element)) is not None
        )
        standalone_equation = element.name == 'p' and 'math-equation' in (element.get('class') or [])
        image_only_paragraph = element.name == 'p' and element.find('img') and not text(element)
        if kind in {'heading', 'paragraph', 'quote', 'list'} and not (source_reference_entry or standalone_equation or image_only_paragraph):
            element['data-translation-target'] = 'true'



def _add_section_relations(main: Tag, doc_id: str, related_index: dict) -> None:
    # Top-level section links are explicit and reciprocal. The browser uses them on the document switch.
    for heading in main.select('h1[data-anchor-id]'):
        targets = related_index.get(doc_id, {}).get(heading.get('data-anchor-id'), [])
        if not targets:
            raise ValueError(f"Missing counterpart for {doc_id}:{heading.get('data-anchor-id')}")
        heading['data-related-sections'] = json.dumps(targets, ensure_ascii=False, separators=(',', ':'))



def _format_mathml(main: Tag, soup: BeautifulSoup) -> None:
    # Standalone MathML expressions get a centered block layout; textual definitions remain inline.
    for paragraph in main.select('p:has(> math[display="inline"])'):
        math_node = paragraph.find('math', recursive=False)
        if math_node is None:
            continue
        outside_text = ''.join(str(node) for node in paragraph.contents if node is not math_node).strip()
        if outside_text in {'()', '( )'}:
            for node in list(paragraph.contents):
                if node is not math_node:
                    node.extract()
            math_node['display'] = 'block'
            paragraph['class'] = list(dict.fromkeys((paragraph.get('class') or []) + ['math-equation']))



def _link_source_citations(main: Tag, soup: BeautifulSoup) -> None:
    # Every [S#] citation links directly to its matching external source.
    source_urls = {}
    for paragraph in main.find_all(['p','li']):
        paragraph_text = text(paragraph)
        match = re.match(r'^\[(S\d+)\]', paragraph_text)
        if not match:
            continue
        urls = re.findall(r'https?://[^\s<>]+', paragraph_text)
        if urls:
            source_urls[match.group(1)] = urls[0].rstrip('.,;)')
    for text_node in list(main.find_all(string=True)):
        if text_node.find_parent(['a','script','style','math']):
            continue
        raw = str(text_node)
        if '[S' not in raw:
            continue
        matches = list(re.finditer(r'\[(S\d+)\]', raw))
        if not matches:
            continue
        last = 0
        for match in matches:
            source_id = match.group(1)
            if match.start() > last:
                text_node.insert_before(NavigableString(raw[last:match.start()]))
            if source_id in source_urls:
                link = soup.new_tag('a', href=source_urls[source_id], attrs={'class':'source-reference-link','target':'_blank','rel':'noopener noreferrer'})
                link.string = match.group(0)
                text_node.insert_before(link)
            else:
                text_node.insert_before(NavigableString(match.group(0)))
            last = match.end()
        if last < len(raw):
            text_node.insert_before(NavigableString(raw[last:]))
        text_node.extract()



def _prepare_images(main: Tag, doc: dict) -> None:
    # Keep project-owned images relative and local.
    for image in main.select('img[src]'):
        src = image.get('src', '')
        if src.startswith(('http://', 'https://', '/', 'file://')):
            raise ValueError(f"External/absolute image path in {doc.get('id', '<unknown>')}: {src}")
        image['loading'] = 'lazy'
        image['decoding'] = 'async'
        image['class'] = list(dict.fromkeys((image.get('class') or []) + ['doc-image', 'zoomable-image']))
        image['data-image-zoom'] = 'true'
        image['tabindex'] = '0'
        image['role'] = 'button'
        image['title'] = 'Click to enlarge'

        if not image.get('alt'):
            image['alt'] = f"Illustration for {doc['title']}"



def _set_document_footer(soup: BeautifulSoup, project: dict, doc: dict) -> None:
    footer = soup.select_one('#document-footer')
    footer.string = (
        f"{doc['title']} · release {release_version(project)} · document revision "
        f"{doc.get('version', '0.1')} · solution {project.get('solutionVersion', '1')} · "
        f"editor {project.get('editorVersion', '1')} · offline document"
    )



def build_one(project: dict, doc: dict, all_docs: list[dict], shell_text: str, related_index: dict) -> None:
    doc_id, source_main, output_path, source_revision = _load_anchored_source(doc, DATA_ROOT)
    soup, main, state, _, _ = _prepare_document_shell(project, doc, all_docs, shell_text, source_main, source_revision)
    tables = _decorate_tables(soup, main, doc_id, state)
    _decorate_blocks(soup, main, doc_id, state)
    _add_section_relations(main, doc_id, related_index)
    _format_mathml(main, soup)
    _link_source_citations(main, soup)
    _prepare_images(main, doc)
    _set_document_footer(soup, project, doc)
    output = output_path
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('<!doctype html>\n' + str(soup), encoding='utf-8')
    print(f"Built {output.relative_to(ROOT)} ({len(main.select('[data-anchor-id]'))} anchors, {len(tables)} tables)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, help="Host documentation project root")
    args = parser.parse_args()
    global ROOT, DATA_ROOT, PROJECT_FILE
    ROOT = resolve_project_root(args.project_root)
    DATA_ROOT = ROOT / 'data'
    PROJECT_FILE = DATA_ROOT / 'project.json'
    if not PROJECT_FILE.is_file() or not TEMPLATE_FILE.is_file():
        print('Missing data/project.json or editor/assets/templates/document-shell.html', file=sys.stderr)
        return 2
    project = json.loads(PROJECT_FILE.read_text(encoding='utf-8'))
    required = ['projectId', 'projectName', 'solutionVersion', 'editorVersion', 'documentVersion', 'releaseVersion', 'documents', 'sectionRelations']
    missing = [key for key in required if key not in project]
    if missing:
        print(f'Missing project metadata: {missing}', file=sys.stderr)
        return 2
    docs = project['documents']
    if not isinstance(docs, list) or not docs:
        print('project.json must contain at least one document', file=sys.stderr)
        return 2
    ids = [doc.get('id') for doc in docs]
    outputs = [doc.get('output') for doc in docs]
    if len(ids) != len(set(ids)) or len(outputs) != len(set(outputs)):
        print('Document ids and output paths must be unique', file=sys.stderr)
        return 2
    shell = TEMPLATE_FILE.read_text(encoding='utf-8')
    relation_index = build_relation_index(project, docs)
    for doc in docs:
        for key in ['id', 'title', 'source', 'output']:
            if not doc.get(key):
                raise ValueError(f'Document entry lacks {key}: {doc}')
        build_one(project, doc, docs, shell, relation_index)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
