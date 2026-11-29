"""Git-tracked chapter reading progress and paragraph/table baselines."""
from __future__ import annotations
import json
import os
import re
import tempfile
from pathlib import Path


def reading_path(root: Path, document_id: str) -> Path:
    return root / 'data' / 'reviews' / f'{document_id.upper()}.reading.json'


def empty_state(project_id: str, document_id: str, document_version: str) -> dict:
    return {
        'format': 'designdocs-reading-progress', 'schemaVersion': 1,
        'projectId': project_id, 'documentId': document_id,
        'documentVersion': document_version, 'knownChapters': [],
        'readChapters': [], 'baselineBlocks': {}, 'baselineRevisions': {},
    }


def clean_state(payload: dict, project_id: str, document_id: str, document_version: str) -> dict:
    if not isinstance(payload, dict):
        raise ValueError('Reading progress must be a JSON object.')
    if payload.get('format') != 'designdocs-reading-progress' or payload.get('schemaVersion') != 1:
        raise ValueError('Unsupported reading-progress format.')
    if payload.get('projectId') != project_id or payload.get('documentId') != document_id:
        raise ValueError('Reading progress belongs to another project or document.')
    known = payload.get('knownChapters', [])
    read = payload.get('readChapters', [])
    baselines = payload.get('baselineBlocks', {})
    revisions = payload.get('baselineRevisions', {})
    if not isinstance(known, list) or len(known) > 500 or not all(isinstance(x, str) and 0 < len(x) <= 200 for x in known):
        raise ValueError('knownChapters must contain at most 500 chapter titles.')
    if len(set(known)) != len(known):
        raise ValueError('knownChapters contains duplicate titles.')
    if not isinstance(read, list) or len(read) > 500 or not all(isinstance(x, str) and x in known for x in read):
        raise ValueError('readChapters must reference known chapter titles.')
    if len(set(read)) != len(read):
        raise ValueError('readChapters contains duplicate titles.')
    if not isinstance(baselines, dict) or len(baselines) > 500:
        raise ValueError('baselineBlocks must be a chapter-to-blocks object.')
    if not isinstance(revisions, dict) or len(revisions) > 500 or any(k not in known or not isinstance(v, str) or len(v) > 32 for k, v in revisions.items()):
        raise ValueError('baselineRevisions must map known chapters to short revision strings.')
    cleaned = {}
    for chapter, blocks in baselines.items():
        if chapter not in known or not isinstance(blocks, list) or len(blocks) > 20000:
            raise ValueError(f'Invalid baseline for chapter {chapter!r}.')
        rows = []
        for item in blocks:
            if not isinstance(item, dict):
                raise ValueError('Each baseline block must be an object.')
            kind, digest = item.get('kind'), item.get('hash')
            if kind not in {'heading', 'paragraph', 'table-row', 'list-item', 'quote', 'figure'}:
                raise ValueError(f'Unsupported baseline block kind: {kind!r}.')
            if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{8}', digest):
                raise ValueError('Baseline block hash must be an eight-character hexadecimal string.')
            rows.append({'kind': kind, 'hash': digest})
        cleaned[chapter] = rows
    return {
        'format': 'designdocs-reading-progress', 'schemaVersion': 1,
        'projectId': project_id, 'documentId': document_id,
        'documentVersion': document_version,
        'knownChapters': list(known), 'readChapters': list(read),
        'baselineBlocks': cleaned, 'baselineRevisions': {k: v for k, v in revisions.items() if k in cleaned},
    }


def load_reading_state(root: Path, project_id: str, document_id: str, document_version: str) -> dict:
    path = reading_path(root, document_id)
    if not path.is_file():
        return empty_state(project_id, document_id, document_version)
    payload = json.loads(path.read_text(encoding='utf-8'))
    return clean_state(payload, project_id, document_id, document_version)


def save_reading_state(root: Path, payload: dict, project_id: str, document_id: str, document_version: str) -> dict:
    state = clean_state(payload, project_id, document_id, document_version)
    path = reading_path(root, document_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(state, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    fd, temporary = tempfile.mkstemp(prefix=f'.{path.name}.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {'saved': True, 'path': path.relative_to(root).as_posix(), 'bytesWritten': len(encoded)}
