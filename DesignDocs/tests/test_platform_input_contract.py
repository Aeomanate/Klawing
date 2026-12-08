from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GDD = (ROOT / "data" / "source" / "GDD.md").read_text(encoding="utf-8")
TDD = (ROOT / "data" / "source" / "TDD.md").read_text(encoding="utf-8")


def test_platform_input_merge_is_a_tdd_contract_not_a_missing_gdd_parameter() -> None:
    assert "PlatformInputMergePolicy" not in GDD
    assert "PlatformInputMergePolicy" not in TDD
    assert "Политика объединения команд является техническим контрактом TDD" in TDD
    assert "на каждом `SimulationTick` сервер применяет последнее принятое состояние направленного ввода для `MoveCharacter`" in TDD
    assert "последнее принятое перемещение окна для `DragPlatform`" in TDD
    assert "Промежуточные команды одного типа до следующего фиксированного шага объединяются" in TDD
    assert "не запускают дополнительные проходы решателя" in TDD
