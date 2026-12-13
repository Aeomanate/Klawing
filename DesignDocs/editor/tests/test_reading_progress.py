from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

EDITOR_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EDITOR_ROOT / "tools"))
from reviews.reading import load_reading_state, save_reading_events  # noqa: E402


class ReadingProgressTests(unittest.TestCase):
    def setUp(self):
        self.project = "test-project"
        self.document = "gdd"
        self.version = "0.92"

    def payload(self, events):
        return {
            "format": "designdocs-reading-events",
            "schemaVersion": 1,
            "projectId": self.project,
            "documentId": self.document,
            "documentVersion": self.version,
            "events": events,
        }

    def event(self, event_id, event_type, chapter, **values):
        return {
            "id": event_id, "type": event_type, "chapterTitle": chapter,
            "createdAt": "2026-11-01T00:00:00.000Z", **values,
        }

    def save(self, root, events):
        return save_reading_events(root, self.payload(events), self.project, self.document, self.version)

    def test_progress_is_stored_as_independent_immutable_events(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            events = [
                self.event("known-a", "known", "Chapter A", known=True, order=0),
                self.event("baseline-a", "baseline", "Chapter A", blocks=[
                    {"kind": "paragraph", "hash": "a1b2c3d4"},
                    {"kind": "table-row", "hash": "11223344"},
                ], revision="0.92"),
                self.event("paragraph-a", "paragraph", "Chapter A", key="a1b2c3d4:1", read=True),
                self.event("row-a", "block", "Chapter A", key="11223344:1", read=True),
                self.event("chapter-a", "chapter", "Chapter A", read=True),
            ]
            result = self.save(root, events)
            directory = root / "data/reviews/GDD.reading/events"
            self.assertEqual(result["state"]["knownChapters"], ["Chapter A"])
            self.assertEqual(result["state"]["readChapters"], ["Chapter A"])
            self.assertEqual(result["state"]["readParagraphs"], {"Chapter A": ["a1b2c3d4:1"]})
            self.assertEqual(result["state"]["readBlocks"], {"Chapter A": ["11223344:1"]})
            self.assertEqual(len(list(directory.glob("*.json"))), 5)
            self.assertFalse((root / "data/reviews/GDD.reading.json").exists())

    def test_updates_to_different_chapters_merge_without_overwriting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = [
                self.event("known-a", "known", "Chapter A", known=True, order=0),
                self.event("paragraph-a", "paragraph", "Chapter A", key="a1b2c3d4:1", read=True),
            ]
            second = [
                self.event("known-b", "known", "Chapter B", known=True, order=1),
                self.event("paragraph-b", "paragraph", "Chapter B", key="b1c2d3e4:1", read=True),
            ]
            self.save(root, first)
            self.save(root, second)
            state = load_reading_state(root, self.project, self.document, self.version)
            self.assertEqual(state["knownChapters"], ["Chapter A", "Chapter B"])
            self.assertEqual(state["readParagraphs"], {
                "Chapter A": ["a1b2c3d4:1"],
                "Chapter B": ["b1c2d3e4:1"],
            })

    def test_concurrent_marks_on_different_paragraphs_are_both_retained(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.save(root, [self.event("known", "known", "Chapter A", known=True, order=0)])
            client_a = [
                self.event("paragraph-a", "paragraph", "Chapter A", key="a1b2c3d4:1", read=True),
            ]
            client_b = [
                self.event("paragraph-b", "paragraph", "Chapter A", key="b1c2d3e4:1", read=True),
            ]
            self.save(root, client_a)
            self.save(root, client_b)
            state = load_reading_state(root, self.project, self.document, self.version)
            self.assertEqual(state["readParagraphs"]["Chapter A"], ["a1b2c3d4:1", "b1c2d3e4:1"])

    def test_unread_tombstone_wins_by_timestamp_without_rewriting_old_event(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.save(root, [
                self.event("known", "known", "Chapter A", known=True, order=0),
                self.event("read", "paragraph", "Chapter A", key="a1b2c3d4:1", read=True),
            ])
            unread = self.event("unread", "paragraph", "Chapter A", key="a1b2c3d4:1", read=False)
            unread["createdAt"] = "2026-11-02T00:00:00.000Z"
            self.save(root, [unread])
            state = load_reading_state(root, self.project, self.document, self.version)
            self.assertEqual(state["readParagraphs"], {})
            directory = root / "data/reviews/GDD.reading/events"
            self.assertTrue((directory / "read.json").is_file())
            self.assertTrue((directory / "unread.json").is_file())

    def test_repeated_event_delivery_is_idempotent_and_collision_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            event = self.event("known-a", "known", "Chapter A", known=True, order=0)
            first = self.save(root, [event])
            second = self.save(root, [event])
            self.assertEqual(first["recordsAdded"], 1)
            self.assertEqual(second["recordsAdded"], 0)
            changed = dict(event, known=False)
            with self.assertRaisesRegex(ValueError, "collision"):
                self.save(root, [changed])

    def test_invalid_paragraph_and_block_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bad = self.event("bad", "paragraph", "Chapter A", key="not-a-key", read=True)
            with self.assertRaisesRegex(ValueError, "Invalid paragraph/table-row"):
                self.save(root, [bad])
            bad = self.event("bad-row", "block", "Chapter A", key="not-a-key", read=True)
            with self.assertRaisesRegex(ValueError, "Invalid paragraph/table-row"):
                self.save(root, [bad])

    def test_document_revision_does_not_erase_reading_progress(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.save(root, [self.event("known", "known", "Chapter A", known=True, order=0)])
            state = load_reading_state(root, self.project, self.document, "0.93")
            self.assertEqual(state["knownChapters"], ["Chapter A"])
            self.assertEqual(state["documentVersion"], "0.93")


if __name__ == "__main__":
    unittest.main(verbosity=2)
