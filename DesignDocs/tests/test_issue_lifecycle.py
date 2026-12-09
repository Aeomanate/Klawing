"""Guard the global issue-ID lifecycle and prevent numeric-only questions."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GDD = ROOT / "data/source/GDD.md"
TDD = ROOT / "data/source/TDD.md"
REGISTRY = ROOT / "data/reviews/retired_questions.json"

PLACEHOLDERS = ("не задано", "не выбрано", "подбирается", "задаётся профилем теста", "предварительно")


def issue_ids(source: str) -> set[int]:
    return {int(value) for value in re.findall(r"^### Проблема #(\d+)\s+·", source, re.MULTILINE)}


def markdown_table_rows(source: str):
    for line in source.splitlines():
        if line.strip().startswith("|") and line.count("|") >= 3:
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if cells and not all(set(cell) <= {"-", ":", " "} for cell in cells):
                yield cells


def run() -> None:
    gdd = GDD.read_text(encoding="utf-8")
    tdd = TDD.read_text(encoding="utf-8")
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    assert registry["format"] == "klawing-retired-questions"
    assert registry["schemaVersion"] == 1
    retired = registry["questions"]
    retired_ids = [item["id"] for item in retired]
    assert len(retired_ids) == len(set(retired_ids)), "Retired issue IDs must be unique."
    assert all(item.get("reason") and item.get("replacement") and item.get("retiredIn") for item in retired), \
        "Every retired question needs a release, reason, and replacement location."

    user_resolved = {6, 8, 10, 12, 13, 14}
    assert user_resolved <= set(retired_ids), "User-resolved canvas/round questions must remain in retired history."
    for phrase in (
        "число перемещений холста в течение матча не ограничено",
        "Холст перемещается только по вертикали и не растягивается",
        "техническое пересечение холста с территорией или окнами персонажей исключено",
        "это не блокирует перемещение холста",
    ):
        assert phrase.casefold() in gdd.casefold(), f"Resolved user decision is missing from GDD: {phrase}"

    active_gdd = issue_ids(gdd)
    active_tdd = issue_ids(tdd)
    active = active_gdd | active_tdd
    assert not (set(retired_ids) & active), "A retired issue ID has been reused in a current issue card."

    for item in retired:
        issue_id = item["id"]
        mention_patterns = (
            rf"#{issue_id}\b",
            rf"(?i)вопрос[а-яё]*\s*(?:№\s*)?{issue_id}\b",
            rf"(?i)проблема\s*№?\s*{issue_id}\b",
        )
        for name, source in (("GDD", gdd), ("TDD", tdd)):
            for pattern in mention_patterns:
                assert not re.search(pattern, source), \
                    f"{name} still mentions retired issue #{issue_id}; link to its replacement instead."

    assert "PlatformFixedEdges" not in gdd + "\n" + tdd, "Dynamic boundary-anchor masks must not be exposed as initial configuration"
    assert "SetBoundaryAnchor" not in tdd and "ReleaseBoundaryAnchor" not in tdd, "Manual anchoring must use the single toggle gesture command"

    # Resolved issues are represented in mechanics and retired history, never as visible cards.
    for name, source in (("GDD", gdd), ("TDD", tdd)):
        resolved_cards = re.findall(r"^### Проблема #(\d+)\s+·[^\n]*Решено", source, re.MULTILINE)
        assert not resolved_cards, f"{name} still displays resolved issue cards: {resolved_cards}"

    # Every live cross-reference must resolve to a live card in either document.
    refs = {int(value) for value in re.findall(r"#(\d+)\b", gdd + "\n" + tdd)}
    refs |= {int(value) for value in re.findall(r"(?i)вопрос[а-яё]*\s*(?:№\s*)?(\d+)\b", gdd + "\n" + tdd)}
    dangling = refs - active
    assert not dangling, f"Current GDD/TDD contains dangling issue references: {sorted(dangling)}"
    gdd_numeric_refs = {int(value) for value in re.findall(r"(?i)GDD\s+#?(\d+)\b", gdd + "\n" + tdd)}
    assert not (gdd_numeric_refs - active_gdd), f"References to missing GDD issue cards: {sorted(gdd_numeric_refs - active_gdd)}"

    # Every tester-facing parameter table must share the same nine-column schema.
    in_config = False
    parameter_header = None
    parameter_table_count = 0
    for line_number, line in enumerate(gdd.splitlines(), start=1):
        if line.startswith("## Параметры игры"):
            in_config = True
        elif line.startswith("#") and not line.startswith("## Параметры игры"):
            in_config = False
        if not in_config or not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        assert len(cells) == 9, (
            f"GDD tester-parameter row {line_number} has {len(cells)} columns; expected 9."
        )
        if cells[0].strip("* ") == "Параметр" and cells[1].strip("* ") == "JSON key":
            if parameter_header is None:
                parameter_header = cells
            else:
                assert cells == parameter_header, (
                    f"GDD tester-parameter table at line {line_number} uses a different schema."
                )
            parameter_table_count += 1
            continue
        if not re.search(r"`[^`]+`", cells[1]):
            continue
        value = cells[3].lower()
        assert value and value not in {"—", "-"}, f"Missing GDD default for {cells[1]}"
        assert cells[5] in {"Сервер", "Клиент"}, f"Missing parameter owner for {cells[1]}"
        assert cells[6] in {"Старт", "Матч"}, f"Missing parameter lifecycle for {cells[1]}"
        assert not any(token in value for token in PLACEHOLDERS), \
            f"Unassigned GDD parameter default for {cells[1]}: {cells[3]}"
    assert parameter_table_count > 0, "GDD must contain tester-facing nine-column parameter tables."

    # TDD's implementation-only parameter table may not defer numeric defaults.
    in_dictionary = False
    for line in tdd.splitlines():
        if line.startswith("## Технические параметры реализации"):
            in_dictionary = True
        elif in_dictionary and line.startswith("# "):
            break
        if not in_dictionary or not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 3 or "Параметр" in cells[0]:
            continue
        value = cells[2].lower()
        assert not any(token in value for token in PLACEHOLDERS), \
            f"TDD parameter {cells[0]} has no concrete baseline: {cells[2]}"

    # GDD is the sole source of tester-facing parameter definitions.
    gdd_keys = set()
    for line in gdd.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 9 and (match := re.fullmatch(r"`([^`]+)`", cells[1])):
            gdd_keys.add(match.group(1))

    in_technical_parameters = False
    for line in tdd.splitlines():
        if line.startswith("## Технические параметры реализации"):
            in_technical_parameters = True
        elif in_technical_parameters and line.startswith("#"):
            break
        if not in_technical_parameters or not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and (match := re.search(r"\*\*([^*]+)\*\*", cells[0])):
            key = match.group(1)
            assert key not in gdd_keys, \
                f"TDD duplicates tester-facing GDD parameter {key}; reference GDD instead."

    assert "RadialFalloffExponent" not in gdd and "SurfaceAbsorption" in gdd
    assert "RadialFalloffExponent" not in tdd and "SurfaceAbsorption" in tdd
    assert "RadialOpacityFactor" not in tdd
    assert "CharacterContactPaintFraction" in gdd and "поверхность непосредственно под ним" in gdd
    assert "CharacterContactPaintFraction" in tdd and "поверхность непосредственно под ним" in tdd
    assert "underlyingSurfacePaint = paintBeforeContact - characterPaint" in tdd
    assert "если своей краски больше, сначала применяется своя, затем чужая" in gdd
    assert "при равенстве первой считается чужая" in tdd

    # No TDD table may repeat a tester-facing GDD default, range, or unit.
    numeric_value = re.compile(
        r"^`?(?:true|false|[-+]?\d+(?:[.,]\d+)?(?:\s*(?:%|[A-Za-zА-Яа-яёЁ×/·–−]+.*)?)?)`?$",
        re.IGNORECASE,
    )
    default_phrase = re.compile(
        r"(?:по умолчанию|базово|предлагается|тестовое значение|первое тестовое значение|равен|равна|равно)\s*[:=]?\s*`?[-+]?\d",
        re.IGNORECASE,
    )
    for cells in markdown_table_rows(tdd):
        if not any(any(key in cell for key in gdd_keys) for cell in cells):
            continue
        for cell in cells[1:]:
            assert not numeric_value.fullmatch(cell) and not default_phrase.search(cell), \
                f"TDD repeats a tester-facing GDD parameter value: {cells}"

    # Removed tuning-only questions must be represented by concrete parameters.
    required_replacements = {
        21: ("CanvasContactPaintFraction", "TerritoryContactPaintFraction", "flight.ContactPaintShareExpression"),
        27: ("ShotOpacityIntensityMultiplier", "FuelShotUnits"),
        28: ("PaintBlendMode", "BaseLandingRadiusDiameters", "SurfaceAbsorption"),
        34: ("PoisonContactRepeatPolicy",),
        36: ("PoisonContactProcessingOrder",),
        42: ("PartialPaintTraversalPolicy",),
    }
    for issue_id, keys in required_replacements.items():
        item = next(item for item in retired if item["id"] == issue_id)
        for key in keys:
            tdd_only = {"PartialPaintTraversalPolicy", "PoisonContactRepeatPolicy", "PoisonContactProcessingOrder"}
            if key.startswith("flight.") or key in tdd_only:
                assert key in tdd, f"Retired question #{issue_id} technical replacement {key} is missing from TDD."
            else:
                assert key in gdd and key in tdd, f"Retired question #{issue_id} replacement {key} is missing."

    # The blend-mode choice must remain a presentation setting with one shared enum.
    modes = [
        "Normal", "Dissolve", "Darken", "Multiply", "ColorBurn", "LinearBurn", "DarkerColor",
        "Lighten", "Screen", "ColorDodge", "LinearDodge", "LighterColor", "Overlay", "SoftLight",
        "HardLight", "VividLight", "LinearLight", "PinLight", "HardMix", "Difference", "Exclusion",
        "Subtract", "Divide", "Hue", "Saturation", "Color", "Luminosity",
    ]
    assert len(modes) == 27
    for mode in modes:
        assert mode in gdd and mode in tdd, f"Blend mode {mode} is missing from one document."
    assert "`PaintBlendMode` | перечисление | `Normal`" in gdd
    assert "PaintBlendMode" in tdd and "PresentationConfigHash" in tdd

    # Active simulation versions must not change when Start values are only staged.
    config_section = tdd.split("# Конфиг, наблюдение и применение параметров", 1)[1].split("\n## ", 1)[0]
    assert "`ExpectedConfigRevision`" in config_section
    assert "`ConfigRevision`" in config_section
    assert "`PendingStartConfigHash`" in config_section
    assert "`RuleVersion` и `ConfigHash` описывают только активную конфигурацию симуляции" in config_section
    assert "не меняет текущие `RuleVersion` и `ConfigHash`" in config_section
    assert "После согласованного мягкого перезапуска" in config_section
    handshake = (
        tdd.split("При подключении Hello и Welcome согласуют:", 1)[1]
        .split("Несовместимый клиент не начинает матч.", 1)[0]
    )
    assert "**ConfigRevision**" in handshake and "**PendingStartConfigHash**" in handshake
    assert "PaintBlendMode" not in tdd.split("## Локальный профиль игрока", 1)[-1].split("\n# ", 1)[0], \
        "PaintBlendMode must not be a personal player preference."

    print("Issue lifecycle, retired references, default parameters, and blend-mode checks passed.")


if __name__ == "__main__":
    run()
