import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENE_PATH = ROOT / "data" / "res" / "diagrams" / "gdd" / "central-poison-marker-color-inversion.json"
STAGES_PATH = ROOT / "data" / "res" / "diagrams" / "gdd" / "two-infection-stage-indicators.json"


def test_poison_marker_scene_matches_surface_specific_rules() -> None:
    scene = json.loads(SCENE_PATH.read_text(encoding="utf-8"))
    labels = {shape.get("text") for shape in scene["shapes"] if shape["type"] == "text"}
    assert scene["title"] == "Poison marker and surface-specific effects"
    assert {"PROJECTILE", "TERRITORY", "PLATFORM", "CANVAS", "IN FLIGHT", "VISUAL ONLY", "CONTACT → INFECTS", "SHOT → CLEANS", "NORMAL PAINT", "no poison marker"} <= labels
    assert not {"IDLE", "ACTIVE", "HELD", "RELEASED"} & labels
    assert sum(shape["type"] == "circle" for shape in scene["shapes"]) == 7


def test_poison_stage_indicators_match_the_two_stage_rules() -> None:
    scene = json.loads(STAGES_PATH.read_text(encoding="utf-8"))
    labels = {shape.get("text") for shape in scene["shapes"] if shape["type"] == "text"}
    assert {"STAGE 1", "ENEMY COLOUR RING", "repainting is blocked", "STAGE 2", "OWN COLOUR RING", "enemy paint removal only"} <= labels
    assert not {"IDLE", "ACTIVE", "HELD", "RELEASED"} & labels


def test_scene_text_labels_do_not_embed_unsupported_line_breaks() -> None:
    scene_root = ROOT / "data" / "res" / "diagrams"
    for scene_path in scene_root.rglob("*.json"):
        scene = json.loads(scene_path.read_text(encoding="utf-8"))
        for shape in scene.get("shapes", []):
            if shape.get("type") == "text":
                assert "\\n" not in shape.get("text", ""), scene_path
