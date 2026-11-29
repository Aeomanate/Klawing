#!/usr/bin/env python3
"""Own the lifecycle of the configured local llama.cpp process."""
from __future__ import annotations
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


def _is_ready(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            payload = json.loads(response.read().decode("utf-8"))
            return response.status == 200 and isinstance(payload.get("data"), list)
    except (OSError, urllib.error.URLError, json.JSONDecodeError, AttributeError):
        return False


def start(config: dict) -> subprocess.Popen | None:
    settings = config["llamaServer"]
    executable_value = str(settings.get("executable", "")).strip()
    model_value = str(settings.get("model", "")).strip()
    if not executable_value or not model_value:
        missing = " and ".join(name for name, value in (("executable", executable_value), ("model", model_value)) if not value)
        print(f"llamaServer.{missing} is empty; automatic model startup is disabled.", flush=True)
        return None
    executable = Path(executable_value).expanduser()
    base_url = f"http://{settings['host']}:{int(settings['port'])}/v1"
    health_url = f"{base_url}/models"
    if _is_ready(health_url):
        print(f"Using the already running llama.cpp server: {health_url}", flush=True)
        return None
    if not executable.is_file():
        print(f"llama-server.exe was not found: {executable}", flush=True)
        print("Correct llamaServer.executable in designdocs.config.json. The editor will still start.", flush=True)
        return None

    local_model = Path(model_value).expanduser().resolve()
    if local_model.suffix.lower() == ".gguf":
        if not local_model.is_file():
            raise FileNotFoundError(f"Configured GGUF model does not exist: {local_model}")
        model_args = ["-m", str(local_model)]
    else:
        model_args = ["-hf", model_value]
    command = [
        str(executable), *model_args,
        *settings.get("arguments", []),
        "--host", str(settings["host"]),
        "--port", str(int(settings["port"])),
    ]
    creation_flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0) if sys.platform == "win32" else 0
    print(f"Starting llama.cpp: {executable}", flush=True)
    process_environment = os.environ.copy()
    process_environment.update(settings.get("environment", {}))
    process = subprocess.Popen(
        command, cwd=executable.parent, creationflags=creation_flags, env=process_environment
    )
    timeout = max(5, int(settings.get("startupTimeoutSeconds", 90)))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            print(f"llama-server exited during startup with code {process.returncode}.", flush=True)
            return None
        if _is_ready(health_url):
            print(f"llama.cpp is ready: {health_url}", flush=True)
            return process
        time.sleep(1)
    print(f"llama.cpp did not become ready within {timeout} seconds. The editor will start anyway.", flush=True)
    return process


def stop(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    print("Stopping the llama.cpp process started by this workspace…", flush=True)
    process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3)
