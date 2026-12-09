from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GDD = (ROOT / "data" / "source" / "GDD.md").read_text(encoding="utf-8")
TDD = (ROOT / "data" / "source" / "TDD.md").read_text(encoding="utf-8")


def test_gdd_distinguishes_projectile_from_impact_blob() -> None:
    assert "**Клякса**" in GDD
    assert "В полёте клякса не существует как отдельный летящий объект." in GDD
    assert "**Снаряд**" in GDD
    assert "игровой объект, который летит" in GDD
    assert "На стадии полировки вращается визуальный рисунок кляксы на снаряде" in GDD
    assert "В полёте отравленный снаряд отличается" in GDD
    assert "клякса запускается" not in GDD
    assert "На стадии полировки вращается и сама клякса" not in GDD
    assert "В полёте отравленную кляксу отличает" not in GDD
    assert "снаряд запускается" in GDD


def test_tdd_uses_projectile_for_flight_and_blob_for_impact() -> None:
    forbidden = (
        "принятые кляксы завершают полёт",
        "принятая клякса летит",
        "запускает кляксу",
        "незавершённые кляксы",
        "признак отравленной кляксы",
    )
    assert all(term not in TDD for term in forbidden)
    required = (
        "принятые снаряды завершают полёт",
        "Пока принятый снаряд находится в полёте",
        "запускает снаряд",
        "незавершённые снаряды",
        "признак отравленного выстрела",
        "Визуальное вращение рисунка кляксы на снаряде",
    )
    assert all(term in TDD for term in required)


def test_projectile_collision_uses_finite_circle_and_inner_character_hitbox() -> None:
    assert "`ProjectileCollisionDiameterFraction`" in GDD
    assert "`CharacterHitboxDiameterFraction`" in GDD
    assert "меньший концентрический круг `CharacterHitbox`" in GDD
    assert "сумму их радиусов" in GDD
    assert "`CharacterMask` остаётся областью растеризации краски" in GDD
    assert "снаряд нельзя считать точкой" in TDD
    assert "сумма радиусов обоих кругов" in TDD
    assert "внешний контур тела или вся `CharacterMask` не являются целью" in TDD


def test_toi_overlap_is_not_automatically_a_tie_and_canvas_priority_remains_open() -> None:
    assert "пересечение интервалов само по себе ещё не доказывает одновременность" in TDD
    assert "`Character` → `PlatformSurface` → `Territory`" in TDD
    assert "не задаёт приоритет между событием отражения `CanvasContact`" in TDD
    assert "критерий уточнения перекрывающихся интервалов TOI" in TDD
