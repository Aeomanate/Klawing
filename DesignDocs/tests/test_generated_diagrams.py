"""Reproducibility and source-coverage checks for code-generated schematics."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_scene_has_a_generated_svg_and_is_reproducible():
    scenes = sorted((ROOT / "data" / "res" / "diagrams").rglob("*.json"))
    assert scenes, "At least one diagram scene should be registered"
    for scene_path in scenes:
        assert scene_path.stem.isascii(), f"Diagram scene filename must be English: {scene_path.name}"
        scene = json.loads(scene_path.read_text(encoding="utf-8"))
        output_relative = Path(scene["output"])
        assert output_relative.name.isascii(), f"Generated diagram filename must be English: {output_relative.name}"
        output = ROOT / output_relative
        assert output.is_file(), f"Missing generated output for {scene_path.name}"
        svg = output.read_text(encoding="utf-8")
        assert "<svg " in svg and "<title" in svg and "<desc" in svg
        if any(shape.get("shaderSweep") for shape in scene["shapes"]):
            assert 'class="shader-sweep"' in svg and "prefers-reduced-motion" in svg
        assert re.search(r"<text\b", svg), f"Diagram has no readable English labels: {scene_path.name}"
        for shape in scene["shapes"]:
            if shape["type"] == "text":
                assert shape["text"].isascii(), f"Non-English/non-ASCII diagram label: {scene_path.name}: {shape['text']}"
    result = subprocess.run(
        [sys.executable, str(ROOT / "editor" / "tools" / "generate_diagrams.py"), "--check"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_capture_band_numeric_example_matches_labeled_percentages():
    scene_path = ROOT / "data" / "res" / "diagrams" / "gdd" / "capture-band-numeric-example.json"
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    rects = [shape for shape in scene["shapes"] if shape["type"] == "rect"]
    base = next(shape for shape in rects if shape["x"] == 80 and shape["w"] == 1040)
    left = next(shape for shape in rects if shape["fill"] == "teal")
    right = next(shape for shape in rects if shape["fill"] == "pink")
    assert abs(left["w"] / base["w"] * 100 - 10) < 0.01
    assert abs(right["w"] / base["w"] * 100 - 8) < 0.01
    assert abs((base["w"] - left["w"] - right["w"]) / base["w"] * 100 - 82) < 0.01
    labels = [shape["text"] for shape in scene["shapes"] if shape["type"] == "text"]
    assert "FULL ROW = 100%" in labels
    assert "NEUTRAL 82%" in labels and "RIGHT 8%" in labels
    svg = (ROOT / scene["output"]).read_text(encoding="utf-8")
    assert 'x="1036.8" y="160" width="83.2"' in svg
    assert "FULL ROW = 100%" in svg


def test_canvas_pixel_diagram_explains_unowned_state_and_locking():
    scene_path = ROOT / "data" / "res" / "diagrams" / "gdd" / "paint-accumulation-anchoring-and-tie-pixel-handling.json"
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    labels = [shape["text"] for shape in scene["shapes"] if shape["type"] == "text"]
    assert labels.count("Unowned for score") == 2
    assert "After repeated A steps" in labels
    assert "A reaches 100% first -> owner A; B is blocked" in labels
    assert "repeated steps can make the first colour reach 100%" in scene["description"]
    svg = (ROOT / scene["output"]).read_text(encoding="utf-8")
    assert svg.count("Unowned for score") == 2
    assert "After repeated A steps" in svg
    assert "A reaches 100% first -&gt; owner A; B is blocked" in svg


def test_all_generated_schematics_are_referenced_by_canonical_documents():
    sources = "\n".join((ROOT / "data" / "source" / name).read_text(encoding="utf-8") for name in ("GDD.md", "TDD.md"))
    for scene_path in (ROOT / "data" / "res" / "diagrams").rglob("*.json"):
        output = json.loads(scene_path.read_text(encoding="utf-8"))["output"]
        relative = "../" + output.removeprefix("data/")
        assert relative in sources, f"Generated diagram is not referenced: {relative}"
