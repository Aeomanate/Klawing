"""Tests for the reusable project starter contract."""

import json
import re
import subprocess
import sys
from pathlib import Path

from create_project import EDITOR_VERSION, RELEASE_VERSION, SOLUTION_VERSION, starter_document

EDITOR_ROOT = Path(__file__).resolve().parents[1]


def test_starter_document_has_populated_section_structure() -> None:
    document = starter_document("Game Design Document", "Describe the game.")
    headings = list(re.finditer(r"(?m)^#{2,6}\s+.+$", document))
    sections = [
        document[heading.end():headings[index + 1].start() if index + 1 < len(headings) else len(document)].strip()
        for index, heading in enumerate(headings)
    ]

    assert document.lstrip().startswith("# ")
    assert len(headings) >= 3
    assert all(sections)


def test_create_project_defaults_to_english(tmp_path: Path) -> None:
    output = tmp_path / "sample-project"
    subprocess.run(
        [
            sys.executable,
            str(EDITOR_ROOT / "tools" / "create_project.py"),
            "sample-project",
            "--name",
            "Sample Project",
            "--output",
            str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    project = json.loads((output / "data" / "project.json").read_text(encoding="utf-8"))
    assert project["sourceLanguage"] == "en"
    assert project["targetLanguages"][0:2] == ["uk", "ru"]
    assert project["defaultTargetLanguage"] == "uk"
    assert project["solutionVersion"] == SOLUTION_VERSION
    assert project["editorVersion"] == EDITOR_VERSION
    assert project["releaseVersion"] == RELEASE_VERSION
    assert project["releaseVersion"] == (
        f"{project['solutionVersion']}.{project['editorVersion']}.{project['documentVersion'].split('.')[-1]}"
    )
    assert (output / "changelog" / f"{RELEASE_VERSION}.md").is_file()
    retired = json.loads((output / "data" / "reviews" / "retired_questions.json").read_text(encoding="utf-8"))
    assert retired["format"] == "klawing-retired-questions"
    assert retired["projectId"] == "sample-project"
    assert retired["questions"] == []
    review_root = output / "data" / "reviews"
    for document_id in ("GDD", "TDD"):
        for record_type in ("cards", "messages", "changes"):
            assert (review_root / document_id / record_type).is_dir()
        assert not (review_root / f"{document_id}.json").exists()
    assert (review_root / "GDD.reading" / "events").is_dir()
    assert not (review_root / "GDD.reading.json").exists()
    assert project["solutionVersion"] == "2"
    assert isinstance(project["editorVersion"], int)
    generated_source = (output / "data" / "source" / "GDD.md").read_text(encoding="utf-8")
    assert generated_source.lstrip().startswith("# ")
