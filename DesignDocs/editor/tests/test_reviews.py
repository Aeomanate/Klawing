#!/usr/bin/env python3
"""Tests for compact, Git-tracked review state."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

EDITOR_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EDITOR_ROOT / "tools"))
from reviews.store import clean_payload, load_reviews, merge_patches, save_reviews  # noqa: E402


class ReviewStoreTests(unittest.TestCase):
    def setUp(self):
        self.project_id = "test-project"
        self.document_id = "design"
        self.version = "0.39"
        self.legacy_patch = {
            "id": "patch-1", "projectId": self.project_id, "documentId": self.document_id,
            "documentVersion": "0.30", "kind": "correction", "status": "open",
            "target": {
                "anchorId": "design-a001", "blockType": "paragraph", "blockText": "Исходный абзац",
                "blockHash": "a1b2c3d4", "selectedText": "абзац", "prefix": "до", "suffix": "после", "section": "Глава",
                "sectionPath": [{"level": 1, "title": "Глава", "anchorId": "design-a000"}],
                "chapterNumber": 2, "paragraphNumber": 3, "tableIndex": 4, "rowIndex": 2,
            },
            "discussion": [{"id": "message-1", "authorRole": "user", "author": "Пользователь",
                            "text": "Проверь формулу", "createdAt": "2026-11-01T00:00:00Z"}],
            "createdAt": "2026-11-01T00:00:00Z", "updatedAt": "2026-11-01T00:00:00Z",
        }

    def test_legacy_metadata_is_removed_without_losing_discussion(self):
        payload = clean_payload({
            "projectId": self.project_id, "documentId": self.document_id,
            "documentVersion": self.version, "patches": [self.legacy_patch],
        }, self.project_id, self.document_id, self.version)
        patch = payload["patches"][0]
        self.assertEqual(patch["target"]["chapterTitle"], "Глава")
        self.assertEqual(patch["target"]["sectionPath"], [{"level": 1, "title": "Глава"}])
        self.assertNotIn("anchorId", patch["target"])
        self.assertEqual(patch["target"]["blockHash"], "a1b2c3d4")
        self.assertEqual(patch["target"]["blockType"], "paragraph")
        self.assertNotIn("projectId", patch)
        self.assertEqual(patch["discussion"][0]["text"], "Проверь формулу")

    def test_wrong_document_and_duplicate_ids_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "another project or document"):
            clean_payload({"projectId": "other", "documentId": self.document_id,
                           "documentVersion": self.version, "patches": []},
                          self.project_id, self.document_id, self.version)
        with self.assertRaisesRegex(ValueError, "Duplicate review ID"):
            clean_payload({"projectId": self.project_id, "documentId": self.document_id,
                           "documentVersion": self.version, "patches": [self.legacy_patch, self.legacy_patch]},
                          self.project_id, self.document_id, self.version)

    def test_save_is_atomic_and_loads_current_state(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            payload = {"projectId": self.project_id, "documentId": self.document_id,
                       "documentVersion": self.version, "patches": [self.legacy_patch]}
            result = save_reviews(root, payload, self.project_id, self.document_id, self.version)
            self.assertTrue(result["saved"])
            self.assertGreaterEqual(result["elapsedMs"], 0)
            self.assertGreater(result["bytesWritten"], 0)
            path = root / "data" / "reviews" / "DESIGN.json"
            stored = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(stored["format"], "designdocs-reviews")
            self.assertNotIn("documentVersion", stored)
            self.assertEqual(len(load_reviews(root, self.project_id, self.document_id, self.version)), 1)
            self.assertEqual(len(load_reviews(root, self.project_id, self.document_id, "0.40")), 1,
                             "Chapter-based review history must survive a new document revision")
            self.assertFalse(list(path.parent.glob("*.tmp")))

    def test_merge_deduplicates_discussion_and_message_ids(self):
        current = clean_payload({"projectId": self.project_id, "documentId": self.document_id,
                                 "documentVersion": self.version, "patches": [self.legacy_patch]},
                                self.project_id, self.document_id, self.version)["patches"]
        incoming = json.loads(json.dumps(current))
        incoming[0]["discussion"].append({"id": "message-2", "authorRole": "assistant", "author": "ИИ",
                                          "text": "Проверил", "createdAt": "2026-11-02T00:00:00Z"})
        merged = merge_patches(current, incoming)
        self.assertEqual(merged["added"], 0)
        self.assertEqual(merged["updated"], 1)
        self.assertEqual(len(merged["patches"][0]["discussion"]), 2)

    def test_ai_merge_cannot_close_or_reopen_a_discussion(self):
        current = clean_payload({"projectId": self.project_id, "documentId": self.document_id,
                                 "documentVersion": self.version, "patches": [self.legacy_patch]},
                                self.project_id, self.document_id, self.version)["patches"]
        incoming = json.loads(json.dumps(current))
        incoming[0]["status"] = "accepted"
        merged = merge_patches(current, incoming, preserve_status=True)
        self.assertEqual(merged["patches"][0]["status"], "open")

    def test_legacy_proposal_becomes_a_discussion_message(self):
        legacy = dict(self.legacy_patch, proposedText="Старое отдельное поле нужно убрать.")
        payload = clean_payload({"projectId": self.project_id, "documentId": self.document_id,
                                 "documentVersion": self.version, "patches": [legacy]},
                                self.project_id, self.document_id, self.version)
        patch = payload["patches"][0]
        self.assertNotIn("proposedText", patch)
        self.assertIn("Старое отдельное поле нужно убрать.", [item["text"] for item in patch["discussion"]])

    def test_multiline_discussion_text_survives_save_and_is_preformatted(self):
        multiline = dict(self.legacy_patch)
        multiline["discussion"] = [{"id": "message-lines", "authorRole": "user", "author": "User",
                                     "text": "Первая строка\nВторая строка\nТретья строка", "createdAt": "2026-11-01T00:00:00Z"}]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            payload = {"projectId": self.project_id, "documentId": self.document_id,
                       "documentVersion": self.version, "patches": [multiline]}
            save_reviews(root, payload, self.project_id, self.document_id, self.version)
            path = root / "data" / "reviews" / "DESIGN.json"
            stored = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(stored["patches"][0]["discussion"][0]["text"], multiline["discussion"][0]["text"])
            self.assertGreater(len(path.read_text(encoding="utf-8").splitlines()), 10)
        css = (EDITOR_ROOT / "assets/css/design-docs.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.review-message p[^}]*white-space:\s*pre-wrap")

    def test_closed_reviews_are_preserved_in_state(self):
        closed = dict(self.legacy_patch, status="accepted")
        payload = clean_payload({"projectId": self.project_id, "documentId": self.document_id,
                                 "documentVersion": self.version, "patches": [closed]},
                                self.project_id, self.document_id, self.version)
        self.assertEqual(payload["patches"][0]["status"], "accepted")


if __name__ == "__main__":
    unittest.main(verbosity=2)
