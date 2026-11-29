#!/usr/bin/env python3
"""Tests for editor/host project path independence."""
from __future__ import annotations

import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from runtime.project_paths import resolve_project_root


class ProjectPathTests(unittest.TestCase):
    def test_finds_host_ancestor_of_nested_editor_checkout(self):
        with tempfile.TemporaryDirectory() as temporary:
            host = Path(temporary) / "workspace"
            editor = host / "vendor" / "aeo-designflow"
            (host / "data" / "source").mkdir(parents=True)
            editor.mkdir(parents=True)
            (host / "data" / "project.json").write_text(json.dumps({"projectId": "test"}), encoding="utf-8")
            self.assertEqual(resolve_project_root(editor_root=editor), host.resolve())

    def test_explicit_project_root_can_be_outside_editor_ancestors(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            host = base / "host"
            editor = base / "shared" / "aeo-designflow"
            (host / "data" / "source").mkdir(parents=True)
            editor.mkdir(parents=True)
            (host / "data" / "project.json").write_text("{}", encoding="utf-8")
            self.assertEqual(resolve_project_root(host, editor_root=editor), host.resolve())

    def test_rejects_directory_without_project_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            editor = Path(temporary) / "editor"
            editor.mkdir()
            with patch("runtime.project_paths.Path.cwd", return_value=editor):
                with self.assertRaises(FileNotFoundError):
                    resolve_project_root(editor_root=editor)


if __name__ == "__main__":
    unittest.main()
