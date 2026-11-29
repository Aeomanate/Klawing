"""Local, Git-ignored SQLite translation cache with bounded LRU eviction.

Cache identity deliberately excludes the document revision. Content and context hashes
allow unchanged fragments to survive Git revisions while changed fragments get new keys.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 2
DEFAULT_CAPACITY = 50_000


class TranslationCacheStore:
    def __init__(self, project_root: Path, capacity: int = DEFAULT_CAPACITY):
        self.path = project_root / ".local" / "translation" / "cache.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.capacity = max(100, int(capacity))
        self._initialise()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def _initialise(self) -> None:
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS translations (
                    cache_key TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    document_id TEXT NOT NULL,
                    target_language TEXT NOT NULL,
                    source_hash TEXT NOT NULL,
                    context_hash TEXT NOT NULL,
                    block_type TEXT NOT NULL,
                    record_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_accessed TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_translation_lookup
                    ON translations(project_id, document_id, target_language, source_hash, context_hash);
                CREATE TABLE IF NOT EXISTS snapshots (
                    project_id TEXT NOT NULL,
                    document_id TEXT NOT NULL,
                    document_version TEXT NOT NULL,
                    source_revision TEXT NOT NULL,
                    target_language TEXT NOT NULL,
                    translation_version TEXT NOT NULL,
                    status TEXT NOT NULL,
                    block_count INTEGER NOT NULL,
                    translated_count INTEGER NOT NULL,
                    manifest_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(project_id, document_id, document_version, source_revision, target_language)
                );
                PRAGMA user_version = 2;
            """)

    @staticmethod
    def _key(record: dict) -> str:
        fields = (
            record.get("projectId", ""), record.get("documentId", ""),
            record.get("targetLanguageCode", ""), record.get("sourceHash", ""),
            record.get("contextHash", ""), record.get("blockType", "block"),
            record.get("promptVersion", "1"),
        )
        return hashlib.sha256("\0".join(map(str, fields)).encode("utf-8")).hexdigest()

    def upsert(self, record: dict) -> dict:
        required = ("projectId", "documentId", "targetLanguageCode", "sourceHash", "translation")
        if any(not record.get(field) for field in required) or not (record.get("translation") or record.get("cells")):
            raise ValueError("Translation cache record is missing required identity or translated content fields.")
        now = datetime.now(timezone.utc).isoformat()
        cache_key = self._key(record)
        encoded = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        with self._connect() as db:
            db.execute("""INSERT INTO translations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET record_json=excluded.record_json,
                last_accessed=excluded.last_accessed""",
                (cache_key, record["projectId"], record["documentId"],
                 record["targetLanguageCode"], record["sourceHash"],
                 str(record.get("contextHash", "")), str(record.get("blockType", "block")),
                 encoded, str(record.get("createdAt") or now), now))
            db.execute("""DELETE FROM translations WHERE cache_key IN (
                SELECT cache_key FROM translations ORDER BY last_accessed DESC LIMIT -1 OFFSET ?
            )""", (self.capacity,))
        return {"cacheKey": cache_key, "stored": True}

    def get_document(self, project_id: str, document_id: str, language: str) -> list[dict]:
        # Language switching is a read path. Touching every matching row here caused
        # an O(n) SQLite write transaction before the browser could render the cache.
        # last_accessed is refreshed on upsert; eviction remains deterministic and bounded.
        with self._connect() as db:
            rows = db.execute("""SELECT record_json FROM translations
                WHERE project_id=? AND document_id=? AND target_language=?
                ORDER BY last_accessed DESC""", (project_id, document_id, language)).fetchall()
        return [json.loads(row["record_json"]) for row in rows]

    def touch(self, records: list[dict]) -> dict:
        """Refresh LRU timestamps only for cache records actually used by the current page."""
        now = datetime.now(timezone.utc).isoformat()
        keys = []
        for record in records:
            if not isinstance(record, dict):
                continue
            if not all(record.get(field) for field in ("projectId", "documentId", "targetLanguageCode", "sourceHash")):
                continue
            keys.append((now, self._key(record)))
        if not keys:
            return {"touched": 0}
        with self._connect() as db:
            db.executemany("UPDATE translations SET last_accessed=? WHERE cache_key=?", keys)
        return {"touched": len(keys)}

    def save_snapshot(self, payload: dict) -> dict:
        required = ("projectId", "documentId", "documentVersion", "sourceRevision", "targetLanguageCode")
        if any(not payload.get(field) for field in required):
            raise ValueError("Translation snapshot is missing project, document, revision, or language.")
        blocks = payload.get("blocks")
        if not isinstance(blocks, list) or any(not isinstance(item, dict) for item in blocks):
            raise ValueError("Translation snapshot blocks must be an array of objects.")
        if any(not isinstance(item.get("translated"), bool) for item in blocks):
            raise ValueError("Every translation snapshot block must declare a boolean translated state.")
        translated = [item for item in blocks if item["translated"]]
        manifest = [{"anchorId": item.get("anchorId"), "sourceHash": item.get("sourceHash"),
                     "translationHash": item.get("translationHash", ""),
                     "translated": bool(item.get("translated"))} for item in blocks]
        digest_source = json.dumps({"sourceRevision": payload["sourceRevision"], "blocks": manifest},
                                   sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        version_hash = hashlib.sha256(digest_source.encode("utf-8")).hexdigest()[:12]
        translation_version = f"tv{SCHEMA_VERSION}-{version_hash}"
        status = "complete" if len(translated) == len(blocks) else "incomplete"
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute("""INSERT INTO snapshots VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id, document_id, document_version, source_revision, target_language)
                DO UPDATE SET translation_version=excluded.translation_version,
                status=excluded.status, block_count=excluded.block_count,
                translated_count=excluded.translated_count, manifest_json=excluded.manifest_json,
                updated_at=excluded.updated_at""",
                (payload["projectId"], payload["documentId"], str(payload["documentVersion"]),
                 str(payload["sourceRevision"]), payload["targetLanguageCode"], translation_version, status, len(blocks),
                 len(translated), json.dumps(manifest, ensure_ascii=False), now))
        return {"translationVersion": translation_version, "status": status,
                "blockCount": len(blocks), "translatedCount": len(translated), "updatedAt": now}

    def get_snapshot(self, project_id: str, document_id: str, document_version: str,
                     source_revision: str, language: str) -> dict | None:
        with self._connect() as db:
            row = db.execute("""SELECT * FROM snapshots WHERE project_id=? AND document_id=?
                AND document_version=? AND source_revision=? AND target_language=?""",
                (project_id, document_id, str(document_version), source_revision, language)).fetchone()
        if not row:
            return None
        return {"translationVersion": row["translation_version"], "status": row["status"],
                "blockCount": row["block_count"], "translatedCount": row["translated_count"],
                "updatedAt": row["updated_at"]}
