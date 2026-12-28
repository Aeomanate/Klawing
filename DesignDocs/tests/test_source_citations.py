from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TDD_SOURCE = ROOT / "data" / "source" / "TDD.md"
ENTRY_START = re.compile(r"^\[(S\d+)\]")
LINKED_ENTRY = re.compile(r"^\[(S\d+)\]\((https?://[^)]+)\)")
CITATION = re.compile(r"\[(S\d+)\]\((https?://[^)]+)\)")


def test_every_citation_resolves_to_one_clickable_bibliography_entry():
    lines = TDD_SOURCE.read_text(encoding="utf-8").splitlines()
    entries = {}
    body_lines = []

    for line in lines:
        if ENTRY_START.match(line):
            match = LINKED_ENTRY.match(line)
            assert match, f"Bibliography entry is not a clickable source link: {line}"
            source_id, url = match.groups()
            assert source_id not in entries, f"Duplicate bibliography entry: {source_id}"
            entries[source_id] = url.replace(r"\_", "_")
        else:
            body_lines.append(line)

    body = "\n".join(body_lines)
    plain = re.findall(r"\[(S\d+)\](?!\()", body)
    assert not plain, f"Unlinked source citations: {sorted(set(plain))}"

    for source_id, url in CITATION.findall(body):
        assert source_id in entries, f"Citation {source_id} has no bibliography entry."
        assert url.replace(r"\_", "_") == entries[source_id], (
            f"Citation {source_id} points to a different URL."
        )
