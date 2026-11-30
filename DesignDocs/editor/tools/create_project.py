#!/usr/bin/env python3
"""Create a clean documentation project that uses Aeo DesignFlow."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

EDITOR_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EDITOR_ROOT / "tools"))
TEMPLATE_ROOT = EDITOR_ROOT / "templates" / "project-root"
SOLUTION_VERSION = "2"
EDITOR_VERSION = 58
DOCUMENT_VERSION = "0.1"
RELEASE_VERSION = f"{SOLUTION_VERSION}.{EDITOR_VERSION}.1"


def starter_document(title: str, purpose: str) -> str:
    return f"""# {title}

Content revision 0.1. Describe the project and update `data/project.json`.

## Document purpose

{purpose}

## Main sections

Add chapters as the design develops. Describe concrete behavior and constraints for every approved rule.

## Open questions

Create questions and discussions in the editor. They are stored separately from document content.
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_id", help="lowercase slug, e.g. starfall")
    parser.add_argument("--name", required=True, help="Human-readable project name")
    parser.add_argument("--output", required=True, help="Output directory for the new project")
    parser.add_argument("--editor-repository", help="Optional Aeo DesignFlow Git remote; adds editor/ as a submodule")
    args = parser.parse_args()

    slug = args.project_id.strip().lower()
    name = args.name.strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        parser.error("project_id must contain lowercase latin letters, digits and hyphens")
    if not name:
        parser.error("--name cannot be empty")

    output = Path(args.output).expanduser().resolve()
    if output.exists():
        parser.error(f"Output already exists: {output}")
    if output == EDITOR_ROOT or EDITOR_ROOT in output.parents:
        parser.error("Output must be outside the Aeo DesignFlow checkout")

    output.mkdir(parents=True)
    (output / "data" / "source").mkdir(parents=True)
    (output / "data" / "res").mkdir(parents=True)
    (output / "data" / "reviews").mkdir(parents=True)
    (output / "data" / "translation" / "cache").mkdir(parents=True)
    for template_name in (".gitignore", "Start_DesignDocs.bat", "designdocs.config.example.json", "index.html"):
        shutil.copy2(TEMPLATE_ROOT / template_name, output / template_name)
    if args.editor_repository:
        git_init = subprocess.run(["git", "init"], cwd=output, check=False)
        if git_init.returncode:
            return git_init.returncode
        add_submodule = subprocess.run(
            ["git", "submodule", "add", args.editor_repository, "editor"],
            cwd=output, check=False,
        )
        if add_submodule.returncode:
            return add_submodule.returncode
    else:
        shutil.copytree(EDITOR_ROOT, output / "editor", ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".pytest_cache"))

    project = {
        "projectId": slug,
        "projectName": name,
        "sourceLanguage": "en",
        "releaseVersion": RELEASE_VERSION,
        "solutionVersion": SOLUTION_VERSION,
        "editorVersion": EDITOR_VERSION,
        "documentVersion": DOCUMENT_VERSION,
        "releaseDocumentIds": ["gdd", "tdd"],
        "documents": [
            {
                "id": "gdd", "title": "Game Design Document (GDD)", "navLabel": "GDD",
                "source": "source/GDD.md", "output": "GDD.html", "version": DOCUMENT_VERSION,
                "requiresMathML": False, "navGroup": "GDD", "navOrder": 10, "parentId": None,
            },
            {
                "id": "tdd", "title": "Technical Design Document (TDD)", "navLabel": "TDD",
                "source": "source/TDD.md", "output": "TDD.html", "version": DOCUMENT_VERSION,
                "requiresMathML": False, "navGroup": "TDD", "navOrder": 20, "parentId": None,
            },
        ],
        "targetLanguages": ["uk", "ru", "de", "fr", "es", "pl", "it", "pt", "ja", "zh"],
        "defaultTargetLanguage": "uk",
        "translationSettings": {"promptVersion": "3", "cacheSchemaVersion": 1, "cacheCapacity": 50000},
        "sectionRelations": [
            {
                "from": {"documentId": "gdd", "title": "Game Design Document (GDD)"},
                "to": {"documentId": "tdd", "title": "Technical Design Document (TDD)"},
            }
        ],
    }
    (output / "data" / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "data" / "source" / "GDD.md").write_text(
        starter_document("Game Design Document (GDD)", "Describe the game concept, rules, systems, and player experience."),
        encoding="utf-8",
    )
    (output / "data" / "source" / "TDD.md").write_text(
        starter_document("Technical Design Document (TDD)", "Describe the technical architecture, data, network protocols, and implementation."),
        encoding="utf-8",
    )
    shutil.copy2(EDITOR_ROOT / "AGENTS_TEMPLATE.md", output / "AGENTS.md")
    review_root = output / "data" / "reviews"
    for document_id in ("GDD", "TDD"):
        for record_type in ("cards", "messages", "changes"):
            (review_root / document_id / record_type).mkdir(parents=True, exist_ok=True)
    (review_root / "GDD.reading" / "events").mkdir(parents=True, exist_ok=True)
    (review_root / "README.md").write_text(
        "# Append-only review state\n\n"
        "Current discussion state is materialized from immutable records: `GDD/cards`, "
        "`GDD/messages`, `GDD/changes` and the corresponding `TDD` directories. "
        "GDD reading progress is stored in `GDD.reading/events`. "
        "`retired_questions.json` is the permanent registry of removed issue IDs; "
        "never reuse those IDs or reference them from current documents. "
        "Do not create monolithic GDD/TDD snapshots or timestamped copies.\n",
        encoding="utf-8",
    )
    (output / "data" / "translation" / "cache" / "README.md").write_text(
        "# Local translation cache\n\nTranslation records and per-revision snapshots are stored in `.local/translation/cache.sqlite3`, which is ignored by Git. The database uses source/context hashes so unchanged paragraphs are reused across Git revisions. This directory documents the storage contract; do not commit translation records or exports.\n",
        encoding="utf-8",
    )
    retired_registry = {
        "format": "klawing-retired-questions",
        "schemaVersion": 1,
        "projectId": slug,
        "questions": [],
    }
    (output / "data" / "reviews" / "retired_questions.json").write_text(
        json.dumps(retired_registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    generic_config = json.loads((TEMPLATE_ROOT / "designdocs.config.example.json").read_text(encoding="utf-8"))
    (output / "designdocs.config.json").write_text(json.dumps(generic_config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "README.md").write_text(
        f"""# {name} — Design Documentation

This repository contains the canonical design documents for {name}. The reusable editor is [Aeo DesignFlow](editor/README.md).

Start with the project rules in [AGENTS.md](AGENTS.md), then use the [daily guide](editor/docs/USAGE.md). For machine setup, see [the installation guide](editor/docs/LLAMA_CPP_SETUP.md). The current release notes are in [changelog/README.md](changelog/README.md).

Canonical Markdown lives in `data/source/`; generated HTML is disposable. GDD and TDD are maintained as one revision.
""",
        encoding="utf-8",
    )
    (output / "changelog").mkdir(parents=True, exist_ok=True)
    (output / "changelog" / "README.md").write_text(
        f"# Release history\n\n- [{RELEASE_VERSION}]({RELEASE_VERSION}.md)\n",
        encoding="utf-8",
    )
    (output / "changelog" / f"{RELEASE_VERSION}.md").write_text(
        f"# DesignDocs {RELEASE_VERSION}\n\nCreated project `{slug}` with Aeo DesignFlow editor version {EDITOR_VERSION}.\n",
        encoding="utf-8",
    )

    for command in (
        [sys.executable, str(output / "editor" / "tools" / "build_docs.py"), "--project-root", str(output)],
        [sys.executable, str(output / "editor" / "tools" / "validate_design_docs.py"), "--project-root", str(output)],
    ):
        result = subprocess.run(command, cwd=output, check=False)
        if result.returncode:
            return result.returncode

    mode = "Git submodule" if args.editor_repository else "local editor copy"
    print(f"Created documentation project for Aeo DesignFlow ({mode}): {output}")
    if not args.editor_repository:
        print("No editor remote is configured; use --editor-repository <git-url> after publishing Aeo DesignFlow to create future projects with a submodule.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
