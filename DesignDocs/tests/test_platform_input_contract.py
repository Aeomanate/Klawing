import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GDD = (ROOT / 'data' / 'source' / 'GDD.md').read_text(encoding='utf-8')
TDD = (ROOT / 'data' / 'source' / 'TDD.md').read_text(encoding='utf-8')
BACKLOG = (ROOT / 'docs' / 'QUALITY_BACKLOG.md').read_text(encoding='utf-8')


def test_platform_input_merge_policy_matches_command_payloads() -> None:
    assert 'PlatformInputMergePolicy' not in GDD
    assert 'PlatformInputMergePolicy' in TDD
    assert 'LatestAcceptedInputPerTypePerTick' in TDD
    assert 'LatestAcceptedPositionPerTick' not in TDD
    assert 'промежуточные обновления до следующего фиксированного шага объединяются' in TDD


def test_character_direction_cancels_opposites_and_normalizes_diagonal() -> None:
    assert 'CharacterMovementSpeed' in GDD
    assert 'CharacterVelocityDamping' in GDD
    assert 'CharacterStopSpeed' in GDD
    assert 'Противоположные клавиши одной оси взаимно отменяются' in GDD
    assert 'диагональное движение не быстрее движения по одной оси' in GDD
    assert re.search(r'<math aria-label="Character input vector and normalized direction \(\d+\)" display="block"', TDD)
    assert 'любой ненулевой вектор нормализуется' in TDD
    assert 'модуль этой скорости пока не определён' not in TDD
    assert 'правила для противоположных направлений и диагонального ввода пока отсутствуют' not in TDD
    assert 'функция затухания пока не зафиксирована' not in TDD
    for key, value in (('CharacterMovementSpeed', '8.0'), ('CharacterVelocityDamping', '8.0'), ('CharacterStopSpeed', '0.05')):
        row = next(line for line in GDD.splitlines() if line.startswith('|') and f'`{key}`' in line)
        assert f'`{value}`' in row


def test_character_motion_uses_analytic_decay_and_exact_stop() -> None:
    assert 'CharacterVelocityDamping' in TDD
    assert 'CharacterStopSpeed' in TDD
    assert r'\Delta\mathbf x=\frac{D_{\text{cpx}}\mathbf v}{k}' in TDD
    assert 'число игровых пикселей на один эквивалентный диаметр `CharacterMask`' in TDD
    assert 'перемещение центра персонажа за шаг в мировых игровых пикселях' in TDD
    assert 'скорость персонажа в конце шага, в диаметрах тела в секунду' in TDD
    assert 'Интегрирование скорости и перемещения выполняется аналитически' in TDD
    assert 'непрерывный путь центра' in TDD
    assert 'PlatformVelocityDamping` относится только к узлам платформы' in TDD
    assert 'MaximumWindowSpeed` ограничивает только `DragPlatform' in TDD
    assert re.search(r'<math aria-label="Character stop time \(\d+\)" display="block"', TDD)
    assert re.search(r'<math aria-label="Analytic character movement integration \(\d+\)" display="block"', TDD)
    assert '</math>()' not in TDD


def test_tick_cutoff_and_drag_detachment_composition_are_defined() -> None:
    assert 'атомарно закрывает очередь приёма для этого шага' in TDD
    assert 'команды, принятые на cutoff или позже, переходят на следующий' in TDD
    assert 'направленное перемещение подавляется на текущем SimulationTick' in TDD
    assert 'принятое состояние клавиш сохраняется для следующего шага' in TDD
    assert 'закон затухания движения персонажа' not in BACKLOG.split('## Проверено в текущем аудите', 1)[0]
    assert 'Движущаяся цель `CharacterContact`' not in BACKLOG


def test_aim_preview_excludes_hidden_target_interception() -> None:
    assert 'прогноз траектории с учётом отражений' in GDD
    assert 'текущая скрытая позиция цели в прогноз не входит' in GDD
    assert 'не показывает перехват' in BACKLOG
    assert 'точное время контакта и стабильное разрешение событий движущейся геометрии' in BACKLOG
