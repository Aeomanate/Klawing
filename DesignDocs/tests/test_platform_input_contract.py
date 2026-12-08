from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GDD = (ROOT / "data" / "source" / "GDD.md").read_text(encoding="utf-8")
TDD = (ROOT / "data" / "source" / "TDD.md").read_text(encoding="utf-8")


def test_platform_input_merge_policy_matches_command_payloads() -> None:
    assert "PlatformInputMergePolicy" not in GDD
    assert "PlatformInputMergePolicy" in TDD
    assert "LatestAcceptedInputPerTypePerTick" in TDD
    assert "последнее принятое состояние направленного ввода для `MoveCharacter`" in TDD
    assert "последнее принятое перемещение окна для `DragPlatform`" in TDD
    assert "на шаге симуляции применяется последнее принятое состояние или значение" in TDD
    assert "Промежуточные обновления непрерывных команд `MoveCharacter` и `DragPlatform` до следующего фиксированного шага объединяются" in TDD
    assert "LatestAcceptedPositionPerTick" not in TDD
    assert "модуль этой скорости пока не определён" in TDD
    assert "`MaximumWindowSpeed` не применяется к `MoveCharacter`" in TDD
