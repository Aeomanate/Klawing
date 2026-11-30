"""Append-only reading progress, stored as independent chapter events."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

READING_FORMAT = "designdocs-reading-progress"
READING_SCHEMA_VERSION = 4
EVENT_FORMAT = "designdocs-reading-event"
BLOCK_KINDS = {"heading", "paragraph", "table-row", "list-item", "quote", "figure", "code"}
KEY_PATTERN = re.compile(r"[0-9a-f]{8}:[1-9][0-9]{0,4}\Z")
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}\Z")
_LOCK = threading.RLock()


def _safe_id(value: Any) -> str:
    if not isinstance(value, str) or not ID_PATTERN.fullmatch(value):
        raise ValueError("Invalid reading-event ID.")
    return value


def _event_path(root: Path, document_id: str) -> Path:
    if not isinstance(document_id, str) or not document_id.isascii() or not document_id.isidentifier():
        raise ValueError("Invalid document ID.")
    return root / "data" / "reviews" / (document_id.upper() + ".reading") / "events"


def _clean_blocks(value: Any, chapter: str) -> list[dict]:
    if not isinstance(value, list) or len(value) > 20000:
        raise ValueError("Invalid baseline blocks for chapter " + chapter)
    result = []
    for item in value:
        if not isinstance(item, dict) or item.get("kind") not in BLOCK_KINDS:
            raise ValueError("Unsupported baseline block kind in " + chapter)
        digest = item.get("hash")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{8}", digest):
            raise ValueError("Baseline block hash must be eight hexadecimal characters.")
        result.append({"kind": item["kind"], "hash": digest})
    return result


def _clean_keys(value: Any, chapter: str, label: str) -> list[str]:
    if not isinstance(value, list) or len(value) > 20000:
        raise ValueError("Invalid " + label + " for chapter " + chapter)
    if not all(isinstance(key, str) and KEY_PATTERN.fullmatch(key) for key in value):
        raise ValueError("Invalid " + label + " identity in chapter " + chapter)
    if len(set(value)) != len(value):
        raise ValueError("Duplicate " + label + " identity in chapter " + chapter)
    return sorted(value)


def empty_state(project_id: str, document_id: str, document_version: str) -> dict:
    return {
        "format": READING_FORMAT, "schemaVersion": READING_SCHEMA_VERSION,
        "projectId": project_id, "documentId": document_id, "documentVersion": document_version,
        "knownChapters": [], "readChapters": [], "readParagraphs": {}, "readBlocks": {},
        "baselineBlocks": {}, "baselineRevisions": {}, "chapterUpdatedAt": {},
    }


def clean_state(payload: dict, project_id: str, document_id: str, document_version: str) -> dict:
    if not isinstance(payload, dict) or payload.get("format") != READING_FORMAT or payload.get("schemaVersion") != READING_SCHEMA_VERSION:
        raise ValueError("Unsupported reading-progress format.")
    if payload.get("projectId") != project_id or payload.get("documentId") != document_id:
        raise ValueError("Reading progress belongs to another project or document.")
    known = payload.get("knownChapters", [])
    read = payload.get("readChapters", [])
    if not isinstance(known, list) or len(known) > 500 or not all(isinstance(x, str) and 0 < len(x) <= 200 for x in known):
        raise ValueError("knownChapters must contain at most 500 chapter titles.")
    if len(set(known)) != len(known):
        raise ValueError("knownChapters contains duplicate titles.")
    if not isinstance(read, list) or len(read) > 500 or not all(isinstance(x, str) and x in known for x in read):
        raise ValueError("readChapters must reference known chapter titles.")
    if len(set(read)) != len(read):
        raise ValueError("readChapters contains duplicate titles.")

    maps = {}
    for field in ("readParagraphs", "readBlocks"):
        raw = payload.get(field, {})
        if not isinstance(raw, dict) or len(raw) > 500:
            raise ValueError(field + " must be a chapter-to-keys object.")
        if any(chapter not in known for chapter in raw):
            raise ValueError(field + " references an unknown chapter.")
        maps[field] = {chapter: _clean_keys(keys, chapter, field) for chapter, keys in raw.items()}

    raw_baselines = payload.get("baselineBlocks", {})
    raw_revisions = payload.get("baselineRevisions", {})
    raw_timestamps = payload.get("chapterUpdatedAt", {})
    for field, raw in (("baselineBlocks", raw_baselines), ("baselineRevisions", raw_revisions), ("chapterUpdatedAt", raw_timestamps)):
        if not isinstance(raw, dict) or len(raw) > 500:
            raise ValueError(field + " must be a chapter-to-value object.")
        if any(chapter not in known for chapter in raw):
            raise ValueError(field + " references an unknown chapter.")

    baselines = {chapter: _clean_blocks(blocks, chapter) for chapter, blocks in raw_baselines.items()}
    revisions = {}
    for chapter, revision in raw_revisions.items():
        if not isinstance(revision, str) or len(revision) > 32:
            raise ValueError("Invalid baseline revision for chapter " + chapter)
        revisions[chapter] = revision
    timestamps = {}
    for chapter, stamp in raw_timestamps.items():
        if not isinstance(stamp, str) or len(stamp) > 40:
            raise ValueError("Invalid chapter update timestamp for " + chapter)
        timestamps[chapter] = stamp

    clean_read = list(read)
    for chapter in clean_read[:]:
        expected_rows: set[str] = set()
        occurrences: dict[str, int] = {}
        for item in baselines.get(chapter, []):
            if item["kind"] == "table-row":
                digest = item["hash"]
                occurrences[digest] = occurrences.get(digest, 0) + 1
                expected_rows.add(digest + ":" + str(occurrences[digest]))
        if not expected_rows.issubset(set(maps["readBlocks"].get(chapter, []))):
            clean_read.remove(chapter)

    return {
        "format": READING_FORMAT, "schemaVersion": READING_SCHEMA_VERSION,
        "projectId": project_id, "documentId": document_id, "documentVersion": document_version,
        "knownChapters": list(known), "readChapters": clean_read,
        "readParagraphs": maps["readParagraphs"], "readBlocks": maps["readBlocks"],
        "baselineBlocks": baselines, "baselineRevisions": revisions, "chapterUpdatedAt": timestamps,
    }


def _read_events(root: Path, document_id: str) -> list[dict]:
    directory = _event_path(root, document_id)
    if not directory.exists():
        return []
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Reading-event path is not a directory.")
    result = []
    for path in sorted(directory.glob("*.json")):
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unsafe reading event: " + str(path))
        event = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(event, dict):
            raise ValueError("Reading event must be an object.")
        result.append(event)
    return result


def _latest(records: list[dict]) -> dict | None:
    return max(records, key=lambda item: (item.get("createdAt", ""), item["id"])) if records else None


def load_reading_state(root: Path, project_id: str, document_id: str, document_version: str) -> dict:
    events = _read_events(root, document_id)
    grouped: dict[tuple[str, str, str], list[dict]] = {}
    seen: set[str] = set()
    chapter_timestamps: dict[str, str] = {}
    for event in events:
        if event.get("format") != EVENT_FORMAT or event.get("schemaVersion") != 1:
            raise ValueError("Unsupported reading event format.")
        event_id = _safe_id(event.get("id"))
        if event_id in seen:
            raise ValueError("Duplicate reading event ID: " + event_id)
        seen.add(event_id)
        title = event.get("chapterTitle")
        if not isinstance(title, str) or not title or len(title) > 200:
            raise ValueError("Reading event has an invalid chapter title.")
        stamp = str(event.get("createdAt") or "")
        if stamp > chapter_timestamps.get(title, ""):
            chapter_timestamps[title] = stamp
        event_type = event.get("type")
        if event_type not in {"known", "baseline", "chapter", "paragraph", "block"}:
            raise ValueError("Unsupported reading event type: " + str(event_type))
        if event_type == "known":
            if not isinstance(event.get("known"), bool):
                raise ValueError("Known-chapter event requires a boolean.")
            if not isinstance(event.get("order", 0), int) or event.get("order", 0) < 0:
                raise ValueError("Invalid known-chapter order.")
            key = ""
        elif event_type == "baseline":
            event["blocks"] = _clean_blocks(event.get("blocks", []), title)
            if not isinstance(event.get("revision", ""), str) or not isinstance(event.get("clear", False), bool):
                raise ValueError("Invalid baseline event.")
            key = ""
        elif event_type == "chapter":
            if not isinstance(event.get("read"), bool):
                raise ValueError("Chapter progress value must be boolean.")
            key = ""
        else:
            key = event.get("key")
            if not isinstance(key, str) or not KEY_PATTERN.fullmatch(key) or not isinstance(event.get("read"), bool):
                raise ValueError("Invalid paragraph/table-row progress event.")
        grouped.setdefault((title, event_type, key), []).append(event)

    titles = {title for title, _, _ in grouped}
    known_chapters = []
    order_by_title = {}
    for title in titles:
        latest = _latest(grouped.get((title, "known", ""), []))
        if latest is None or latest["known"]:
            order_by_title[title] = latest.get("order", 0) if latest else 0
            known_chapters.append(title)
    known_chapters.sort(key=lambda title: (order_by_title.get(title, 0), title))
    active = set(known_chapters)

    read_chapters, read_paragraphs, read_blocks = [], {}, {}
    baseline_blocks, baseline_revisions, updated_at = {}, {}, {}
    for title in known_chapters:
        chapter_event = _latest(grouped.get((title, "chapter", ""), []))
        if chapter_event and chapter_event["read"]:
            read_chapters.append(title)
        baseline = _latest(grouped.get((title, "baseline", ""), []))
        if baseline and not baseline.get("clear", False):
            baseline_blocks[title] = baseline["blocks"]
            baseline_revisions[title] = baseline.get("revision", "")
        for event_type, destination in (("paragraph", read_paragraphs), ("block", read_blocks)):
            keys = []
            event_keys = {key for chapter, kind, key in grouped if chapter == title and kind == event_type}
            for key in event_keys:
                latest = _latest(grouped[(title, event_type, key)])
                if latest and latest["read"]:
                    keys.append(key)
            if keys:
                destination[title] = sorted(keys)
        if chapter_timestamps.get(title):
            updated_at[title] = chapter_timestamps[title]

    return clean_state({
        "format": READING_FORMAT, "schemaVersion": READING_SCHEMA_VERSION,
        "projectId": project_id, "documentId": document_id, "documentVersion": document_version,
        "knownChapters": known_chapters, "readChapters": read_chapters,
        "readParagraphs": read_paragraphs, "readBlocks": read_blocks,
        "baselineBlocks": baseline_blocks, "baselineRevisions": baseline_revisions,
        "chapterUpdatedAt": updated_at,
    }, project_id, document_id, document_version)


def _write_event(directory: Path, event: dict) -> bool:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (event["id"] + ".json")
    encoded = (json.dumps(event, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != event:
            raise ValueError("Immutable reading-event ID collision: " + event["id"])
        return False
    fd, temporary = tempfile.mkstemp(prefix="." + event["id"] + ".", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
            return True
        except FileExistsError:
            if json.loads(path.read_text(encoding="utf-8")) != event:
                raise ValueError("Immutable reading-event ID collision: " + event["id"])
            return False
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def save_reading_events(root: Path, payload: dict, project_id: str, document_id: str, document_version: str) -> dict:
    started = time.perf_counter()
    if not isinstance(payload, dict) or payload.get("format") != "designdocs-reading-events" or payload.get("schemaVersion") != 1:
        raise ValueError("Unsupported reading-event payload.")
    if payload.get("projectId") != project_id or payload.get("documentId") != document_id:
        raise ValueError("Reading events belong to another project or document.")
    if str(payload.get("documentVersion", "")) != str(document_version):
        raise ValueError("Reading events belong to another document revision.")
    events = payload.get("events")
    if not isinstance(events, list) or len(events) > 4000:
        raise ValueError("Reading events must contain at most 4000 records.")

    directory = _event_path(root, document_id)
    prepared = []
    for item in events:
        if not isinstance(item, dict):
            raise ValueError("Every reading event must be an object.")
        event_type = item.get("type")
        if event_type not in {"known", "baseline", "chapter", "paragraph", "block"}:
            raise ValueError("Unsupported reading event type.")
        title = item.get("chapterTitle")
        if not isinstance(title, str) or not title or len(title) > 200:
            raise ValueError("Invalid reading chapter title.")
        event = {
            "format": EVENT_FORMAT, "schemaVersion": 1,
            "id": _safe_id(item.get("id")), "type": event_type,
            "chapterTitle": title, "createdAt": str(item.get("createdAt") or ""),
        }
        if event_type == "known":
            if not isinstance(item.get("known"), bool):
                raise ValueError("Known-chapter event requires a boolean value.")
            order = item.get("order", 0)
            if not isinstance(order, int) or order < 0:
                raise ValueError("Invalid known-chapter order.")
            event.update({"known": item["known"], "order": order})
        elif event_type == "baseline":
            event["blocks"] = _clean_blocks(item.get("blocks", []), title)
            revision = item.get("revision", "")
            if not isinstance(revision, str) or len(revision) > 32 or not isinstance(item.get("clear", False), bool):
                raise ValueError("Invalid baseline event.")
            event.update({"revision": revision, "clear": item.get("clear", False)})
        elif event_type == "chapter":
            if not isinstance(item.get("read"), bool):
                raise ValueError("Chapter event requires a boolean value.")
            event["read"] = item["read"]
        else:
            key = item.get("key")
            if not isinstance(key, str) or not KEY_PATTERN.fullmatch(key) or not isinstance(item.get("read"), bool):
                raise ValueError("Invalid paragraph/table-row progress event.")
            event.update({"key": key, "read": item["read"]})
        prepared.append(event)

    with _LOCK:
        written = sum(int(_write_event(directory, event)) for event in prepared)
    state = load_reading_state(root, project_id, document_id, document_version)
    state_bytes = json.dumps(state, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    byte_count = sum((directory / (event["id"] + ".json")).stat().st_size for event in prepared)
    return {
        "saved": True,
        "path": "data/reviews/" + document_id.upper() + ".reading/events/",
        "bytesWritten": byte_count,
        "recordsAdded": written,
        "elapsedMs": (time.perf_counter() - started) * 1000.0,
        "stateHash": hashlib.sha256(state_bytes).hexdigest(),
        "state": state,
    }
