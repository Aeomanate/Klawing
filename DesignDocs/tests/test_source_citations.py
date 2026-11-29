from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TDD_SOURCE = ROOT / "data" / "source" / "TDD.md"


def test_every_in_text_source_reference_links_to_its_source_entry():
    source = TDD_SOURCE.read_text(encoding="utf-8")
    body, source_section = source.split("# Официальные материалы для реализации", 1)
    entries = {}
    for line in source_section.splitlines():
        linked = re.match(r"^\[(S\d+)\]\((https?://[^)]+)\)", line)
        plain = re.match(r"^\[(S\d+)\]\s+.*?\s+`?(https?://[^`\s]+)`?$", line)
        match = linked or plain
        if match:
            entries[match.group(1)] = match.group(2).replace(r"\_", "_")
    citations = re.findall(r"\[(S\d+)\]\((https?://[^)]+)\)", body)
    plain = re.findall(r"\[(S\d+)\](?!\()", body)
    assert not plain, f"Unlinked source citations: {sorted(set(plain))}"
    assert citations, "No linked source citations found."
    required_sources = {f"S{number}" for number in range(1, 35)}
    assert required_sources.issubset(entries), f"Missing technical source entries: {sorted(required_sources - entries.keys())}"
    for source_id in required_sources:
        matching_lines = [line for line in source_section.splitlines() if line.startswith(f"[{source_id}]")]
        assert len(matching_lines) == 1, f"Source {source_id} must have exactly one bibliography entry."
        assert re.match(rf"^\[{source_id}\]\(https?://[^)]+\)", matching_lines[0]), f"Source {source_id} bibliography entry must be clickable."
    for source_id, url in citations:
        assert source_id in entries, f"Citation {source_id} has no source entry."
        assert url == entries[source_id], f"Citation {source_id} points to a different URL."
