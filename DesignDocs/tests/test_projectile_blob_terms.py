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
    assert "В полёте заражённая часть снаряда отображается инвертированным цветом" in GDD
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
        "`PoisonedAreaFraction` вычисляет только арбитр",
        "`PoisonExpiresAt` также являются серверным состоянием",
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


def test_toi_uses_float_double_and_deterministic_event_order() -> None:
    assert "координаты и скорости хранятся в `float`" in TDD
    assert "время, TOI и промежуточная геометрия вычисляются в `double`" in TDD
    assert "устойчивой q-формулой" in TDD
    assert "консервативное продвижение" in TDD
    assert "MaximumSpeedBound" in TDD and "MaximumAccelerationBound" in TDD
    assert "между оставшимися границами больше нельзя разместить представимое значение `double`" in TDD
    assert "`CharacterContact` → `CanvasContact` → `PlatformSurface` → `TerritoryEntry`" in TDD
    assert "match-stable ID цели/объекта" in TDD
    assert "`ContactId` не используются" in TDD
    assert "При совпавшем времени нескольких физических контактов" in GDD
    assert "`CharacterContact` → `CanvasContact` → `PlatformSurface` → `TerritoryEntry`" in GDD
