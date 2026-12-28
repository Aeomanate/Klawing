"""Structural checks for pre-rendered state-diagram assets."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
STATE_DIR = ROOT / "data" / "res" / "diagrams" / "state"


def test_each_state_source_has_a_valid_static_svg():
    sources = sorted(STATE_DIR.glob("*.mmd"))
    assert len(sources) == 4
    for source in sources:
        name = source.stem
        if name.startswith("gdd-"):
            output = ROOT / "data" / "res" / "media" / "gdd" / (name.removeprefix("gdd-").replace("-state", "") + "-state.svg")
        else:
            output = ROOT / "data" / "res" / "media" / "tdd" / (name.removeprefix("tdd-").replace("-state", "") + "-state.svg")
        assert output.is_file()
        root = ElementTree.parse(output).getroot()
        assert root.tag.endswith("svg")
        assert root.get("viewBox")
        assert root.findall(".//{http://www.w3.org/2000/svg}text")
        assert source.read_text(encoding="utf-8").isascii()
    result = subprocess.run(
        [sys.executable, str(ROOT / "editor" / "tools" / "render_state_diagrams.py"), "--check"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
