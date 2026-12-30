"""Reproducibility and numeric geometry checks for editable JSON scenes."""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENES = ROOT / "data" / "res" / "diagrams"


def load_scene(name: str) -> dict:
    return json.loads((SCENES / "gdd" / name).read_text(encoding="utf-8"))


def group_circles_by_center(scene: dict) -> list[list[dict]]:
    groups: dict[tuple[float, float], list[dict]] = defaultdict(list)
    for shape in scene["shapes"]:
        if shape.get("type") == "circle":
            groups[(shape["x"], shape["y"])].append(shape)
    return list(groups.values())


def test_every_json_scene_has_a_reproducible_referenced_output():
    scene_paths = sorted(SCENES.rglob("*.json"))
    assert scene_paths
    sources = [
        (ROOT / "data" / "source" / name).read_text(encoding="utf-8")
        for name in ("GDD.md", "TDD.md")
    ]
    references = {
        match.group(1)
        for source in sources
        for match in re.finditer(r"!\[[^\]]*\]\(([^)\s]+\.svg)(?:\s+[^)]*)?\)", source)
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


def test_all_in_remaining_reserve_preserves_sixty_percent_area():
    scene = load_scene("two-costs-in-one-all-in-turn.json")
    pairs = [
        group for group in group_circles_by_center(scene)
        if len(group) == 2 and not math.isclose(group[0]["r"], group[1]["r"])
    ]
    assert len(pairs) == 1
    inner, outer = sorted(pairs[0], key=lambda shape: shape["r"])
    assert math.isclose((inner["r"] / outer["r"]) ** 2, 0.60, abs_tol=0.002)


def test_four_layer_mask_matches_opacity_weighted_and_geometric_shares():
    scene = load_scene("own-and-enemy-paint-across-four-layers.json")
    pairs = [
        group for group in group_circles_by_center(scene)
        if len(group) == 2 and not math.isclose(group[0]["r"], group[1]["r"])
    ]
    assert len(pairs) == 1
    inner, outer = sorted(pairs[0], key=lambda shape: shape["r"])
    q = inner["r"] / outer["r"]
    absorption = math.log(100)
    numerator = 1 - (1 + absorption * q) * math.exp(-absorption * q)
    denominator = 1 - (1 + absorption) * math.exp(-absorption)
    assert math.isclose(numerator / denominator, 0.40, abs_tol=1e-8)
    assert math.isclose(q ** 2, 0.0812, abs_tol=0.0001)


def test_capture_band_geometry_partitions_ten_eight_and_eighty_two_percent():
    scene = load_scene("capture-band-numeric-example.json")
    rects = [shape for shape in scene["shapes"] if shape.get("type") == "rect"]
    base = max(rects, key=lambda shape: shape["w"] * shape["h"])
    overlays = [
        shape for shape in rects if shape is not base
        and math.isclose(shape["y"], base["y"])
        and math.isclose(shape["h"], base["h"])
    ]
    left = next(shape for shape in overlays if math.isclose(shape["x"], base["x"]))
    right = next(shape for shape in overlays if math.isclose(
        shape["x"] + shape["w"], base["x"] + base["w"]
    ))
    left_share = left["w"] / base["w"]
    right_share = right["w"] / base["w"]
    assert math.isclose(left_share, 0.10, abs_tol=1e-9)
    assert math.isclose(right_share, 0.08, abs_tol=1e-9)
    assert math.isclose(1 - left_share - right_share, 0.82, abs_tol=1e-9)


def test_paint_accumulation_transfers_five_points_without_changing_total():
    scene = load_scene("paint-accumulation-anchoring-and-tie-pixel-handling.json")
    rects = [shape for shape in scene["shapes"] if shape.get("type") == "rect"]
    tracks = [
        track for track in rects
        if any(
            fill is not track
            and math.isclose(fill["x"], track["x"])
            and math.isclose(fill["y"], track["y"])
            and math.isclose(fill["h"], track["h"])
            and 0 < fill["w"] < track["w"]
            for fill in rects
        )
    ]
    assert len(tracks) == 4
    groups: dict[float, list[dict]] = defaultdict(list)
    for track in tracks:
        groups[track["x"]].append(track)
    assert len(groups) == 2 and all(len(group) == 2 for group in groups.values())
    ordered = [groups[x] for x in sorted(groups)]
    def shares(group: list[dict]) -> list[float]:
        values = []
        for track in sorted(group, key=lambda shape: shape["y"]):
            fills = [
                fill for fill in rects
                if fill is not track
                and math.isclose(fill["x"], track["x"])
                and math.isclose(fill["y"], track["y"])
                and math.isclose(fill["h"], track["h"])
                and 0 < fill["w"] < track["w"]
            ]
            assert len(fills) == 1
            values.append(fills[0]["w"] / track["w"])
        return values
    before, after = (shares(group) for group in ordered)
    assert math.isclose(before[0], 0.35, abs_tol=1e-9)
    assert math.isclose(before[1], 0.40, abs_tol=1e-9)
    assert math.isclose(after[0], 0.40, abs_tol=1e-9)
    assert math.isclose(after[1], 0.35, abs_tol=1e-9)
    assert math.isclose(after[0] - before[0], 0.05, abs_tol=1e-9)
    assert math.isclose(before[1] - after[1], 0.05, abs_tol=1e-9)
    assert math.isclose(sum(before), sum(after), abs_tol=1e-9)


def test_flight_trail_keeps_eight_droplets_evenly_split_by_force_case():
    scene = load_scene("stronger-shot-redistributes-paint-into-trail.json")
    circles = [shape for shape in scene["shapes"] if shape.get("type") == "circle"]
    radius, count = Counter(shape["r"] for shape in circles).most_common(1)[0]
    droplets = [shape for shape in circles if math.isclose(shape["r"], radius)]
    assert count == 8
    ordered_y = sorted(shape["y"] for shape in droplets)
    split = max(range(1, len(ordered_y)),
                key=lambda index: ordered_y[index] - ordered_y[index - 1])
    assert split == 4 and len(ordered_y) - split == 4
