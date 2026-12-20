import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENE_PATH = ROOT / "data" / "res" / "diagrams" / "gdd" / "central-poison-marker-color-inversion.json"
STAGES_PATH = ROOT / "data" / "res" / "diagrams" / "gdd" / "two-infection-stage-indicators.json"
STATE_SOURCE = ROOT / "data" / "res" / "diagrams" / "state" / "gdd-infection-state.mmd"
STATE_SVG = ROOT / "data" / "res" / "media" / "gdd" / "infection-state.svg"
GDD_SOURCE = (ROOT / "data" / "source" / "GDD.md").read_text(encoding="utf-8")
TDD_SOURCE = (ROOT / "data" / "source" / "TDD.md").read_text(encoding="utf-8")


def test_poison_marker_scene_covers_all_surfaces_and_transfer() -> None:
    scene = json.loads(SCENE_PATH.read_text(encoding="utf-8"))
    labels = {shape.get("text") for shape in scene["shapes"] if shape["type"] == "text"}
    assert scene["title"] == "Poison mark and transfer across all surfaces"
    assert {"PROJECTILE", "TERRITORY", "PLATFORM", "CANVAS", "IN FLIGHT", "MARK + TRANSFER", "CONTACT: INFECTS", "SHOT: CLEANS", "POISON MARK", "projectile pickup enabled", "up to 25% poisoned area"} <= labels
    assert not {"VISUAL ONLY", "NORMAL PAINT", "no poison marker"} & labels
    assert sum(shape["type"] == "circle" for shape in scene["shapes"]) == 8


def test_poison_stage_indicators_keep_the_same_paint_restriction() -> None:
    scene = json.loads(STAGES_PATH.read_text(encoding="utf-8"))
    labels = {shape.get("text") for shape in scene["shapes"] if shape["type"] == "text"}
    assert {"STAGE 1", "ENEMY COLOUR RING", "enemy paint is preserved", "STAGE 2", "OWN COLOUR RING", "same paint restriction"} <= labels
    assert "enemy paint removal only" not in labels


def test_infection_stages_follow_the_inherited_source_expiry() -> None:
    source = STATE_SOURCE.read_text(encoding="utf-8")
    assert "Stage_1 --> Stage_2: 2 rounds elapsed" in source
    assert "Stage_2 --> Clean: source PoisonExpiresAt reached" in source
    assert "resets 2 rounds" not in source
    svg = STATE_SVG.read_text(encoding="utf-8")
    assert "PoisonExpiresAt" in svg


def test_poison_timing_and_area_follow_the_reviewed_rules() -> None:
    assert "`InfectionFirstStageRounds`" in GDD_SOURCE
    assert "`InfectionSecondStageRounds`" in GDD_SOURCE
    assert "пяти раундам в базовом профиле" in GDD_SOURCE
    assert "25% её площади" in GDD_SOURCE
    assert "не уменьшает силу эффекта и не умножает оставшийся срок" in GDD_SOURCE
    assert "постепенно возвращается от инвертированного цвета к исходному" in GDD_SOURCE
    assert "PoisonMarkedAt" in TDD_SOURCE and "PoisonExpiresAt" in TDD_SOURCE
    assert "обновляет их только у пересекающихся клеток" in TDD_SOURCE
    assert "PoisonVisualProgress" in TDD_SOURCE
    assert "EnemyPaintRemovalOnly" not in TDD_SOURCE


def test_poison_repaint_policy_is_shared_by_both_character_stages_and_all_surfaces() -> None:
    assert "не может уменьшать непрозрачность или удалять краску соперника" in GDD_SOURCE
    assert "занимать свободную серую поверхность и усиливать собственную окраску" in GDD_SOURCE
    assert "одинаково действует на холсте, территории и платформе" in GDD_SOURCE
    assert "Политика применяется одинаково к CanvasPaintPolicy и SurfaceRepaintPolicy" in TDD_SOURCE


def test_scene_text_labels_do_not_embed_unsupported_line_breaks() -> None:
    scene_root = ROOT / "data" / "res" / "diagrams"
    for scene_path in scene_root.rglob("*.json"):
        scene = json.loads(scene_path.read_text(encoding="utf-8"))
        for shape in scene.get("shapes", []):
            if shape.get("type") == "text":
                assert "\n" not in shape.get("text", ""), scene_path
