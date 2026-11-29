#!/usr/bin/env python3
"""Resolve the host project and the reusable editor installation independently."""
from __future__ import annotations

import os
from pathlib import Path

EDITOR_ROOT = Path(__file__).resolve().parents[2]


def _is_project_root(path: Path) -> bool:
    return (path / "data" / "project.json").is_file() and (path / "data" / "source").is_dir()


def resolve_project_root(explicit: str | Path | None = None, *, editor_root: Path = EDITOR_ROOT) -> Path:
    """Find the host workspace without assuming that the editor is at <root>/editor."""
    if explicit:
        explicit_path = Path(explicit).expanduser().resolve()
        if _is_project_root(explicit_path):
            return explicit_path
        raise FileNotFoundError(f"The supplied project root is invalid: {explicit_path}")

    candidates: list[Path] = []
    environment_root = os.environ.get("DESIGNDOCS_PROJECT_ROOT")
    if environment_root:
        candidates.append(Path(environment_root).expanduser())
    candidates.extend([editor_root.parent, *editor_root.parents, Path.cwd(), *Path.cwd().parents])

    seen: set[Path] = set()
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue
        seen.add(resolved)
        if _is_project_root(resolved):
            return resolved
    raise FileNotFoundError(
        "Cannot locate the host documentation project. Pass --project-root, set "
        "DESIGNDOCS_PROJECT_ROOT, or run the command from a directory containing data/project.json."
    )
