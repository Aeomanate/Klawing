"""Load and atomically save the minimal, Git-tracked review state."""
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

FORMAT = "designdocs-reviews"
SCHEMA_VERSION = 1
ALLOWED_STATUSES = {"open", "accepted", "rejected"}
ALLOWED_KINDS = {"suggestion", "correction", "question", "note", "decision"}


def _clean_message(message: Any) -> dict | None:
    if not isinstance(message, dict) or not isinstance(message.get("id"), str) or not message["id"].strip():
        return None
    text = str(message.get("text", "")).strip()
    if not text:
        return None
    role = message.get("authorRole") if message.get("authorRole") in {"user", "assistant"} else "user"
    result = {
        "id": message["id"],
        "authorRole": role,
        "author": str(message.get("author") or ("AI" if role == "assistant" else "User")),
        "text": text,
        "createdAt": str(message.get("createdAt") or ""),
    }
    return result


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


def _positive_int(value: Any) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def clean_patch(patch: Any) -> dict | None:
    if not isinstance(patch, dict) or not isinstance(patch.get("id"), str) or not patch["id"].strip():
        return None
    if patch.get("status") is not None and patch.get("status") not in ALLOWED_STATUSES:
        raise ValueError(f"Invalid review status for {patch['id']}: {patch.get('status')}")
    if patch.get("kind") is not None and patch.get("kind") not in ALLOWED_KINDS:
        raise ValueError(f"Invalid review kind for {patch['id']}: {patch.get('kind')}")
    if not isinstance(patch.get("discussion", []), list):
        raise ValueError(f"Discussion messages must be an array for {patch['id']}")
    status = patch.get("status") or "open"
    kind = patch.get("kind") or "note"
    messages: dict[str, dict] = {}
    for item in patch.get("discussion", []):
        message = _clean_message(item)
        if message is None:
            raise ValueError(f"Invalid discussion message in review {patch['id']}")
        messages[message["id"]] = message
    legacy_proposal = str(patch.get("proposedText", "")).strip()
    if legacy_proposal and not any(message["text"] == legacy_proposal for message in messages.values()):
        message = _clean_message({
            "id": f"legacy-proposal-{patch['id']}",
            "authorRole": "user", "author": "User",
            "text": legacy_proposal, "createdAt": str(patch.get("createdAt") or ""),
        })
        messages[message["id"]] = message
    result = {
        "id": patch["id"],
        "kind": kind,
        "status": status,
        "target": _clean_target(patch.get("target")),
        "discussion": sorted(messages.values(), key=lambda item: (item["createdAt"], item["id"])),
        "createdAt": str(patch.get("createdAt") or ""),
        "updatedAt": str(patch.get("updatedAt") or patch.get("createdAt") or ""),
    }
    return result



def clean_patch_list(raw_patches: Any) -> list[dict]:
    if not isinstance(raw_patches, list):
        raise ValueError("Review patches must be an array.")
    patches = []
    seen_patches: set[str] = set()
    seen_messages: set[str] = set()
    for raw in raw_patches:
        patch = clean_patch(raw)
        if patch is None:
            raise ValueError("Every review patch must have a non-empty ID and target.")
        if patch["id"] in seen_patches:
            raise ValueError(f"Duplicate review ID: {patch['id']}")
        seen_patches.add(patch["id"])
        for message in patch["discussion"]:
            if message["id"] in seen_messages:
                raise ValueError(f"Duplicate message ID: {message['id']}")
            seen_messages.add(message["id"])
        patches.append(patch)
    return patches


def merge_patches(current: Any, incoming: Any, preserve_status: bool = False) -> dict:
    """Normalize two review sets and merge them by stable discussion/message IDs."""
    current_patches = clean_patch_list(current)
    incoming_patches = clean_patch_list(incoming)
    merged = {patch["id"]: patch for patch in current_patches}
    added = 0
    updated = 0
    for fresh in incoming_patches:
        existing = merged.get(fresh["id"])
        if existing is None:
            if preserve_status:
                fresh["status"] = "open"
            merged[fresh["id"]] = fresh
            added += 1
            continue
        messages = {message["id"]: message for message in existing["discussion"]}
        messages.update({message["id"]: message for message in fresh["discussion"]})
        newer = fresh if (fresh.get("updatedAt") or "") >= (existing.get("updatedAt") or "") else existing
        merged[fresh["id"]] = {
            **newer,
            "status": existing["status"] if preserve_status else newer["status"],
            "discussion": sorted(messages.values(), key=lambda item: (item.get("createdAt", ""), item["id"])),
        }
        updated += 1
    patches = list(merged.values())
    # A message ID must belong to one discussion only.
    seen_messages: set[str] = set()
    for patch in patches:
        for message in patch["discussion"]:
            if message["id"] in seen_messages:
                raise ValueError(f"Message ID is used by multiple reviews: {message['id']}")
            seen_messages.add(message["id"])
    return {"patches": patches, "added": added, "updated": updated}


def review_state_hash(patches: Any) -> str:
    normalized = clean_patch_list(patches)
    content = json.dumps(normalized, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(content.encode("utf-8")).hexdigest()

def clean_payload(payload: Any, project_id: str, document_id: str, document_version: str) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Review payload must be a JSON object.")
    if payload.get("format") not in (None, FORMAT) or payload.get("schemaVersion") not in (None, SCHEMA_VERSION):
        raise ValueError("Unsupported review payload format or schema version.")
    if payload.get("projectId") != project_id or payload.get("documentId") != document_id:
        raise ValueError("Review payload belongs to another project or document.")
    if str(payload.get("documentVersion", document_version)) != str(document_version):
        raise ValueError("Review payload belongs to another document revision.")
    patches = clean_patch_list(payload.get("patches"))
    return {
        "format": FORMAT,
        "schemaVersion": SCHEMA_VERSION,
        "projectId": project_id,
        "documentId": document_id,
        "patches": patches,
    }


def review_path(root: Path, document_id: str) -> Path:
    if not document_id.isidentifier() or not document_id.isascii():
        raise ValueError("Invalid document ID.")
    return root / "data" / "reviews" / f"{document_id.upper()}.json"


def _load_legacy_reviews(root: Path, project_id: str, document_id: str, document_version: str) -> list[dict]:
    path = review_path(root, document_id)
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("format") == FORMAT:
        return clean_payload(payload, project_id, document_id, document_version)["patches"]
    if payload.get("format") == "design-doc-review-export":
        if payload.get("projectId") != project_id or payload.get("documentId") != document_id:
            raise ValueError(f"Review file belongs to another project or document: {path.name}")
        return clean_payload({
            "projectId": project_id,
            "documentId": document_id,
            "documentVersion": document_version,
            "patches": payload.get("patches", []),
        }, project_id, document_id, document_version)["patches"]
    raise ValueError(f"Unsupported review file format: {path.name}")


def _review_store_path(root: Path, document_id: str) -> Path:
    if not document_id.isidentifier() or not document_id.isascii():
        raise ValueError("Invalid document ID.")
    return root / "data" / "reviews" / document_id.upper()


def _safe_record_id(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}", value):
        raise ValueError("Review record IDs must be safe filename identifiers.")
    return value


_REVIEW_STORE_LOCK = threading.RLock()


def _write_immutable_record(path: Path, payload: dict) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing != payload:
            raise ValueError(f"Immutable review record ID collision: {path.name}")
        return False
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        # The local editor server serializes writes under _REVIEW_STORE_LOCK.
        if path.exists():
            existing = json.loads(path.read_text(encoding="utf-8"))
            if existing != payload:
                raise ValueError(f"Immutable review record ID collision: {path.name}")
            return False
        os.replace(temporary_name, path)
        return True
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def _read_record_directory(path: Path) -> list[dict]:
    if not path.is_dir():
        return []
    records = []
    for record_path in sorted(path.glob("*.json")):
        if record_path.is_symlink() or not record_path.is_file():
            raise ValueError(f"Unsafe review record: {record_path}")
        record = json.loads(record_path.read_text(encoding="utf-8"))
        if not isinstance(record, dict):
            raise ValueError(f"Review record must be an object: {record_path}")
        records.append(record)
    return records


def load_reviews(root: Path, project_id: str, document_id: str, document_version: str) -> list[dict]:
    """Materialize append-only review records plus the read-only legacy snapshot."""
    legacy = _load_legacy_reviews(root, project_id, document_id, document_version)
    store = _review_store_path(root, document_id)
    cards = _read_record_directory(store / "cards")
    messages = _read_record_directory(store / "messages")
    changes = _read_record_directory(store / "changes")

    legacy_index_path = store / "meta" / "legacy-index.json"
    indexed_legacy_ids: set[str] = set()
    if legacy_index_path.is_file():
        index = json.loads(legacy_index_path.read_text(encoding="utf-8"))
        if index.get("format") != "designdocs-review-legacy-index" or index.get("schemaVersion") != 1:
            raise ValueError("Unsupported legacy review index.")
        indexed_legacy_ids = set(index.get("patchIds", []))

    legacy_map = {patch["id"]: patch for patch in legacy}
    card_map: dict[str, dict] = {}
    for card in cards:
        if card.get("format") != "designdocs-review-card" or card.get("schemaVersion") != 1:
            raise ValueError("Unsupported review card record.")
        patch_id = _safe_record_id(card.get("id"))
        if patch_id in card_map:
            raise ValueError(f"Duplicate review card record: {patch_id}")
        if card.get("kind") not in ALLOWED_KINDS:
            raise ValueError(f"Invalid review kind in card {patch_id}.")
        card_map[patch_id] = card

    message_map: dict[str, list[dict]] = {}
    for record in messages:
        if record.get("format") != "designdocs-review-message" or record.get("schemaVersion") != 1:
            raise ValueError("Unsupported review message record.")
        message_id = _safe_record_id(record.get("id"))
        patch_id = _safe_record_id(record.get("patchId"))
        message = _clean_message(record)
        if message is None:
            raise ValueError(f"Invalid review message record: {message_id}")
        message_map.setdefault(patch_id, []).append(message)

    changes_by_patch: dict[str, list[dict]] = {}
    for event in changes:
        if event.get("format") != "designdocs-review-change" or event.get("schemaVersion") != 1:
            raise ValueError("Unsupported review change record.")
        if event.get("type") not in {"status", "target", "delete"}:
            raise ValueError("Unsupported review change type.")
        _safe_record_id(event.get("id"))
        patch_id = _safe_record_id(event.get("patchId"))
        changes_by_patch.setdefault(patch_id, []).append(event)

    patch_ids = set(legacy_map) | set(card_map)
    if indexed_legacy_ids:
        # A removal from the legacy snapshot is meaningful only for IDs present
        # when the append-only store was first activated.
        removed_legacy_ids = indexed_legacy_ids - set(legacy_map)
    else:
        removed_legacy_ids = set()

    materialized = []
    for patch_id in sorted(patch_ids):
        old = legacy_map.get(patch_id)
        card = card_map.get(patch_id)
        if old is None and card is None:
            continue
        events = changes_by_patch.get(patch_id, [])
        if patch_id in removed_legacy_ids or any(item.get("type") == "delete" for item in events):
            continue

        base = card or old
        target_candidates = []
        if old is not None:
            target_candidates.append((old.get("updatedAt", old.get("createdAt", "")), "legacy", old["target"]))
        if card is not None:
            target_candidates.append((card.get("createdAt", ""), "card", card["target"]))
        for event in events:
            if event.get("type") == "target":
                target_candidates.append((str(event.get("createdAt", "")), str(event.get("id", "")), _clean_target(event.get("target"))))
        target = max(target_candidates, key=lambda item: (item[0], item[1]))[2] if target_candidates else _clean_target(None)

        status_candidates = []
        if old is not None:
            status_candidates.append((old.get("updatedAt", old.get("createdAt", "")), "legacy", old["status"]))
        if card is not None:
            status_candidates.append((card.get("createdAt", ""), "card", "open"))
        for event in events:
            if event.get("type") == "status":
                status_candidates.append((str(event.get("createdAt", "")), str(event.get("id", "")), event["status"]))
        status = max(status_candidates, key=lambda item: (item[0], item[1]))[2] if status_candidates else "open"

        merged_messages: dict[str, dict] = {}
        if old is not None:
            merged_messages.update({item["id"]: item for item in old["discussion"]})
        for item in message_map.get(patch_id, []):
            merged_messages[item["id"]] = item
        discussion = sorted(merged_messages.values(), key=lambda item: (item.get("createdAt", ""), item["id"]))
        timestamps = [base.get("createdAt", ""), base.get("updatedAt", "")]
        timestamps.extend(item.get("createdAt", "") for item in discussion)
        timestamps.extend(str(item.get("createdAt", "")) for item in events)
        updated_at = max(timestamps, default=base.get("createdAt", ""))
        patch = clean_patch({
            "id": patch_id,
            "kind": base["kind"],
            "status": status,
            "target": target,
            "discussion": discussion,
            "createdAt": base.get("createdAt", ""),
            "updatedAt": updated_at,
        })
        if patch is not None:
            materialized.append(patch)

    return sorted(materialized, key=lambda item: (item.get("createdAt", ""), item["id"]))


def save_review_events(root: Path, payload: dict, project_id: str, document_id: str, document_version: str) -> dict:
    """Append immutable review records; repeated delivery of an identical event is safe."""
    started = time.perf_counter()
    if not isinstance(payload, dict) or payload.get("format") != "designdocs-review-events" or payload.get("schemaVersion") != 1:
        raise ValueError("Unsupported review-event payload format.")
    if payload.get("projectId") != project_id or payload.get("documentId") != document_id:
        raise ValueError("Review-event payload belongs to another project or document.")
    if str(payload.get("documentVersion", document_version)) != str(document_version):
        raise ValueError("Review-event payload belongs to another document revision.")
    events = payload.get("events")
    if not isinstance(events, list) or len(events) > 2000:
        raise ValueError("Review events must be an array containing at most 2000 records.")

    store = _review_store_path(root, document_id)
    legacy = _load_legacy_reviews(root, project_id, document_id, document_version)
    current = load_reviews(root, project_id, document_id, document_version)
    known_ids = {patch["id"] for patch in current}
    create_ids = {
        _safe_record_id(event.get("patchId"))
        for event in events if isinstance(event, dict) and event.get("type") == "create"
    }
    allowed_ids = known_ids | create_ids
    prepared: list[tuple[Path, dict]] = []

    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Every review event must be an object.")
        event_type = event.get("type")
        patch_id = _safe_record_id(event.get("patchId"))
        if event_type == "create":
            if patch_id not in create_ids:
                raise ValueError("Invalid review creation event.")
            record = {
                "format": "designdocs-review-card", "schemaVersion": 1,
                "id": patch_id, "kind": event.get("kind"),
                "target": _clean_target(event.get("target")),
                "createdAt": str(event.get("createdAt") or ""),
            }
            if record["kind"] not in ALLOWED_KINDS:
                raise ValueError(f"Invalid review kind for {patch_id}.")
            prepared.append((store / "cards" / f"{patch_id}.json", record))
        elif event_type == "message":
            if patch_id not in allowed_ids:
                raise ValueError(f"Message references unknown review: {patch_id}")
            message_id = _safe_record_id(event.get("id"))
            message = _clean_message(event.get("message"))
            if message is None or message["id"] != message_id:
                raise ValueError("Invalid review message event.")
            record = {
                "format": "designdocs-review-message", "schemaVersion": 1,
                "id": message_id, "patchId": patch_id, **message,
            }
            prepared.append((store / "messages" / f"{message_id}.json", record))
        elif event_type in {"status", "target", "delete"}:
            if patch_id not in allowed_ids:
                raise ValueError(f"Review change references unknown review: {patch_id}")
            event_id = _safe_record_id(event.get("id"))
            created_at = str(event.get("createdAt") or "")
            record = {
                "format": "designdocs-review-change", "schemaVersion": 1,
                "type": event_type, "id": event_id, "patchId": patch_id,
                "createdAt": created_at,
            }
            if event_type == "status":
                if event.get("status") not in ALLOWED_STATUSES:
                    raise ValueError(f"Invalid review status for {patch_id}.")
                record["status"] = event["status"]
            elif event_type == "target":
                record["target"] = _clean_target(event.get("target"))
            prepared.append((store / "changes" / f"{event_id}.json", record))
        else:
            raise ValueError(f"Unsupported review event type: {event_type!r}")

    legacy_index = store / "meta" / "legacy-index.json"
    with _REVIEW_STORE_LOCK:
        if not legacy_index.exists():
            _write_immutable_record(legacy_index, {
                "format": "designdocs-review-legacy-index", "schemaVersion": 1,
                "patchIds": sorted(patch["id"] for patch in legacy),
            })
        written = 0
        for path, record in prepared:
            written += int(_write_immutable_record(path, record))

    patches = load_reviews(root, project_id, document_id, document_version)
    return {
        "saved": True,
        "path": f"data/reviews/{document_id.upper()}/",
        "patchCount": len(patches),
        "stateHash": review_state_hash(patches),
        "bytesWritten": sum(path.stat().st_size for path, _ in prepared if path.exists()),
        "recordsAdded": written,
        "patches": patches,
    }

def save_reviews(root: Path, payload: dict, project_id: str, document_id: str, document_version: str) -> dict:
    started = time.perf_counter()
    cleaned = clean_payload(payload, project_id, document_id, document_version)
    path = review_path(root, document_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{document_id}-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(cleaned, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, path)
    except Exception:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise
    return {
        "saved": True,
        "path": path.relative_to(root).as_posix(),
        "patchCount": len(cleaned["patches"]),
        "stateHash": review_state_hash(cleaned["patches"]),
        "elapsedMs": (time.perf_counter() - started) * 1000.0,
        "bytesWritten": path.stat().st_size,
    }
