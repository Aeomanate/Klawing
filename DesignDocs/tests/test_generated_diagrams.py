"""Reproducibility and source-coverage checks for code-generated schematics."""
from __future__ import annotations

import json
import math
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


def test_all_in_desaturation_diagram_uses_area_proportional_reserve():
    scene_path = ROOT / "data" / "res" / "diagrams" / "gdd" / "two-costs-in-one-all-in-turn.json"
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    circles = [shape for shape in scene["shapes"] if shape["type"] == "circle"]
    full = next(shape for shape in circles if shape["x"] == 360 and shape["fill"] == "teal")
    remaining = next(shape for shape in circles if shape["x"] == 840 and shape["fill"] == "teal")
    assert abs((remaining["r"] / full["r"]) ** 2 - 0.6) < 0.002
    sectors = [shape for shape in scene["shapes"] if shape["type"] == "path"]
    assert len(sectors) == 2
    assert "30% COLOURED + 30% DESATURATED" in [shape["text"] for shape in scene["shapes"] if shape["type"] == "text"]
    assert "leaving 40% empty" in scene["description"]
    svg = (ROOT / scene["output"]).read_text(encoding="utf-8")
    assert 'r="96.8"' in svg and 'r="125"' in svg
    assert "HALF OF REMAINING LIQUID IS DESATURATED" in svg


def test_four_layer_contamination_diagram_matches_opacity_weighted_shares():
    scene_path = ROOT / "data" / "res" / "diagrams" / "gdd" / "own-and-enemy-paint-across-four-layers.json"
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    circles = [shape for shape in scene["shapes"] if shape["type"] == "circle"]
    outer = next(shape for shape in circles if shape["x"] == 450 and shape["y"] == 205 and shape["fill"] == "teal")
    enemy = next(shape for shape in circles if shape["x"] == 450 and shape["y"] == 205 and shape["fill"] == "pink")
    k = math.log(100)
    low, high = 0.0, 1.0
    for _ in range(80):
        q = (low + high) / 2
        weighted_share = (1 - (1 + k * q) * math.exp(-k * q)) / (1 - (1 + k) * math.exp(-k))
        if weighted_share < 0.4:
            low = q
        else:
            high = q
    expected_radius = outer["r"] * ((low + high) / 2)
    actual_q = enemy["r"] / outer["r"]
    actual_weighted_share = (1 - (1 + k * actual_q) * math.exp(-k * actual_q)) / (1 - (1 + k) * math.exp(-k))
    geometric_layer_share = actual_q ** 2 * 100
    assert abs(enemy["r"] - expected_radius) < 0.001
    assert abs(actual_weighted_share - 0.4) < 1e-8
    assert abs(geometric_layer_share - 8.1221) < 0.01
    assert "40% of the first layer's opacity-weighted contribution" in scene["description"]
    assert "8.12% of that layer's geometric area" in scene["description"]
    svg = (ROOT / scene["output"]).read_text(encoding="utf-8")
    assert f'r="{enemy["r"]}"' in svg
    assert "10% CONTAMINATION" in svg and "50% CONTAMINATION" in svg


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
    rects = [shape for shape in scene["shapes"] if shape["type"] == "rect"]
    def bar_width(x, y, fill):
        return next(shape["w"] for shape in rects
                    if shape["x"] == x and shape["y"] == y and shape["fill"] == fill)
    assert bar_width(95, 220, "teal") / 240 == 0.35
    assert bar_width(95, 295, "pink") / 240 == 0.40
    assert bar_width(865, 220, "teal") / 240 == 0.40
    assert bar_width(865, 295, "pink") / 240 == 0.35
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

def test_aiming_schematics_show_distinct_target_and_control_mechanics():
    diagrams = ROOT / "data" / "res" / "diagrams" / "gdd"
    axis_path = diagrams / "standard-shot-target-defines-axis.json"
    controls_path = diagrams / "shot-control-color-and-force-indicator.json"
    axis = json.loads(axis_path.read_text(encoding="utf-8"))
    controls = json.loads(controls_path.read_text(encoding="utf-8"))
    assert axis != controls, "Different GDD figures must not reuse the same generic scene"

    axis_shapes = axis["shapes"]
    axis_labels = {shape["text"] for shape in axis_shapes if shape["type"] == "text"}
    assert {"CANVAS", "CHARACTER", "SELECTED TARGET", "AIM AXIS", "PULL BACK TO SET STRENGTH"} <= axis_labels
    assert any(shape["type"] == "rect" and shape["x"] == 770 and shape["w"] == 350 for shape in axis_shapes)
    assert any(shape["type"] == "arrow" and shape["stroke"] == "teal" for shape in axis_shapes)
    assert any(shape["type"] == "arrow" and shape["stroke"] == "orange" and shape.get("dash") for shape in axis_shapes)

    control_shapes = controls["shapes"]
    control_labels = {shape["text"] for shape in control_shapes if shape["type"] == "text"}
    assert {"+", "-", "PAINT AMOUNT", "SHOT STRENGTH", "LOW", "MID", "HIGH"} <= control_labels
    assert sum(shape["type"] == "path" for shape in control_shapes) == 2
    assert any(shape["type"] == "line" and shape["stroke"] == "green" for shape in control_shapes)
    assert any(shape["type"] == "line" and shape["stroke"] == "orange" for shape in control_shapes)
    assert any(shape["type"] == "arrow" and shape["stroke"] == "red" for shape in control_shapes)

    axis_svg = (ROOT / axis["output"]).read_text(encoding="utf-8")
    controls_svg = (ROOT / controls["output"]).read_text(encoding="utf-8")
    assert "SELECTED TARGET" in axis_svg and "PULL BACK TO SET STRENGTH" in axis_svg
    assert "PAINT AMOUNT" in controls_svg and "SHOT STRENGTH" in controls_svg


def test_flight_and_area_diagrams_match_their_documented_mechanics():
    diagrams = ROOT / "data" / "res" / "diagrams"
    trail = json.loads((diagrams / "gdd" / "stronger-shot-redistributes-paint-into-trail.json").read_text(encoding="utf-8"))
    trail_shapes = trail["shapes"]
    trail_labels = {s["text"] for s in trail_shapes if s["type"] == "text"}
    assert {"LOW FORCE", "HIGH FORCE", "COMPACT / DENSE", "WIDE / LESS OPAQUE"} <= trail_labels
    drops = [s for s in trail_shapes if s["type"] == "circle" and s["r"] == 7]
    assert len(drops) == 8, "The configured droplet count stays the same at both force levels"
    assert sum(s["y"] < 250 for s in drops) == sum(s["y"] > 250 for s in drops) == 4

    lifecycle = json.loads((diagrams / "tdd" / "accepted-shot-lifecycle.json").read_text(encoding="utf-8"))
    lifecycle_labels = {s["text"] for s in lifecycle["shapes"] if s["type"] == "text"}
    assert {"SHOT ACCEPTED", "SIMULATION", "RESULT", "PLAYBACK", "PRESENTATION END"} <= lifecycle_labels
    assert "CANCELLED" not in lifecycle_labels

    area = json.loads((diagrams / "tdd" / "paint-area-model.json").read_text(encoding="utf-8"))
    area_labels = {s["text"] for s in area["shapes"] if s["type"] == "text"}
    assert {"INPUT MASKS", "UNION MASK", "INTERSECTION MASK"} <= area_labels
    assert sum(s["type"] == "path" for s in area["shapes"]) == 3
    assert "PaintBlendMode" in area["description"]

def test_spin_direction_figure_maps_each_offset_to_one_outcome():
    scene_path = ROOT / "data" / "res" / "diagrams" / "gdd" / "upper-and-lower-offsets-set-opposite-spin.json"
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    labels = {shape["text"] for shape in scene["shapes"] if shape["type"] == "text"}
    assert {"OFFSET ABOVE AXIS", "COUNTERCLOCKWISE", "ZERO OFFSET", "NO SPIN", "OFFSET BELOW AXIS", "CLOCKWISE"} <= labels
    arrows = [shape for shape in scene["shapes"] if shape["type"] == "arrow"]
    assert len(arrows) == 3
    assert all(shape["y1"] == shape["y2"] for shape in arrows)
    assert [shape["y1"] for shape in arrows] == sorted(shape["y1"] for shape in arrows)
