#!/usr/bin/env python3
"""Tests for append-only, Git-friendly review storage."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

EDITOR_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EDITOR_ROOT / "tools"))
from reviews.store import load_reviews, save_review_events  # noqa: E402


class ReviewStoreTests(unittest.TestCase):
    def setUp(self):
        self.project_id = "test-project"
        self.document_id = "design"
        self.version = "0.39"
        self.target = {
            "chapterTitle": "Глава", "chapterNumber": 2, "paragraphNumber": 3,
            "sectionPath": [{"level": 1, "title": "Глава"}],
            "blockText": "Исходный абзац", "selectedText": "абзац",
            "blockHash": "a1b2c3d4", "blockType": "paragraph",
        }

    def payload(self, events):
        return {
            "format": "designdocs-review-events", "schemaVersion": 1,
            "projectId": self.project_id, "documentId": self.document_id,
            "documentVersion": self.version, "events": events,
        }

    def create_events(self, patch_id="patch-1", message_id="message-1", text="Проверь формулу"):
        stamp = "2026-11-01T00:00:00Z"
        return [
            {"type": "create", "patchId": patch_id, "kind": "correction", "target": self.target, "createdAt": stamp},
            {"type": "message", "patchId": patch_id, "message": {
                "id": message_id, "authorRole": "user", "author": "Пользователь",
                "text": text, "createdAt": stamp,
            }},
        ]

    def save(self, root, events):
        return save_review_events(root, self.payload(events), self.project_id, self.document_id, self.version)

    def test_cards_and_messages_are_independent_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            result = self.save(root, self.create_events())
            base = root / "data" / "reviews" / "DESIGN"
            self.assertTrue(result["saved"])
            self.assertTrue((base / "cards" / "patch-1.json").is_file())
            self.assertTrue((base / "messages" / "message-1.json").is_file())
            self.assertFalse((root / "data" / "reviews" / "DESIGN.json").exists())
            self.assertEqual(result["patchCount"], 1)
            self.assertEqual(result["patches"][0]["discussion"][0]["text"], "Проверь формулу")
            repeated = self.save(root, self.create_events())
            self.assertEqual(repeated["recordsAdded"], 0)
            self.assertEqual(repeated["patchCount"], 1)

    def test_independent_review_creations_merge_without_overwriting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.save(root, self.create_events("patch-a", "message-a", "Первое замечание"))
            self.save(root, self.create_events("patch-b", "message-b", "Второе замечание"))
            patches = load_reviews(root, self.project_id, self.document_id, self.version)
            self.assertEqual({patch["id"] for patch in patches}, {"patch-a", "patch-b"})
            self.assertEqual({patch["discussion"][0]["text"] for patch in patches},
                             {"Первое замечание", "Второе замечание"})


    def test_concurrent_replies_to_one_card_are_both_retained(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.save(root, self.create_events())
            reply_a = {"type": "message", "patchId": "patch-1", "message": {
                "id": "message-a", "authorRole": "user", "author": "User",
                "text": "Ответ из первой ветки", "createdAt": "2026-11-02T00:00:00Z",
            }}
            reply_b = {"type": "message", "patchId": "patch-1", "message": {
                "id": "message-b", "authorRole": "assistant", "author": "ИИ",
                "text": "Ответ из второй ветки", "createdAt": "2026-11-02T00:01:00Z",
            }}
            self.save(root, [reply_a])
            self.save(root, [reply_b])
            patch = load_reviews(root, self.project_id, self.document_id, self.version)[0]
            self.assertEqual({message["id"] for message in patch["discussion"]},
                             {"message-1", "message-a", "message-b"})

    def test_message_and_status_updates_are_append_only_and_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.save(root, self.create_events())
            reply = {"type": "message", "patchId": "patch-1", "message": {
                "id": "message-2", "authorRole": "assistant", "author": "ИИ",
                "text": "Проверил", "createdAt": "2026-11-02T00:00:00Z",
            }}
            status = {"type": "status", "id": "status-1", "patchId": "patch-1",
                      "status": "accepted", "createdAt": "2026-11-03T00:00:00Z"}
            self.save(root, [reply, status])
            repeated = self.save(root, [reply, status])
            patch = load_reviews(root, self.project_id, self.document_id, self.version)[0]
            self.assertEqual(patch["status"], "accepted")
            self.assertEqual(len(patch["discussion"]), 2)
            self.assertEqual(repeated["recordsAdded"], 0)
            self.assertTrue((root / "data/reviews/DESIGN/cards/patch-1.json").is_file())
            self.assertTrue((root / "data/reviews/DESIGN/messages/message-1.json").is_file())
            self.assertTrue((root / "data/reviews/DESIGN/messages/message-2.json").is_file())
            self.assertTrue((root / "data/reviews/DESIGN/changes/status-1.json").is_file())

    def test_target_changes_and_deletion_do_not_rewrite_card(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.save(root, self.create_events())
            card_path = root / "data/reviews/DESIGN/cards/patch-1.json"
            original = card_path.read_bytes()
            new_target = dict(self.target, chapterTitle="Другая глава", manualChapterTitle="Другая глава")
            self.save(root, [
                {"type": "target", "id": "target-1", "patchId": "patch-1",
                 "target": new_target, "createdAt": "2026-11-02T00:00:00Z"},
                {"type": "delete", "id": "delete-1", "patchId": "patch-1",
                 "createdAt": "2026-11-03T00:00:00Z"},
            ])
            self.assertEqual(card_path.read_bytes(), original)
            self.assertEqual(load_reviews(root, self.project_id, self.document_id, self.version), [])
            self.assertTrue((root / "data/reviews/DESIGN/changes/target-1.json").is_file())
            self.assertTrue((root / "data/reviews/DESIGN/changes/delete-1.json").is_file())
            repeated = self.save(root, [
                {"type": "delete", "id": "delete-1", "patchId": "patch-1",
                 "createdAt": "2026-11-03T00:00:00Z"},
            ])
            self.assertEqual(repeated["recordsAdded"], 0)
            self.assertEqual(repeated["patchCount"], 0)

    def test_in_flight_creation_can_be_retried_with_its_deletion_tombstone(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            events = self.create_events()
            self.save(root, events[:1])
            deletion = {
                "type": "delete", "id": "delete-after-create",
                "patchId": "patch-1", "createdAt": "2026-11-02T00:00:00Z",
            }
            result = self.save(root, events + [deletion])
            base = root / "data/reviews/DESIGN"
            self.assertEqual(load_reviews(root, self.project_id, self.document_id, self.version), [])
            self.assertTrue((base / "cards/patch-1.json").is_file())
            self.assertTrue((base / "messages/message-1.json").is_file())
            self.assertTrue((base / "changes/delete-after-create.json").is_file())
            repeated = self.save(root, events + [deletion])
            self.assertEqual(repeated["recordsAdded"], 0)
            self.assertEqual(repeated["patchCount"], 0)

    def test_message_ids_cannot_be_reused_with_different_content(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.save(root, self.create_events())
            changed = {"type": "message", "patchId": "patch-1", "message": {
                "id": "message-1", "authorRole": "user", "author": "User",
                "text": "Перезаписать старое сообщение", "createdAt": "2026-11-04T00:00:00Z",
            }}
            with self.assertRaisesRegex(ValueError, "collision"):
                self.save(root, [changed])

    def test_unknown_review_references_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            event = {"type": "message", "patchId": "missing", "message": {
                "id": "message-x", "authorRole": "user", "author": "User",
                "text": "Неизвестная карточка", "createdAt": "2026-11-01T00:00:00Z",
            }}
            with self.assertRaisesRegex(ValueError, "unknown review"):
                self.save(root, [event])

    def test_reviews_survive_document_revision_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.save(root, self.create_events())
            patches = load_reviews(root, self.project_id, self.document_id, "0.40")
            self.assertEqual(len(patches), 1)
            self.assertEqual(patches[0]["discussion"][0]["text"], "Проверь формулу")


if __name__ == "__main__":
    unittest.main(verbosity=2)
