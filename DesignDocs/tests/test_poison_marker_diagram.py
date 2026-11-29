import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENE_PATH = ROOT / "data" / "res" / "diagrams" / "gdd" / "central-poison-marker-color-inversion.json"


def test_poison_marker_scene_matches_surface_specific_rules() -> None:
    scene = json.loads(SCENE_PATH.read_text(encoding="utf-8"))
    labels = {shape.get("text") for shape in scene["shapes"] if shape["type"] == "text"}
    assert scene["title"] == "Poison marker and surface-specific effects"
    assert {"PROJECTILE", "TERRITORY", "PLATFORM", "CANVAS", "IN FLIGHT", "VISUAL ONLY", "CONTACT → INFECTS", "SHOT → CLEANS", "NORMAL PAINT", "no poison marker"} <= labels
    assert not {"IDLE", "ACTIVE", "HELD", "RELEASED"} & labels
    assert sum(shape["type"] == "circle" for shape in scene["shapes"]) == 7
