"""Expected browser disconnects must not escape the HTTP handler."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

EDITOR_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EDITOR_ROOT / "tools"))
from serve_docs import is_client_disconnect  # noqa: E402


class ClientDisconnectTests(unittest.TestCase):
    def test_common_socket_disconnects_are_ignored(self):
        for error in (BrokenPipeError(), ConnectionAbortedError(), ConnectionResetError()):
            with self.subTest(error=type(error).__name__):
                self.assertTrue(is_client_disconnect(error))

    def test_platform_specific_disconnect_codes_are_ignored(self):
        for code in (10053, 10054, 10058):
            error = OSError("client disconnected")
            error.winerror = code
            with self.subTest(winerror=code):
                self.assertTrue(is_client_disconnect(error))
        for code in (32, 104, 107):
            error = OSError(code, "client disconnected")
            with self.subTest(errno=code):
                self.assertTrue(is_client_disconnect(error))

    def test_unrelated_io_errors_are_not_hidden(self):
        self.assertFalse(is_client_disconnect(OSError(5, "disk read failure")))


if __name__ == "__main__":
    unittest.main()
