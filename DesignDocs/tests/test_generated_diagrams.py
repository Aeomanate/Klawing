"""Geometry and reproducibility checks for editable diagram scenes."""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


def scene(path: str):
    return json.loads((ROOT / "data" / "res" / "diagrams" / path).read_text(encoding="utf-8"))


def test_every_scene_has_a_valid_reproducible_svg():
    scenes = sorted((ROOT / "data" / "res" / "diagrams").rglob("*.json"))
    assert scenes
    for scene_path in scenes:
        item = json.loads(scene_path.read_text(encoding="utf-8"))
        output = ROOT / item["output"]
        assert output.is_file()
        root = ElementTree.parse(output).getroot()
        assert root.tag.endswith("svg")
        assert root.get("viewBox")
        assert root.findall(".//{http://www.w3.org/2000/svg}text")
        assert scene_path.stem.isascii() and Path(item["output"]).name.isascii()
        assert all(shape.get("text", "").isascii() for shape in item["shapes"] if shape["type"] == "text")
    result = subprocess.run(
        [sys.executable, str(ROOT / "editor" / "tools" / "generate_diagrams.py"), "--check"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_all_in_reserve_geometry_matches_area_proportional_desaturation():
    item = scene("gdd/two-costs-in-one-all-in-turn.json")
    circles = [shape for shape in item["shapes"] if shape["type"] == "circle"]
    full = next(shape for shape in circles if shape["x"] == 360 and shape["fill"] == "teal")
    remaining = next(shape for shape in circles if shape["x"] == 840 and shape["fill"] == "teal")
    assert abs((remaining["r"] / full["r"]) ** 2 - 0.6) < 0.002
    assert sum(shape["type"] == "path" for shape in item["shapes"]) == 2


def test_four_layer_contamination_geometry_matches_opacity_weighted_shares():
    item = scene("gdd/own-and-enemy-paint-across-four-layers.json")
    circles = [shape for shape in item["shapes"] if shape["type"] == "circle"]
    outer = next(shape for shape in circles if shape["x"] == 450 and shape["y"] == 205 and shape["fill"] == "teal")
    enemy = next(shape for shape in circles if shape["x"] == 450 and shape["y"] == 205 and shape["fill"] == "pink")
    k = math.log(100)
    low, high = 0.0, 1.0
    for _ in range(80):
        q = (low + high) / 2
        share = (1 - (1 + k * q) * math.exp(-k * q)) / (1 - (1 + k) * math.exp(-k))
        if share < 0.4:
            low = q
        else:
            high = q
    expected = outer["r"] * ((low + high) / 2)
    actual_q = enemy["r"] / outer["r"]
    actual_share = (1 - (1 + k * actual_q) * math.exp(-k * actual_q)) / (1 - (1 + k) * math.exp(-k))
    assert abs(enemy["r"] - expected) < 0.001
    assert abs(actual_share - 0.4) < 1e-8
    assert abs(actual_q ** 2 * 100 - 8.1221) < 0.01


def test_capture_band_geometry_conserves_the_full_row():
    item = scene("gdd/capture-band-numeric-example.json")
    rects = [shape for shape in item["shapes"] if shape["type"] == "rect"]
    base = next(shape for shape in rects if shape["x"] == 80 and shape["w"] == 1040)
    left = next(shape for shape in rects if shape["fill"] == "teal")
    right = next(shape for shape in rects if shape["fill"] == "pink")
    left_share = left["w"] / base["w"]
    right_share = right["w"] / base["w"]
    neutral_share = 1 - left_share - right_share
    assert abs(left_share - 0.10) < 0.0001
    assert abs(right_share - 0.08) < 0.0001
    assert abs(neutral_share - 0.82) < 0.0001


def test_canvas_pixel_ownership_bars_preserve_independent_opacity():
    item = scene("gdd/paint-accumulation-anchoring-and-tie-pixel-handling.json")
    rects = [shape for shape in item["shapes"] if shape["type"] == "rect"]
    def bar_width(x, y, fill):
        return next(shape["w"] for shape in rects if shape["x"] == x and shape["y"] == y and shape["fill"] == fill)
    assert abs(bar_width(95, 220, "teal") / 240 - 0.35) < 0.0001
    assert abs(bar_width(95, 295, "pink") / 240 - 0.40) < 0.0001
    assert abs(bar_width(865, 220, "teal") / 240 - 0.40) < 0.0001
    assert abs(bar_width(865, 295, "pink") / 240 - 0.35) < 0.0001


def test_aiming_schematics_use_distinct_geometries():
    axis = scene("gdd/standard-shot-target-defines-axis.json")
    controls = scene("gdd/shot-control-color-and-force-indicator.json")
    assert axis != controls
    axis_shapes = axis["shapes"]
    assert any(shape["type"] == "rect" and shape["x"] == 770 and shape["w"] == 350 for shape in axis_shapes)
    assert any(shape["type"] == "arrow" and shape["stroke"] == "teal" for shape in axis_shapes)
    assert any(shape["type"] == "arrow" and shape["stroke"] == "orange" and shape.get("dash") for shape in axis_shapes)
    control_shapes = controls["shapes"]
    assert sum(shape["type"] == "path" for shape in control_shapes) == 2
    assert any(shape["type"] == "line" and shape["stroke"] == "green" for shape in control_shapes)
    assert any(shape["type"] == "line" and shape["stroke"] == "orange" for shape in control_shapes)
    assert any(shape["type"] == "arrow" and shape["stroke"] == "red" for shape in control_shapes)


def test_flight_and_area_scene_geometry():
    trail = scene("gdd/stronger-shot-redistributes-paint-into-trail.json")
    drops = [shape for shape in trail["shapes"] if shape["type"] == "circle" and shape["r"] == 7]
    assert len(drops) == 8
    assert sum(shape["y"] < 250 for shape in drops) == 4
    assert sum(shape["y"] > 250 for shape in drops) == 4
    area = scene("tdd/paint-area-model.json")
    assert sum(shape["type"] == "path" for shape in area["shapes"]) == 3


def test_spin_direction_scene_uses_three_ordered_direction_vectors():
    item = scene("gdd/upper-and-lower-offsets-set-opposite-spin.json")
    arrows = [shape for shape in item["shapes"] if shape["type"] == "arrow"]
    assert len(arrows) == 3
    assert all(shape["y1"] == shape["y2"] for shape in arrows)
    assert [shape["y1"] for shape in arrows] == sorted(shape["y1"] for shape in arrows)


def test_all_generated_schematics_are_referenced_by_canonical_documents():
    sources = [(ROOT / "data" / "source" / name).read_text(encoding="utf-8") for name in ("GDD.md", "TDD.md")]
    references = {match.group(1) for source in sources for match in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", source)}
    for scene_path in (ROOT / "data" / "res" / "diagrams").rglob("*.json"):
        output = json.loads(scene_path.read_text(encoding="utf-8"))["output"]
        relative = "../" + output.removeprefix("data/")
        assert relative in references
