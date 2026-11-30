import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GDD = (ROOT / "data" / "source" / "GDD.md").read_text(encoding="utf-8")
TDD = (ROOT / "data" / "source" / "TDD.md").read_text(encoding="utf-8")


def test_gdd_suffering_penalties_match_tdd_components() -> None:
    gdd = GDD.lower()
    tdd = TDD.lower()
    assert "вынужденный путь красит платформу и уменьшает площадь следующего выстрела" in gdd
    assert "удар создаёт мини-кляксу и дополнительно уменьшает площадь и непрозрачность следующего выстрела" in gdd
    assert "impactareafactor" in gdd
    assert "impactopacityfactor" in gdd
    assert "areafatiguefraction" in tdd
    assert "opacityfatiguefraction" in tdd
    assert "ослабление площади из-за вынужденного пути и ударов" in tdd
    assert "ослабление непрозрачности из-за ударов" in tdd


PLATFORM_SPLIT_SCENE = ROOT / "data" / "res" / "diagrams" / "gdd" / "platform-paint-moves-territory-paint-stays.json"
INERTIA_SCENE = ROOT / "data" / "res" / "diagrams" / "gdd" / "inertia-during-sudden-window-drag.json"


def test_suffering_contracts_remain_explicitly_linked() -> None:
    assert "Проблема #112" in GDD
    assert "GDD #112" in TDD
    assert "диаметрах тела в секунду" in TDD
    assert "50% контактного пятна" in TDD


def test_platform_and_territory_paint_split_diagram_preserves_owner_and_location() -> None:
    scene = json.loads(PLATFORM_SPLIT_SCENE.read_text(encoding="utf-8"))
    circles = [shape for shape in scene["shapes"] if shape["type"] == "circle"]
    before = next(shape for shape in circles if shape["x"] == 365 and shape["y"] == 275)
    territory = next(shape for shape in circles if shape["x"] == 790 and shape["y"] == 275)
    platform = next(shape for shape in circles if shape["x"] == 920 and shape["y"] == 275)
    assert before["fill"] == territory["fill"] == platform["fill"] == "pink"
    platform_rect = next(shape for shape in scene["shapes"] if shape["type"] == "rect" and shape["x"] == 835 and shape["y"] == 190)
    assert territory["x"] + territory["r"] <= platform_rect["x"]
    assert platform_rect["x"] < platform["x"] < platform_rect["x"] + platform_rect["w"]
    assert "territorial part stays in world space" in scene["description"]


def test_inertia_diagram_keeps_character_inside_platform() -> None:
    scene = json.loads(INERTIA_SCENE.read_text(encoding="utf-8"))
    labels = {shape.get("text", "") for shape in scene["shapes"] if shape["type"] == "text"}
    assert "Physical collision keeps the character inside the platform" in labels
    assert "Detached character: no platform stretch from normal movement" not in labels
