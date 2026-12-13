"""Append-only, Git-friendly review storage."""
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

ALLOWED_STATUSES = {"open", "accepted", "rejected"}
ALLOWED_KINDS = {"suggestion", "correction", "question", "note", "decision"}
_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}\Z")
_STORE_LOCK = threading.RLock()


def _safe_id(value: Any, label: str = "record") -> str:
    if not isinstance(value, str) or not _ID_PATTERN.fullmatch(value):
        raise ValueError(f"Invalid {label} ID.")
    return value


def _positive_int(value: Any) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _clean_message(message: Any) -> dict:
    if not isinstance(message, dict):
        raise ValueError("Review message must be an object.")
    message_id = _safe_id(message.get("id"), "message")
    text = str(message.get("text", "")).strip()
    if not text:
        raise ValueError(f"Review message {message_id} is empty.")
    role = message.get("authorRole") if message.get("authorRole") in {"user", "assistant"} else "user"
    return {
        "id": message_id, "authorRole": role,
        "author": str(message.get("author") or ("AI" if role == "assistant" else "User")),
        "text": text, "createdAt": str(message.get("createdAt") or ""),
    }


def _clean_target(target: Any) -> dict:
    if not isinstance(target, dict):
        raise ValueError("Every review needs a target chapter path.")
    raw_path = target.get("sectionPath", [])
    if not isinstance(raw_path, list):
        raise ValueError("target.sectionPath must be an array.")
    path = []
    for item in raw_path:
        if not isinstance(item, dict) or not str(item.get("title", "")).strip():
            continue
        path.append({"level": max(1, min(6, int(item.get("level", 1)))), "title": str(item["title"]).strip()})
    chapter_title = str(target.get("manualChapterTitle") or target.get("chapterTitle") or "").strip()
    if not chapter_title:
        chapter = next((item for item in path if item["level"] == 1), path[0] if path else None)
        chapter_title = chapter["title"] if chapter else ""
    if not chapter_title:
        legacy_section = str(target.get("section", "")).strip()
        chapter_title = legacy_section.split(" › ", 1)[0] if legacy_section else ""

    def clean_text(value: Any, limit: int) -> str:
        text = str(value or "").strip()
        return text if len(text) <= limit else text[:limit].rstrip() + "…"

    result = {
        "chapterTitle": chapter_title,
        "chapterNumber": _positive_int(target.get("chapterNumber")),
        "paragraphNumber": _positive_int(target.get("paragraphNumber")),
        "sectionPath": path,
        "blockText": clean_text(target.get("blockText"), 1600),
        "selectedText": clean_text(target.get("selectedText"), 600),
    }
    block_hash = str(target.get("blockHash", "")).lower()
    if len(block_hash) == 8 and all(char in "0123456789abcdef" for char in block_hash):
        result["blockHash"] = block_hash
    block_type = clean_text(target.get("blockType"), 32)
    if block_type:
        result["blockType"] = block_type
    if target.get("manualChapterTitle"):
        result["manualChapterTitle"] = str(target["manualChapterTitle"]).strip()
    return result


def _store_path(root: Path, document_id: str) -> Path:
    if not isinstance(document_id, str) or not document_id.isascii() or not document_id.isidentifier():
        raise ValueError("Invalid document ID.")
    return root / "data" / "reviews" / document_id.upper()


def _read_records(path: Path) -> list[dict]:
    if not path.exists():
        return []
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f"Review store path is not a directory: {path}")
    records = []
    for item in sorted(path.glob("*.json")):
        if item.is_symlink() or not item.is_file():
            raise ValueError(f"Unsafe review record: {item}")
        record = json.loads(item.read_text(encoding="utf-8"))
        if not isinstance(record, dict):
            raise ValueError(f"Review record must be an object: {item}")
        records.append(record)
    return records


def _write_immutable(path: Path, payload: dict) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing != payload:
            raise ValueError(f"Immutable review record ID collision: {path.name}")
        return False
    descriptor, temporary_name = tempfile.mkstemp(prefix="." + path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary_name, path)
            return True
        except FileExistsError:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if existing != payload:
                raise ValueError(f"Immutable review record ID collision: {path.name}")
            return False
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def _latest(candidates: list[tuple[str, str, Any]]) -> Any:
    return max(candidates, key=lambda item: (item[0], item[1]))[2]


def load_reviews(root: Path, project_id: str, document_id: str, document_version: str) -> list[dict]:
    """Materialize the independent card, message, and change records."""
    del project_id, document_version
    store = _store_path(root, document_id)
    cards = _read_records(store / "cards")
    messages = _read_records(store / "messages")
    changes = _read_records(store / "changes")

    card_map: dict[str, dict] = {}
    for card in cards:
        if card.get("format") != "designdocs-review-card" or card.get("schemaVersion") != 1:
            raise ValueError("Unsupported review card record.")
        patch_id = _safe_id(card.get("id"), "review")
        if patch_id in card_map:
            raise ValueError(f"Duplicate review card: {patch_id}")
        if card.get("kind") not in ALLOWED_KINDS or card.get("status") not in ALLOWED_STATUSES:
            raise ValueError(f"Invalid review card metadata: {patch_id}")
        card_map[patch_id] = card

    messages_by_patch: dict[str, list[dict]] = {}
    seen_messages: set[str] = set()
    for record in messages:
        if record.get("format") != "designdocs-review-message" or record.get("schemaVersion") != 1:
            raise ValueError("Unsupported review message record.")
        message = _clean_message(record)
        message_id = message["id"]
        patch_id = _safe_id(record.get("patchId"), "review")
        if message_id in seen_messages:
            raise ValueError(f"Duplicate review message: {message_id}")
        seen_messages.add(message_id)
        if patch_id not in card_map:
            raise ValueError(f"Message references unknown review: {patch_id}")
        messages_by_patch.setdefault(patch_id, []).append(message)

    changes_by_patch: dict[str, list[dict]] = {}
    seen_changes: set[str] = set()
    for event in changes:
        if event.get("format") != "designdocs-review-change" or event.get("schemaVersion") != 1:
            raise ValueError("Unsupported review change record.")
        event_id = _safe_id(event.get("id"), "change")
        patch_id = _safe_id(event.get("patchId"), "review")
        if event_id in seen_changes:
            raise ValueError(f"Duplicate review change: {event_id}")
        seen_changes.add(event_id)
        if patch_id not in card_map:
            raise ValueError(f"Change references unknown review: {patch_id}")
        if event.get("type") not in {"status", "target", "delete"}:
            raise ValueError(f"Unsupported review change type: {event.get('type')!r}")
        if event["type"] == "status" and event.get("status") not in ALLOWED_STATUSES:
            raise ValueError(f"Invalid review status in event {event_id}.")
        changes_by_patch.setdefault(patch_id, []).append(event)

    materialized = []
    for patch_id, card in card_map.items():
        events = changes_by_patch.get(patch_id, [])
        if any(event["type"] == "delete" for event in events):
            continue
        target_candidates = [(str(card.get("createdAt") or ""), "", _clean_target(card.get("target")))]
        status_candidates = [(str(card.get("createdAt") or ""), "", card["status"])]
        for event in events:
            stamp, event_id = str(event.get("createdAt") or ""), str(event["id"])
            if event["type"] == "target":
                target_candidates.append((stamp, event_id, _clean_target(event.get("target"))))
            elif event["type"] == "status":
                status_candidates.append((stamp, event_id, event["status"]))
        discussion = sorted(messages_by_patch.get(patch_id, []), key=lambda item: (item["createdAt"], item["id"]))
        timestamps = [str(card.get("createdAt") or ""), str(card.get("updatedAt") or "")]
        timestamps.extend(item["createdAt"] for item in discussion)
        timestamps.extend(str(item.get("createdAt") or "") for item in events)
        materialized.append({
            "id": patch_id, "kind": card["kind"],
            "status": _latest(status_candidates), "target": _latest(target_candidates),
            "discussion": discussion, "createdAt": str(card.get("createdAt") or ""),
            "updatedAt": max(timestamps, default=""),
        })
    return sorted(materialized, key=lambda item: (item["createdAt"], item["id"]))


def review_state_hash(patches: Any) -> str:
    content = json.dumps(patches, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def save_review_events(root: Path, payload: dict, project_id: str, document_id: str, document_version: str) -> dict:
    """Append independent immutable records; identical retries are idempotent."""
    started = time.perf_counter()
    if not isinstance(payload, dict) or payload.get("format") != "designdocs-review-events" or payload.get("schemaVersion") != 1:
        raise ValueError("Unsupported review-event payload format.")
    if payload.get("projectId") != project_id or payload.get("documentId") != document_id:
        raise ValueError("Review-event payload belongs to another project or document.")
    if str(payload.get("documentVersion", "")) != str(document_version):
        raise ValueError("Review-event payload belongs to another document revision.")
    events = payload.get("events")
    if not isinstance(events, list) or len(events) > 2000:
        raise ValueError("Review events must be an array containing at most 2000 records.")

    store = _store_path(root, document_id)
    prepared: list[tuple[Path, dict]] = []
    with _STORE_LOCK:
        current = load_reviews(root, project_id, document_id, document_version)
        active_ids = {patch["id"] for patch in current}
        existing_card_ids = {_safe_id(card.get("id"), "review") for card in _read_records(store / "cards")}
        create_ids = {
            _safe_id(event.get("patchId"), "review")
            for event in events if isinstance(event, dict) and event.get("type") == "create"
        }
        if len(create_ids) != sum(1 for event in events if isinstance(event, dict) and event.get("type") == "create"):
            raise ValueError("Duplicate review creation event.")
        allowed_ids = active_ids | create_ids

        for event in events:
            if not isinstance(event, dict):
                raise ValueError("Every review event must be an object.")
            event_type = event.get("type")
            patch_id = _safe_id(event.get("patchId"), "review")
            if event_type == "create":
                kind = event.get("kind")
                if kind not in ALLOWED_KINDS:
                    raise ValueError(f"Invalid review kind for {patch_id}.")
                record = {
                    "format": "designdocs-review-card", "schemaVersion": 1,
                    "id": patch_id, "kind": kind, "status": "open",
                    "target": _clean_target(event.get("target")),
                    "createdAt": str(event.get("createdAt") or ""),
                    "updatedAt": str(event.get("createdAt") or ""),
                }
                prepared.append((store / "cards" / (patch_id + ".json"), record))
            elif event_type == "message":
                if patch_id not in allowed_ids:
                    raise ValueError(f"Message references unknown review: {patch_id}")
                message = _clean_message(event.get("message"))
                record = {
                    "format": "designdocs-review-message", "schemaVersion": 1,
                    "patchId": patch_id, **message,
                }
                prepared.append((store / "messages" / (message["id"] + ".json"), record))
            elif event_type in {"status", "target", "delete"}:
                if event_type == "delete":
                    if patch_id not in existing_card_ids and patch_id not in create_ids:
                        raise ValueError(f"Review change references unknown review: {patch_id}")
                elif patch_id not in allowed_ids:
                    raise ValueError(f"Review change references unknown review: {patch_id}")
                event_id = _safe_id(event.get("id"), "change")
                record = {
                    "format": "designdocs-review-change", "schemaVersion": 1,
                    "type": event_type, "id": event_id, "patchId": patch_id,
                    "createdAt": str(event.get("createdAt") or ""),
                }
                if event_type == "status":
                    if event.get("status") not in ALLOWED_STATUSES:
                        raise ValueError(f"Invalid review status for {patch_id}.")
                    record["status"] = event["status"]
                elif event_type == "target":
                    record["target"] = _clean_target(event.get("target"))
                prepared.append((store / "changes" / (event_id + ".json"), record))
            else:
                raise ValueError(f"Unsupported review event type: {event_type!r}")

        prepared.sort(key=lambda item: (
            0 if "/cards/" in item[0].as_posix() else 1 if "/messages/" in item[0].as_posix() else 2,
            item[0].name,
        ))
        written = 0
        for path, record in prepared:
            written += int(_write_immutable(path, record))

    patches = load_reviews(root, project_id, document_id, document_version)
    byte_count = sum(path.stat().st_size for path, _ in prepared if path.is_file())
    return {
        "saved": True, "path": "data/reviews/" + document_id.upper() + "/",
        "patchCount": len(patches), "stateHash": review_state_hash(patches),
        "elapsedMs": (time.perf_counter() - started) * 1000.0,
        "bytesWritten": byte_count, "recordsAdded": written, "patches": patches,
    }
