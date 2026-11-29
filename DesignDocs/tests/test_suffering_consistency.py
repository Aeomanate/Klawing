from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GDD = (ROOT / "data" / "source" / "GDD.md").read_text(encoding="utf-8")
TDD = (ROOT / "data" / "source" / "TDD.md").read_text(encoding="utf-8")


def test_gdd_suffering_penalties_match_tdd_components() -> None:
    gdd = GDD.lower()
    tdd = TDD.lower()
    assert "вынужденный путь красит платформу и уменьшает площадь следующего выстрела" in gdd
    assert "удар создаёт мини-кляксу и дополнительно уменьшает площадь и непрозрачность следующего выстрела" in GDD
    assert "**ImpactAreaFactor**" in GDD
    assert "**ImpactOpacityFactor**" in GDD
    assert "**AreaFatigueFraction**" in tdd
    assert "**OpacityFatigueFraction**" in TDD
    assert "ослабление площади из-за вынужденного пути и ударов" in TDD
    assert "ослабление непрозрачности из-за ударов" in TDD
