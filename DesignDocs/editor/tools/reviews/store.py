"""Load and atomically save the minimal, Git-tracked review state."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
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


def load_reviews(root: Path, project_id: str, document_id: str, document_version: str) -> list[dict]:
    path = review_path(root, document_id)
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("format") == FORMAT:
        return clean_payload(payload, project_id, document_id, document_version)["patches"]
    # One-time compatibility with historical v1/v2 review exports.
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
