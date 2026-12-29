"""Reproducibility and reference checks for editable JSON diagram scenes."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_json_scene_has_a_reproducible_referenced_output():
    scene_paths = sorted((ROOT / "data" / "res" / "diagrams").rglob("*.json"))
    assert scene_paths
    sources = [
        (ROOT / "data" / "source" / name).read_text(encoding="utf-8")
        for name in ("GDD.md", "TDD.md")
    ]
    references = {
        match.group(1)
        for source in sources
        for match in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", source)
    }

    for scene_path in scene_paths:
        scene = json.loads(scene_path.read_text(encoding="utf-8"))
        assert isinstance(scene.get("shapes"), list)
        output = scene.get("output")
        assert isinstance(output, str) and output.startswith("data/res/media/")
        assert (ROOT / output).is_file()
        relative = "../" + output.removeprefix("data/")
        assert relative in references, f"Generated scene output is not referenced: {output}"

    result = subprocess.run(
        [sys.executable, str(ROOT / "editor" / "tools" / "generate_diagrams.py"), "--check"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
