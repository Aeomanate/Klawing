"""Git-tracked chapter and cumulative paragraph reading progress."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path


READING_FORMAT = "designdocs-reading-progress"
READING_SCHEMA_VERSION = 3
BLOCK_KINDS = {"heading", "paragraph", "table-row", "list-item", "quote", "figure", "code"}
PARAGRAPH_KEY = re.compile(r"[0-9a-f]{8}:[1-9][0-9]{0,4}")
BLOCK_KEY = PARAGRAPH_KEY


def reading_path(root: Path, document_id: str) -> Path:
    return root / "data" / "reviews" / f"{document_id.upper()}.reading.json"


def _paragraph_keys(blocks: list[dict]) -> list[str]:
    occurrences: dict[str, int] = {}
    keys = []
    for item in blocks:
        if item.get("kind") != "paragraph":
            continue
        digest = item["hash"]
        occurrences[digest] = occurrences.get(digest, 0) + 1
        keys.append(f"{digest}:{occurrences[digest]}")
    return keys


def _block_keys(blocks: list[dict], kind: str = "table-row") -> list[str]:
    occurrences: dict[str, int] = {}
    keys = []
    for item in blocks:
        if item.get("kind") != kind:
            continue
        digest = item["hash"]
        occurrences[digest] = occurrences.get(digest, 0) + 1
        keys.append(f"{digest}:{occurrences[digest]}")
    return keys


def empty_state(project_id: str, document_id: str, document_version: str) -> dict:
    return {
        "format": READING_FORMAT,
        "schemaVersion": READING_SCHEMA_VERSION,
        "projectId": project_id,
        "documentId": document_id,
        "documentVersion": document_version,
        "knownChapters": [],
        "readChapters": [],
        "readParagraphs": {},
        "readBlocks": {},
        "baselineBlocks": {},
        "baselineRevisions": {},
    }


def clean_state(payload: dict, project_id: str, document_id: str, document_version: str) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Reading progress must be a JSON object.")
    schema = payload.get("schemaVersion")
    if payload.get("format") != READING_FORMAT or schema not in {1, 2, READING_SCHEMA_VERSION}:
        raise ValueError("Unsupported reading-progress format.")
    if payload.get("projectId") != project_id or payload.get("documentId") != document_id:
        raise ValueError("Reading progress belongs to another project or document.")

    known = payload.get("knownChapters", [])
    read = payload.get("readChapters", [])
    baselines = payload.get("baselineBlocks", {})
    revisions = payload.get("baselineRevisions", {})
    paragraph_progress = payload.get("readParagraphs", {})
    block_progress = payload.get("readBlocks", {})

    if not isinstance(known, list) or len(known) > 500 or not all(isinstance(x, str) and 0 < len(x) <= 200 for x in known):
        raise ValueError("knownChapters must contain at most 500 chapter titles.")
    if len(set(known)) != len(known):
        raise ValueError("knownChapters contains duplicate titles.")
    if not isinstance(read, list) or len(read) > 500 or not all(isinstance(x, str) and x in known for x in read):
        raise ValueError("readChapters must reference known chapter titles.")
    if len(set(read)) != len(read):
        raise ValueError("readChapters contains duplicate titles.")
    if not isinstance(baselines, dict) or len(baselines) > 500:
        raise ValueError("baselineBlocks must be a chapter-to-blocks object.")
    if not isinstance(revisions, dict) or len(revisions) > 500 or any(
        k not in known or not isinstance(v, str) or len(v) > 32 for k, v in revisions.items()
    ):
        raise ValueError("baselineRevisions must map known chapters to short revision strings.")

    cleaned_baselines = {}
    for chapter, blocks in baselines.items():
        if chapter not in known or not isinstance(blocks, list) or len(blocks) > 20000:
            raise ValueError(f"Invalid baseline for chapter {chapter!r}.")
        rows = []
        for item in blocks:
            if not isinstance(item, dict):
                raise ValueError("Each baseline block must be an object.")
            kind, digest = item.get("kind"), item.get("hash")
            if kind not in BLOCK_KINDS:
                raise ValueError(f"Unsupported baseline block kind: {kind!r}.")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{8}", digest):
                raise ValueError("Baseline block hash must be an eight-character hexadecimal string.")
            rows.append({"kind": kind, "hash": digest})
        cleaned_baselines[chapter] = rows

    if schema == 1:
        # Preserve the six existing chapter-level confirmations as read paragraphs.
        cleaned_paragraphs = {
            chapter: _paragraph_keys(cleaned_baselines.get(chapter, []))
            for chapter in read
        }
    else:
        if not isinstance(paragraph_progress, dict) or len(paragraph_progress) > 500:
            raise ValueError("readParagraphs must be a chapter-to-paragraph-keys object.")
        cleaned_paragraphs = {}
        for chapter, keys in paragraph_progress.items():
            if chapter not in known or not isinstance(keys, list) or len(keys) > 20000:
                raise ValueError(f"Invalid paragraph progress for chapter {chapter!r}.")
            if not all(isinstance(key, str) and PARAGRAPH_KEY.fullmatch(key) for key in keys):
                raise ValueError(f"Invalid paragraph identity in chapter {chapter!r}.")
            if len(set(keys)) != len(keys):
                raise ValueError(f"Duplicate paragraph identities in chapter {chapter!r}.")
            cleaned_paragraphs[chapter] = list(keys)

    if schema >= 3:
        if not isinstance(block_progress, dict) or len(block_progress) > 500:
            raise ValueError("readBlocks must be a chapter-to-block-keys object.")
        cleaned_blocks = {}
        for chapter, keys in block_progress.items():
            if chapter not in known or not isinstance(keys, list) or len(keys) > 20000:
                raise ValueError(f"Invalid block progress for chapter {chapter!r}.")
            if not all(isinstance(key, str) and BLOCK_KEY.fullmatch(key) for key in keys):
                raise ValueError(f"Invalid block identity in chapter {chapter!r}.")
            if len(set(keys)) != len(keys):
                raise ValueError(f"Duplicate block identities in chapter {chapter!r}.")
            cleaned_blocks[chapter] = list(keys)
    else:
        # A legacy chapter confirmation covered the entire chapter, including table rows.
        cleaned_blocks = {
            chapter: _block_keys(cleaned_baselines.get(chapter, []))
            for chapter in read
        }

    cleaned_read = list(read)
    for chapter in list(cleaned_read):
        expected_rows = set(_block_keys(cleaned_baselines.get(chapter, [])))
        if chapter not in cleaned_blocks:
            # Schema-v3 files written during the initial migration may omit row progress.
            cleaned_blocks[chapter] = sorted(expected_rows)
        elif not expected_rows.issubset(set(cleaned_blocks[chapter])):
            # A chapter cannot remain fully read when one of its table rows is unchecked.
            cleaned_read.remove(chapter)

    return {
        "format": READING_FORMAT,
        "schemaVersion": READING_SCHEMA_VERSION,
        "projectId": project_id,
        "documentId": document_id,
        "documentVersion": document_version,
        "knownChapters": list(known),
        "readChapters": cleaned_read,
        "readParagraphs": cleaned_paragraphs,
        "readBlocks": cleaned_blocks,
        "baselineBlocks": cleaned_baselines,
        "baselineRevisions": {k: v for k, v in revisions.items() if k in cleaned_baselines},
    }


def load_reading_state(root: Path, project_id: str, document_id: str, document_version: str) -> dict:
    path = reading_path(root, document_id)
    if not path.is_file():
        return empty_state(project_id, document_id, document_version)
    payload = json.loads(path.read_text(encoding="utf-8"))
    return clean_state(payload, project_id, document_id, document_version)


def save_reading_state(root: Path, payload: dict, project_id: str, document_id: str, document_version: str) -> dict:
    state = clean_state(payload, project_id, document_id, document_version)
    path = reading_path(root, document_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(state, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {
        "saved": True,
        "path": path.relative_to(root).as_posix(),
        "bytesWritten": len(encoded),
        "stateHash": hashlib.sha256(encoded).hexdigest(),
    }
