"""Parser behavior and static SVG asset integrity for state diagrams."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
STATE_DIR = ROOT / "data" / "res" / "diagrams" / "state"
sys.path.insert(0, str(ROOT / "editor" / "tools"))
from render_state_diagrams import parse_state_diagram  # noqa: E402

IMAGE_REFERENCE = re.compile(r"!\[[^\]]*\]\(([^)\s]+\.svg)(?:\s+[^)]*)?\)")


def test_state_source_parser_preserves_transitions_and_terminal_states():
    source = """stateDiagram-v2
    [*] --> Ready
    Ready --> Running: start action
    Running --> [*]: finish action
    """
    states, edges = parse_state_diagram(source)

    assert states == {"__start_0", "Ready", "Running", "__end_0"}
    assert edges == [
        ("__start_0", "Ready", ""),
        ("Ready", "Running", "start action"),
        ("Running", "__end_0", "finish action"),
    ]


def test_committed_state_sources_are_parseable():
    sources = sorted(STATE_DIR.glob("*.mmd"))
    assert sources
    for source in sources:
        states, edges = parse_state_diagram(source.read_text(encoding="utf-8"))
        assert len(states) >= 2
        assert edges
        assert all(start in states and end in states for start, end, _ in edges)


def test_referenced_svg_assets_are_well_formed_xml():
    references = set()
    for document in (ROOT / "data" / "source" / "GDD.md", ROOT / "data" / "source" / "TDD.md"):
        source = document.read_text(encoding="utf-8")
        references.update((document.parent, match.group(1)) for match in IMAGE_REFERENCE.finditer(source))

    assert references
    for source_directory, reference in references:
        asset = (source_directory / reference).resolve()
        assert asset.is_file(), f"Referenced SVG asset is missing: {reference}"
        root = ElementTree.parse(asset).getroot()
        assert root.tag.endswith("svg")
        assert root.get("viewBox")
