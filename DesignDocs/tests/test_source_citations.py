from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TDD_SOURCE = ROOT / "data" / "source" / "TDD.md"


def test_every_in_text_source_reference_links_to_its_source_entry():
    source = TDD_SOURCE.read_text(encoding="utf-8")
    body, source_section = source.split("# Официальные материалы для реализации", 1)
    entries = {
        match.group(1): match.group(2).replace(r"\_", "_")
        for match in re.finditer(r"^\[(S\d+)\]\s+.*?\s+`?(https?://[^`\s]+)`?$", source_section, re.MULTILINE)
    }
    citations = re.findall(r"\[(S\d+)\]\((https?://[^)]+)\)", body)
    plain = re.findall(r"\[(S\d+)\](?!\()", body)
    assert not plain, f"Unlinked source citations: {sorted(set(plain))}"
    assert citations, "No linked source citations found."
    for source_id, url in citations:
        assert source_id in entries, f"Citation {source_id} has no source entry."
        assert url == entries[source_id], f"Citation {source_id} points to a different URL."
