"""Local translation persistence, revision snapshots, and LRU cache tests."""
from __future__ import annotations

from pathlib import Path

from translation.cache_store import TranslationCacheStore
from translation.languages import available_languages, validate_language_pair


def record(*, version: str, text: str = "Translated paragraph") -> dict:
    return {
        "projectId": "demo", "documentId": "gdd", "documentVersion": version,
        "sourceRevision": f"source-{version}", "targetLanguageCode": "uk",
        "sourceHash": "same-source-hash", "contextHash": "same-context-hash",
        "blockType": "p", "translation": text, "promptVersion": "2",
    }


def test_translation_cache_reuses_identical_content_across_document_revisions(tmp_path: Path) -> None:
    store = TranslationCacheStore(tmp_path)
    store.upsert(record(version="0.40"))
    store.upsert(record(version="0.41"))

    records = store.get_document("demo", "gdd", "uk")

    assert len(records) == 1
    assert records[0]["translation"] == "Translated paragraph"
    assert (tmp_path / ".local" / "translation" / "cache.sqlite3").is_file()


def test_document_revision_gets_its_own_translation_snapshot(tmp_path: Path) -> None:
    store = TranslationCacheStore(tmp_path)
    base = {
        "projectId": "demo", "documentId": "gdd", "targetLanguageCode": "uk",
        "blocks": [{"anchorId": "gdd-a1", "sourceHash": "hash-a",
                    "translationHash": "translated-a", "translated": True}],
    }
    first = store.save_snapshot({**base, "documentVersion": "0.40", "sourceRevision": "git-tree-a"})
    second = store.save_snapshot({**base, "documentVersion": "0.41", "sourceRevision": "git-tree-b"})

    assert first["status"] == "complete"
    assert first["translationVersion"].startswith("tv2-")
    assert second["translationVersion"] != first["translationVersion"]
    assert store.get_snapshot("demo", "gdd", "0.40", "git-tree-a", "uk")["translationVersion"] == first["translationVersion"]


def test_incomplete_snapshot_is_explicit(tmp_path: Path) -> None:
    store = TranslationCacheStore(tmp_path)
    result = store.save_snapshot({
        "projectId": "demo", "documentId": "gdd", "documentVersion": "0.42",
        "sourceRevision": "git-tree-c", "targetLanguageCode": "uk",
        "blocks": [{"anchorId": "a1", "sourceHash": "h1", "translated": False}],
    })
    assert result["status"] == "incomplete"
    assert result["translatedCount"] == 0


def test_language_registry_includes_source_and_multiple_targets() -> None:
    project = {"sourceLanguage": "ru", "targetLanguages": ["uk", "en"]}
    languages = available_languages(project)
    assert [item["code"] for item in languages] == ["ru", "uk", "en"]
    validate_language_pair("ru", "uk", project)
    validate_language_pair("ru", "en", project)


def test_same_language_direction_is_rejected() -> None:
    project = {"sourceLanguage": "ru", "targetLanguages": ["uk", "en"]}
    try:
        validate_language_pair("ru", "ru", project)
    except ValueError as error:
        assert "different" in str(error)
    else:
        raise AssertionError("A source-to-itself translation must be rejected.")


def test_sqlite_cache_evicts_least_recently_used_records(tmp_path: Path) -> None:
    store = TranslationCacheStore(tmp_path, capacity=100)
    for index in range(101):
        item = record(version="0.40", text=f"Translation {index}")
        item["sourceHash"] = f"hash-{index:03d}"
        store.upsert(item)

    records = store.get_document("demo", "gdd", "uk")

    assert len(records) == 100
    assert all(item["sourceHash"] != "hash-000" for item in records)


def test_language_cache_read_does_not_write_every_record(tmp_path: Path) -> None:
    store = TranslationCacheStore(tmp_path)
    item = record(version="0.40")
    item["sourceHash"] = "cache-read-test-hash"
    store.upsert(item)
    with store._connect() as db:
        before = db.execute("SELECT last_accessed FROM translations").fetchone()[0]
    store.get_document("demo", "gdd", "uk")
    with store._connect() as db:
        after = db.execute("SELECT last_accessed FROM translations").fetchone()[0]
    assert after == before


def test_touch_refreshes_only_the_used_translation_records(tmp_path: Path) -> None:
    store = TranslationCacheStore(tmp_path)
    first = record(version="0.40", text="First")
    first["sourceHash"] = "touch-first-hash"
    second = record(version="0.40", text="Second")
    second["sourceHash"] = "touch-second-hash"
    store.upsert(first)
    store.upsert(second)
    with store._connect() as db:
        before = {row["source_hash"]: row["last_accessed"] for row in db.execute("SELECT source_hash,last_accessed FROM translations")}
    touched = store.touch([first])
    with store._connect() as db:
        after = {row["source_hash"]: row["last_accessed"] for row in db.execute("SELECT source_hash,last_accessed FROM translations")}
    assert touched["touched"] == 1
    assert after["touch-first-hash"] >= before["touch-first-hash"]
    assert after["touch-second-hash"] == before["touch-second-hash"]
