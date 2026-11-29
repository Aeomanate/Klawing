#!/usr/bin/env python3
"""Unit tests for the Python-owned translation pipeline."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

EDITOR_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EDITOR_ROOT / "tools"))

import serve_docs  # noqa: E402
from build_docs import calculate_column_widths  # noqa: E402
from serve_docs import DesignDocsHandler  # noqa: E402
from translation.block import translate_block  # noqa: E402
from translation.prompt import build_prompt  # noqa: E402
from translation.table import translate_table  # noqa: E402
from translation.validation import is_target_language, validate_tokens, validate_translation  # noqa: E402



class TranslationValidationTests(unittest.TestCase):
    def test_prompt_separates_source_and_context(self):
        prompt = build_prompt("Игрок перемещает окно.", "H1: Game", "ru", "en")
        self.assertIn("SOURCE TEXT:\nИгрок перемещает окно.", prompt)
        self.assertIn("reference-only", prompt)
        self.assertIn("H1: Game", prompt)

    def test_target_language_detection(self):
        self.assertTrue(is_target_language("Players move the character window.", "ru", "en"))
        self.assertFalse(is_target_language("Игрок перемещает окно персонажа.", "ru", "en"))
        self.assertFalse(is_target_language("Players move the character window.", "en", "ru"))
        self.assertFalse(is_target_language("Игрок перемещает окно персонажа.", "ru", "uk"))
        self.assertFalse(is_target_language("⟦DD_ROW1_COL1_START⟧Термин⟦DD_ROW1_COL1_END⟧ ⟦DD_ROW1_COL2_START⟧Определение⟦DD_ROW1_COL2_END⟧", "ru", "en"))

    def test_ordered_tokens(self):
        validate_tokens("A ⟦DD_A⟧ B ⟦DD_B⟧", ["⟦DD_A⟧", "⟦DD_B⟧"])
        with self.assertRaisesRegex(ValueError, "order changed"):
            validate_tokens("⟦DD_B⟧ ⟦DD_A⟧", ["⟦DD_A⟧", "⟦DD_B⟧"])
        with self.assertRaisesRegex(ValueError, "removed, or duplicated"):
            validate_tokens("⟦DD_A⟧", ["⟦DD_A⟧", "⟦DD_B⟧"])

    def test_prompt_echo_context_leak_and_russian_output_are_rejected(self):
        source = "Игрок перемещает окно персонажа во время сетевого раунда."
        context = "H1: Game"
        prompt = build_prompt(source, context, "ru", "en")
        with self.assertRaisesRegex(ValueError, "prompt/context"):
            validate_translation(prompt, prompt, source, [], context, "ru", "en")
        with self.assertRaisesRegex(ValueError, "context"):
            validate_translation("H1: Game", prompt, source, [], context, "ru", "en")
        with self.assertRaisesRegex(ValueError, "Cyrillic"):
            validate_translation("Игрок перемещает окно персонажа во время раунда.", prompt, source, [], "", "ru", "en")


    def test_block_service_uses_python_provider_and_validates_before_return(self):
        payload = {
            "model": "test-model", "sourceLanguageCode": "ru", "targetLanguageCode": "en",
            "source": "Игрок перемещает окно персонажа во время раунда.",
            "tokens": ["⟦DD_KEEP_0⟧"], "context": "H1: Game",
        }

        class FakeProvider:
            def __init__(self, settings): pass
            def translate(self, model, prompt, source_code, target_code, temperature, max_tokens):
                self.prompt = prompt
                return {"text": "The player moves the character window. ⟦DD_KEEP_0⟧",
                        "model": model, "elapsedMs": 4, "promptTokens": 9, "outputTokens": 7}

        config = {"translation": {"temperature": 0.1, "maxTokens": 256},
                  "llamaServer": {"host": "127.0.0.1", "port": 8080, "model": "test-model"}}
        with patch("translation.block.LlamaCppProvider", FakeProvider):
            result = translate_block(payload, config)
        self.assertEqual(result["text"], "The player moves the character window. ⟦DD_KEEP_0⟧")
        self.assertIn("⟦DD_KEEP_0⟧", result["text"])
        self.assertEqual(result["model"], "test-model")


    def test_translategemma_receives_only_source_text_and_accepts_short_heading(self):
        payload = {
            "model": "mradermacher/translategemma-4b-it-GGUF:Q4_K_M",
            "sourceLanguageCode": "ru", "targetLanguageCode": "en",
            "source": "Игровой дизайн (GDD)", "tokens": [],
            "context": "H1: Термины\nDocument context must not be sent as source.",
        }
        captured = {}

        class FakeProvider:
            def __init__(self, settings): pass
            def translate(self, model, prompt, source_code, target_code, temperature, max_tokens):
                captured.update(prompt=prompt, source=source_code, target=target_code)
                return {"text": "Game Design (GDD)", "model": model, "elapsedMs": 1}

        config = {"translation": {"temperature": 0.1, "maxTokens": 256},
                  "llamaServer": {"host": "127.0.0.1", "port": 8080, "model": payload["model"]}}
        with patch("translation.block.LlamaCppProvider", FakeProvider):
            result = translate_block(payload, config)
        self.assertEqual(captured["prompt"], "Игровой дизайн (GDD)")
        self.assertEqual(captured["source"], "ru")
        self.assertEqual(captured["target"], "en")
        self.assertEqual(result["text"], "Game Design (GDD)")

    def test_ukrainian_translation_is_not_rejected_as_cyrillic_source_residue(self):
        source = "Игрок перемещает окно персонажа во время раунда."
        output = "Гравець переміщує вікно персонажа під час раунду."
        self.assertEqual(validate_translation(output, "prompt", source, [], "", "ru", "uk"), output)

    def test_valid_translation(self):
        source = "Игрок перемещает окно персонажа во время раунда."
        output = "The player moves the character window during the round. ⟦DD_KEEP_0⟧"
        self.assertEqual(validate_translation(output, "prompt", source, ["⟦DD_KEEP_0⟧"], "", "ru", "en"), output)


class TableTranslationTests(unittest.TestCase):
    def test_table_batches_are_delimited_and_return_cell_records(self):
        payload = {
            "model": "test-model", "sourceLanguageCode": "ru", "targetLanguageCode": "en",
            "tableKind": "generic", "context": "H1: Game",
            "cells": [
                {"rowIndex": 1, "columnIndex": 1, "tokenPrefix": "R1C1", "source": "Параметр", "tokens": [], "startToken": "⟦DD_R1C1_START⟧", "endToken": "⟦DD_R1C1_END⟧"},
                {"rowIndex": 1, "columnIndex": 2, "tokenPrefix": "R1C2", "source": "Значение", "tokens": [], "startToken": "⟦DD_R1C2_START⟧", "endToken": "⟦DD_R1C2_END⟧"},
            ],
        }

        class FakeProvider:
            def __init__(self, settings): pass
            def translate(self, model, prompt, source_code, target_code, temperature, max_tokens):
                self.assertion = "SOURCE TEXT:" in prompt
                source = prompt.split("SOURCE TEXT:\n", 1)[1]
                pieces = []
                import re
                for match in re.finditer(r"(⟦DD_[^⟧]+_START⟧)(.*?)(⟦DD_[^⟧]+_END⟧)", source, re.S):
                    pieces.append(match.group(1) + "Translated cell" + match.group(3))
                return {"text": "\n".join(pieces), "model": model, "elapsedMs": 5, "promptTokens": 10, "outputTokens": 8}

        config = {"translation": {"temperature": 0.1, "maxTokens": 256, "tableRowsPerRequest": 3},
                  "llamaServer": {"host": "127.0.0.1", "port": 8080}}
        with patch("translation.table.LlamaCppProvider", FakeProvider):
            result = translate_table(payload, config)
        self.assertEqual(len(result["cells"]), 2)
        self.assertEqual(result["cells"][0]["translation"], "Translated cell")
        self.assertEqual(result["cells"][1]["columnIndex"], 2)

    def test_rejected_multirow_batch_retries_each_row(self):
        payload = {
            "model": "test-model", "sourceLanguageCode": "ru", "targetLanguageCode": "en",
            "tableKind": "glossary", "context": "H1: Terms",
            "cells": [
                {"rowIndex": row, "columnIndex": 1, "tokenPrefix": f"R{row}C1",
                 "source": source, "tokens": [], "startToken": f"⟦DD_R{row}C1_START⟧",
                 "endToken": f"⟦DD_R{row}C1_END⟧"}
                for row, source in ((1, "Термин"), (2, "Определение"))
            ],
        }

        class FakeProvider:
            calls = 0
            def __init__(self, settings): pass
            def translate(self, model, prompt, source_code, target_code, temperature, max_tokens):
                self.calls += 1
                import re
                tokens = re.findall(r"⟦DD_[^⟧]+_(?:START|END)⟧", prompt)
                if len(tokens) > 2:
                    return {"text": "malformed batch", "model": model}
                start = tokens[0]
                end = tokens[1]
                return {"text": start + "Translated term" + end, "model": model, "elapsedMs": 1}

        config = {"translation": {"temperature": 0.1, "maxTokens": 256, "tableRowsPerRequest": 2},
                  "llamaServer": {"host": "127.0.0.1", "port": 8080}}
        with patch("translation.table.LlamaCppProvider", FakeProvider):
            result = translate_table(payload, config)
        self.assertEqual(len(result["cells"]), 2)
        self.assertEqual([item["rowIndex"] for item in result["cells"]], [1, 2])


class WorkspaceApiTests(unittest.TestCase):
    def test_same_origin_models_and_translation_routes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            data = root / "data"
            (data / "source").mkdir(parents=True)
            (data / "reviews").mkdir(parents=True)
            source_file = data / "source" / "design.md"
            source_file.write_text("# Test document\n\nSource paragraph.", encoding="utf-8")
            project = {
                "projectId": "test-workspace", "documentVersion": "0.1",
                "sourceLanguage": "ru", "targetLanguages": ["uk", "en"],
                "defaultTargetLanguage": "uk", "translationSettings": {"cacheCapacity": 100},
                "documents": [{"id": "design", "version": "0.1", "source": "source/design.md", "output": "Design.html"}],
            }
            project_file = data / "project.json"
            project_file.write_text(json.dumps(project), encoding="utf-8")
            previous_paths = (serve_docs.ROOT, serve_docs.DATA, serve_docs.PROJECT_FILE)
            serve_docs.ROOT, serve_docs.DATA, serve_docs.PROJECT_FILE = root, data, project_file
            server = ThreadingHTTPServer(("127.0.0.1", 0), DesignDocsHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"

            class FakeProvider:
                def __init__(self, settings): pass
                def models(self): return ["test-model"]

            try:
                with patch("serve_docs.load_config", return_value={"llamaServer": {"host": "127.0.0.1", "port": 8080, "executable": "llama-server.exe", "model": "model.gguf"}}), \
                     patch("serve_docs.LlamaCppProvider", FakeProvider):
                    with urlopen(base + "/api/models", timeout=3) as response:
                        self.assertEqual(json.loads(response.read()), {"models": ["test-model"], "configured": True})

                with patch("serve_docs.load_config", return_value={"translation": {}, "llamaServer": {}}), \
                     patch("serve_docs.translate_block", return_value={"text": "Translated", "model": "test-model"}):
                    request = Request(base + "/api/translate", data=json.dumps({"source": "Текст", "sourceLanguageCode": "ru", "targetLanguageCode": "en"}).encode(),
                                      headers={"Content-Type": "application/json"}, method="POST")
                    with urlopen(request, timeout=3) as response:
                        self.assertEqual(json.loads(response.read())["text"], "Translated")

                with urlopen(base + "/api/languages", timeout=3) as response:
                    language_payload = json.loads(response.read())
                    self.assertEqual(language_payload["defaultLanguage"], "uk")
                    self.assertEqual([item["code"] for item in language_payload["languages"]], ["ru", "uk", "en"])

                cache_record = {
                    "projectId": project["projectId"], "documentId": "design", "sourceLanguageCode": "ru", "targetLanguageCode": "uk",
                    "sourceHash": "sourcehash", "contextHash": "contexthash", "blockType": "p",
                    "translation": "Перекладений абзац", "promptVersion": "2",
                }
                cache_request = Request(base + "/api/translation-cache", data=json.dumps({
                    "projectId": project["projectId"], "record": cache_record,
                }, ensure_ascii=False).encode(), headers={"Content-Type": "application/json"}, method="POST")
                with urlopen(cache_request, timeout=3) as response:
                    self.assertTrue(json.loads(response.read())["stored"])
                with urlopen(base + "/api/translation-cache?documentId=design&language=uk", timeout=3) as response:
                    self.assertEqual(json.loads(response.read())["translations"][0]["translation"], "Перекладений абзац")
                touch_request = Request(base + "/api/translation-cache/touch", data=json.dumps({
                    "projectId": project["projectId"], "documentId": "design",
                    "records": [{key: cache_record.get(key) for key in (
                        "projectId", "documentId", "targetLanguageCode", "sourceHash", "contextHash", "blockType", "promptVersion") }],
                }).encode(), headers={"Content-Type": "application/json"}, method="POST")
                with urlopen(touch_request, timeout=3) as response:
                    self.assertEqual(json.loads(response.read())["touched"], 1)

                source_revision = hashlib.sha256(source_file.read_bytes()).hexdigest()
                snapshot_payload = {
                    "projectId": project["projectId"], "documentId": "design", "documentVersion": "0.1",
                    "sourceRevision": source_revision, "targetLanguageCode": "uk",
                    "blocks": [{"anchorId": "design-a1", "sourceHash": "sourcehash", "translationHash": "translatedhash", "translated": True}],
                }
                snapshot_request = Request(base + "/api/translation-snapshot", data=json.dumps(snapshot_payload).encode(),
                                           headers={"Content-Type": "application/json"}, method="POST")
                with urlopen(snapshot_request, timeout=3) as response:
                    snapshot = json.loads(response.read())
                    self.assertEqual(snapshot["status"], "complete")
                    self.assertTrue(snapshot["translationVersion"].startswith("tv2-"))
                with urlopen(base + "/api/translation-snapshot?documentId=design&language=uk", timeout=3) as response:
                    self.assertEqual(json.loads(response.read())["snapshot"]["status"], "complete")

                review_payload = {
                    "format": "designdocs-reviews", "schemaVersion": 1,
                    "projectId": project["projectId"], "documentId": "design",
                    "documentVersion": project["documentVersion"], "patches": [],
                }
                with patch("serve_docs.save_reviews", return_value={"saved": True, "path": "data/reviews/DESIGN.json", "patchCount": 0}) as save:
                    request = Request(base + "/api/reviews", data=json.dumps(review_payload).encode(),
                                      headers={"Content-Type": "application/json"}, method="POST")
                    with urlopen(request, timeout=3) as response:
                        self.assertTrue(json.loads(response.read())["saved"])
                    save.assert_called_once()

                reading_payload = {
                    "format": "designdocs-reading-progress", "schemaVersion": 1,
                    "projectId": project["projectId"], "documentId": "design", "documentVersion": "0.1",
                    "knownChapters": ["Test"], "readChapters": ["Test"],
                    "baselineBlocks": {"Test": [{"kind": "paragraph", "hash": "a1b2c3d4"}]},
                    "baselineRevisions": {"Test": "0.1"},
                }
                with patch("serve_docs.save_reading_state", return_value={"saved": True, "path": "data/reviews/DESIGN.reading.json"}) as save_reading:
                    request = Request(base + "/api/reading-progress", data=json.dumps(reading_payload).encode(),
                                      headers={"Content-Type": "application/json"}, method="POST")
                    with urlopen(request, timeout=3) as response:
                        self.assertTrue(json.loads(response.read())["saved"])
                    save_reading.assert_called_once()

                with patch("serve_docs.load_config", return_value={"llamaServer": {"host": "127.0.0.1", "port": 8080, "executable": "", "model": ""}}):
                    with urlopen(base + "/api/models", timeout=3) as response:
                        self.assertEqual(json.loads(response.read()), {"models": [], "configured": False})

            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)
                serve_docs.ROOT, serve_docs.DATA, serve_docs.PROJECT_FILE = previous_paths


class TableLayoutTests(unittest.TestCase):
    def test_two_column_widths_are_equal_and_sum_to_one_hundred(self):
        table = BeautifulSoup("""
          <table><tr><th>Term</th><th>Definition</th></tr>
          <tr><td>Canvas</td><td>The shared surface that both players paint on during the match.</td></tr>
          <tr><td>Fuel</td><td>The amount of paint available for shooting and repainting other splatters.</td></tr></table>
        """, "html.parser").table
        first, second = calculate_column_widths(table, 2)
        self.assertAlmostEqual(first, 50, places=2)
        self.assertAlmostEqual(second, 50, places=2)
        self.assertAlmostEqual(first + second, 100, places=2)

    def test_balanced_multi_column_tables_remain_balanced(self):
        table = BeautifulSoup("<table><tr><th>A</th><th>B</th><th>C</th></tr></table>", "html.parser").table
        widths = calculate_column_widths(table, 3)
        self.assertEqual(len(widths), 3)
        self.assertTrue(all(abs(width - 100 / 3) < 0.01 for width in widths))


if __name__ == "__main__":
    unittest.main(verbosity=2)
