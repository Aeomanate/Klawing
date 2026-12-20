#!/usr/bin/env python3
"""Tests for the single-source host configuration contract."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from runtime.configuration import load_config
from runtime.llama_server import start as start_llama
from start_workspace import main as start_workspace_main
from unittest.mock import patch


def valid_config() -> dict:
    return {
        "translation": {"temperature": 0.1, "maxTokens": 4096, "tableRowsPerRequest": 3},
        "llamaServer": {
            "executable": "", "host": "127.0.0.1", "port": 8080, "model": "",
            "arguments": ["--jinja"], "environment": {}, "startupTimeoutSeconds": 90, "requestTimeoutSeconds": 240,
        },
        "workspace": {"host": "127.0.0.1", "port": 8000},
    }


class ConfigurationTests(unittest.TestCase):
    def test_model_and_executable_may_be_empty_for_document_only_use(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "designdocs.config.example.json").write_text(json.dumps(valid_config()), encoding="utf-8")
            loaded = load_config(root)
            self.assertEqual(loaded["llamaServer"]["model"], "")
            self.assertEqual(loaded["llamaServer"]["executable"], "")

    def test_machine_local_config_overrides_example(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "designdocs.config.example.json").write_text(json.dumps(valid_config()), encoding="utf-8")
            local = valid_config()
            local["llamaServer"]["model"] = "local-model.gguf"
            (root / "designdocs.config.json").write_text(json.dumps(local), encoding="utf-8")
            self.assertEqual(load_config(root)["llamaServer"]["model"], "local-model.gguf")

    def test_non_loopback_hosts_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = valid_config()
            config["llamaServer"]["host"] = "0.0.0.0"
            (root / "designdocs.config.example.json").write_text(json.dumps(config), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "loopback"):
                load_config(root)

    def test_server_arguments_cannot_duplicate_host_port_or_model(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = valid_config()
            config["llamaServer"]["arguments"] = ["--port", "8081"]
            (root / "designdocs.config.example.json").write_text(json.dumps(config), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must not duplicate"):
                load_config(root)

    def test_missing_model_disables_automatic_start_without_spawning_a_process(self):
        config = valid_config()
        config["llamaServer"]["executable"] = "D:/tools/llama-server.exe"
        with patch("runtime.llama_server.subprocess.Popen") as spawn:
            self.assertIsNone(start_llama(config))
            spawn.assert_not_called()

    def test_workspace_starts_when_model_startup_fails(self):
        with (
            patch("start_workspace.resolve_project_root", return_value=Path("D:/Klawing")),
            patch("start_workspace.load_config", return_value=valid_config()),
            patch("start_workspace.start_llama", side_effect=FileNotFoundError("configured GGUF model is missing")),
            patch("start_workspace.subprocess.run") as run,
            patch("sys.argv", ["start_workspace.py", "--project-root", "D:/Klawing"]),
        ):
            run.return_value.returncode = 0
            self.assertEqual(start_workspace_main(), 0)
            run.assert_called_once()

    def test_environment_values_must_be_strings(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = valid_config()
            config["llamaServer"]["environment"] = {"LLAMA_ARG_CHAT_TEMPLATE_KWARGS_SOURCE_LANG_CODE": 7}
            (root / "designdocs.config.example.json").write_text(json.dumps(config), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "object of string values"):
                load_config(root)

    def test_environment_overrides_are_passed_to_child_process(self):
        config = valid_config()
        config["llamaServer"].update({
            "executable": "D:/tools/llama-server.exe", "model": "org/model:Q4",
            "environment": {
                "LLAMA_ARG_CHAT_TEMPLATE_KWARGS_SOURCE_LANG_CODE": "ru",
                "LLAMA_ARG_CHAT_TEMPLATE_KWARGS_TARGET_LANG_CODE": "en",
            },
        })
        with patch("runtime.llama_server._is_ready", return_value=False), \
             patch("runtime.llama_server.Path.is_file", return_value=True), \
             patch("runtime.llama_server.subprocess.Popen") as spawn, \
             patch("runtime.llama_server.time.monotonic", side_effect=[0, 100]):
            spawn.return_value.poll.return_value = None
            start_llama(config)
            child_env = spawn.call_args.kwargs["env"]
            self.assertEqual(child_env["LLAMA_ARG_CHAT_TEMPLATE_KWARGS_SOURCE_LANG_CODE"], "ru")
            self.assertEqual(child_env["LLAMA_ARG_CHAT_TEMPLATE_KWARGS_TARGET_LANG_CODE"], "en")


if __name__ == "__main__":
    unittest.main(verbosity=2)
