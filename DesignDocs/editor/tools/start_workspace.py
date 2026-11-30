#!/usr/bin/env python3
"""Start the local model service and Aeo DesignFlow workspace."""
from __future__ import annotations
import argparse
import subprocess
import sys
from pathlib import Path
from runtime.configuration import load_config
from runtime.llama_server import start as start_llama, stop as stop_llama
from runtime.project_paths import EDITOR_ROOT, resolve_project_root


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, help="Host documentation project root")
    args = parser.parse_args()
    root = resolve_project_root(args.project_root)
    config = load_config(root)
    try:
        llama_process = start_llama(config)
    except OSError as error:
        print(
            f"llama.cpp startup failed: {error}. "
            "The documentation workspace will start without a model.",
            flush=True,
        )
        llama_process = None
    command = [
        sys.executable,
        str(EDITOR_ROOT / "tools" / "serve_docs.py"),
        "--project-root", str(root),
        "--open-browser",
    ]
    try:
        return subprocess.run(command, cwd=root, check=False).returncode
    except KeyboardInterrupt:
        return 130
    finally:
        stop_llama(llama_process)


if __name__ == "__main__":
    raise SystemExit(main())
