from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

EDITOR_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EDITOR_ROOT / "tools"))
from reviews.reading import clean_state, load_reading_state, save_reading_state  # noqa: E402


class ReadingProgressTests(unittest.TestCase):
    def setUp(self):
        self.state = {
            "format": "designdocs-reading-progress",
            "schemaVersion": 1,
            "projectId": "test-project",
            "documentId": "gdd",
            "documentVersion": "0.88",
            "knownChapters": ["Chapter A", "Chapter B"],
            "readChapters": ["Chapter A"],
            "baselineBlocks": {
                "Chapter A": [
                    {"kind": "paragraph", "hash": "a1b2c3d4"},
                    {"kind": "paragraph", "hash": "a1b2c3d4"},
                    {"kind": "table-row", "hash": "11223344"},
                ]
            },
            "baselineRevisions": {"Chapter A": "0.88"},
        }

    def test_v1_chapter_confirmation_migrates_to_paragraph_identities(self):
        result = clean_state(self.state, "test-project", "gdd", "0.89")
        self.assertEqual(result["schemaVersion"], 3)
        self.assertEqual(result["documentVersion"], "0.89")
        self.assertEqual(result["readChapters"], ["Chapter A"])
        self.assertEqual(
            result["readParagraphs"],
            {"Chapter A": ["a1b2c3d4:1", "a1b2c3d4:2"]},
        )

    def test_schema_v2_preserves_partial_paragraph_progress(self):
        payload = clean_state(self.state, "test-project", "gdd", "0.88")
        payload["readChapters"] = []
        payload["readParagraphs"] = {"Chapter A": ["a1b2c3d4:1"]}
        result = clean_state(payload, "test-project", "gdd", "0.89")
        self.assertEqual(result["readParagraphs"], {"Chapter A": ["a1b2c3d4:1"]})
        self.assertEqual(result["readChapters"], [])

    def test_unknown_chapter_and_bad_hash_are_rejected(self):
        bad = json.loads(json.dumps(self.state))
        bad["readChapters"].append("Missing")
        with self.assertRaisesRegex(ValueError, "readChapters"):
            clean_state(bad, "test-project", "gdd", "0.88")
        bad = json.loads(json.dumps(self.state))
        bad["baselineBlocks"]["Chapter A"][0]["hash"] = "not-a-hash"
        with self.assertRaisesRegex(ValueError, "hash"):
            clean_state(bad, "test-project", "gdd", "0.88")

    def test_invalid_paragraph_identity_is_rejected(self):
        payload = clean_state(self.state, "test-project", "gdd", "0.88")
        payload["readParagraphs"] = {"Chapter A": ["not-a-paragraph-key"]}
        with self.assertRaisesRegex(ValueError, "paragraph identity"):
            clean_state(payload, "test-project", "gdd", "0.88")

    def test_schema_v3_preserves_independent_table_row_progress(self):
        payload = clean_state(self.state, "test-project", "gdd", "0.88")
        payload["readParagraphs"] = {}
        payload["readBlocks"] = {"Chapter A": ["11223344:1"]}
        result = clean_state(payload, "test-project", "gdd", "0.89")
        self.assertEqual(result["readBlocks"], {"Chapter A": ["11223344:1"]})

    def test_schema_v2_chapter_confirmation_migrates_table_rows(self):
        payload = clean_state(self.state, "test-project", "gdd", "0.88")
        payload["schemaVersion"] = 2
        payload["readChapters"] = ["Chapter A"]
        payload["readParagraphs"] = {"Chapter A": ["a1b2c3d4:1", "a1b2c3d4:2"]}
        payload.pop("readBlocks", None)
        result = clean_state(payload, "test-project", "gdd", "0.89")
        self.assertEqual(result["readChapters"], ["Chapter A"])
        self.assertEqual(result["readBlocks"], {"Chapter A": ["11223344:1"]})

    def test_schema_v3_missing_legacy_row_map_is_migrated(self):
        payload = clean_state(self.state, "test-project", "gdd", "0.88")
        payload["readBlocks"] = {}
        result = clean_state(payload, "test-project", "gdd", "0.89")
        self.assertEqual(result["readBlocks"], {"Chapter A": ["11223344:1"]})
        self.assertEqual(result["readChapters"], ["Chapter A"])

    def test_schema_v3_unchecked_row_clears_chapter_confirmation(self):
        payload = clean_state(self.state, "test-project", "gdd", "0.88")
        payload["readBlocks"] = {"Chapter A": []}
        result = clean_state(payload, "test-project", "gdd", "0.89")
        self.assertEqual(result["readBlocks"], {"Chapter A": []})
        self.assertEqual(result["readChapters"], [])

    def test_invalid_table_row_identity_is_rejected(self):
        payload = clean_state(self.state, "test-project", "gdd", "0.88")
        payload["schemaVersion"] = 3
        payload["readBlocks"] = {"Chapter A": ["not-a-block-key"]}
        with self.assertRaisesRegex(ValueError, "block identity"):
            clean_state(payload, "test-project", "gdd", "0.88")

    def test_save_is_atomic_pretty_and_reloadable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            expected = clean_state(self.state, "test-project", "gdd", "0.88")
            result = save_reading_state(root, self.state, "test-project", "gdd", "0.88")
            self.assertTrue(result["saved"])
            path = root / "data/reviews/GDD.reading.json"
            self.assertGreater(len(path.read_text(encoding="utf-8").splitlines()), 10)
            self.assertEqual(load_reading_state(root, "test-project", "gdd", "0.88"), expected)
            self.assertFalse(list(path.parent.glob("*.tmp")))


if __name__ == "__main__":
    unittest.main()
