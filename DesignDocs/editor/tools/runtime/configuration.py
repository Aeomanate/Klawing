#!/usr/bin/env python3
"""Load and validate the single root configuration."""
from __future__ import annotations
import json
from pathlib import Path


def load_config(root: Path) -> dict:
    path = root / "designdocs.config.json"
    if not path.is_file():
        path = root / "designdocs.config.example.json"
    if not path.is_file():
        raise FileNotFoundError(f"Missing root configuration and example in {root}")
    config = json.loads(path.read_text(encoding="utf-8"))
    if set(config) != {"translation", "llamaServer", "workspace"}:
        raise ValueError("Root config must contain only translation, llamaServer, and workspace.")
    server = config.get("llamaServer")
    workspace = config.get("workspace")
    translation = config.get("translation")
    server_keys = {"executable", "host", "port", "model", "arguments", "environment", "startupTimeoutSeconds", "requestTimeoutSeconds"}
    if not isinstance(server, dict) or set(server) != server_keys:
        raise ValueError("llamaServer must contain only executable, host, port, model, arguments, and timeout settings.")
    if str(server.get("host", "")).lower() not in {"127.0.0.1", "localhost"}:
        raise ValueError("llamaServer.host must use loopback (127.0.0.1 or localhost).")
    if not 1 <= int(server.get("port", 0)) <= 65535:
        raise ValueError("llamaServer.port must be between 1 and 65535.")
    if not isinstance(server.get("arguments", []), list) or not all(isinstance(item, str) for item in server.get("arguments", [])):
        raise ValueError("llamaServer.arguments must be an array of strings.")
    environment = server.get("environment", {})
    if not isinstance(environment, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in environment.items()
    ):
        raise ValueError("llamaServer.environment must be an object of string values.")
    forbidden_environment = {"PATH", "SYSTEMROOT", "COMSPEC"}
    if any(key.upper() in forbidden_environment for key in environment):
        raise ValueError("llamaServer.environment cannot override essential process variables.")
    forbidden = {"--host", "--port", "-hf", "--model"}
    if any(item in forbidden or item.startswith(("--host=", "--port=", "--model=")) for item in server.get("arguments", [])):
        raise ValueError("llamaServer.arguments must not duplicate model, host, or port settings.")
    if not isinstance(workspace, dict) or set(workspace) != {"host", "port"}:
        raise ValueError("workspace must contain only host and port.")
    if str(workspace.get("host", "")).lower() not in {"127.0.0.1", "localhost"}:
        raise ValueError("workspace.host must use loopback (127.0.0.1 or localhost).")
    if not 1 <= int(workspace.get("port", 0)) <= 65535:
        raise ValueError("workspace.port must be between 1 and 65535.")
    request_timeout = int(server.get("requestTimeoutSeconds", 240))
    if not 10 <= request_timeout <= 1800:
        raise ValueError("llamaServer.requestTimeoutSeconds must be between 10 and 1800.")
    if not isinstance(translation, dict) or set(translation) != {"temperature", "maxTokens", "tableRowsPerRequest"}:
        raise ValueError("translation must contain only temperature, maxTokens, and tableRowsPerRequest.")
    if not isinstance(translation.get("temperature"), (int, float)) or not 0 <= float(translation["temperature"]) <= 2:
        raise ValueError("translation.temperature must be between 0 and 2.")
    if not isinstance(translation.get("maxTokens"), int) or not 1 <= translation["maxTokens"] <= 131072:
        raise ValueError("translation.maxTokens must be a positive integer.")
    if not isinstance(translation.get("tableRowsPerRequest", 3), int) or not 1 <= translation.get("tableRowsPerRequest", 3) <= 8:
        raise ValueError("translation.tableRowsPerRequest must be between 1 and 8.")
    return config
