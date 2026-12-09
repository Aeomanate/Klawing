"""Validate Klawing-only mathematical and presentation invariants."""
from __future__ import annotations

import json
import re
import sys
from importlib import import_module
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
TDD_SOURCE = ROOT / "data" / "source" / "TDD.md"
GDD_SOURCE = ROOT / "data" / "source" / "GDD.md"
TDD_HTML = ROOT / "data" / "TDD.html"
CSS = ROOT / "editor" / "assets" / "css" / "design-docs.css"
WORKFLOW = ROOT.parent / ".github" / "workflows" / "design-docs.yml"
PROJECT = ROOT / "data" / "project.json"
sys.path.insert(0, str(ROOT / "editor" / "tools"))
load_reviews = import_module("reviews.store").load_reviews


def main() -> int:
    source = TDD_SOURCE.read_text(encoding="utf-8")
    tdd = source
    gdd = GDD_SOURCE.read_text(encoding="utf-8")
    html = BeautifulSoup(TDD_HTML.read_text(encoding="utf-8"), "html.parser")
    css = CSS.read_text(encoding="utf-8")
    workflow = WORKFLOW.read_text(encoding="utf-8")
    project = json.loads(PROJECT.read_text(encoding="utf-8"))
    tdd_version = next(item["version"] for item in project["documents"] if item["id"] == "tdd")
    tdd_reviews = load_reviews(ROOT, project["projectId"], "tdd", tdd_version)
    retired_data = json.loads((ROOT / "data" / "reviews" / "retired_questions.json").read_text(encoding="utf-8"))
    retired_questions = {
        (item["documentId"], item["id"]): item
        for item in retired_data.get("questions", [])
    }
    errors: list[str] = []

    required_cleanup_contract = (
        "cleanup-trigger:",
        "if: always() && github.event_name == 'push'",
        "contents: write",
        "TRIGGER_SHA: ${{ github.sha }}",
        'git rev-parse "${TRIGGER_SHA}:$trigger"',
        'git rev-parse "HEAD:$trigger"',
        'if [[ "$latest_blob" != "$trigger_blob" ]]',
        "[skip ci] ci: consume one-shot release archive trigger",
    )
    if any(term not in workflow for term in required_cleanup_contract):
        errors.append("The marker cleanup job must be failure-safe, request-specific, write-scoped, and CI-skipping.")
    trigger_script = (ROOT / "editor" / "tools" / "trigger_release_archive.sh").read_text(encoding="utf-8")
    if trigger_script.count("git push") != 1 or "git rm" in trigger_script:
        errors.append("The local trigger helper must push only the marker addition; CI owns marker cleanup.")

    if "SoilingAfterOwnClean" in source or "SoilingAfterSelfShot" in source:
        if not re.search(r"Индекс этапа\s+<math[^>]*>.*?</math>.*?значения `0`, `1` и `2`.*?скалярных состоян", source, re.DOTALL):
            errors.append("Staged soiling states must define the complete scalar-state index domain i = 0, 1, 2.")
        if re.search(r"c_\{\text\{dirt\}\}\^\{\text\{(?:cln|ss)\}\}", source):
            errors.append("Soiling state labels must not be split-word superscript indices.")

    launch_formula = next((
        math for math in html.select("#doc-content math[display='block']")
        if math.find("annotation") and "lnch" in math.find("annotation").get_text()
    ), None)
    if not launch_formula:
        errors.append("The launch-speed rule must remain a standalone block MathML formula.")
    if not re.search(r"p\.math-equation math[^}]*font-size\s*:\s*3(?:\.0+)?em", css):
        errors.append("Standalone Klawing equations must use the enlarged 3x presentation scale.")
    if not re.search(r'table\[data-table-kind="symbols"\] math[^}]*font-size\s*:\s*1\.8em', css):
        errors.append("The mathematical symbol table must use enlarged inline notation.")

    if "C_{full,c}=A_{cur,c}-FullEnemyAreaTarget_c=0" not in tdd:
        errors.append("Fully enemy-painted cells must preserve exact area equality.")
    if "PlatformFullEnemyCellMovementFuelCost" not in gdd or "<mn>108</mn>" not in tdd:
        errors.append("Movement fuel cost for fully enemy-painted cells must be documented.")
    if "PlatformCellSplitStretchRatio" not in gdd or "PlatformCellMergeCompressionRatio" not in gdd:
        errors.append("Adaptive split/merge thresholds must be configurable.")
    aim_radius_row = next((line for line in gdd.splitlines() if "`AimCircleRadius`" in line), "")
    if not aim_radius_row or "| Сервер | Матч |" not in aim_radius_row:
        errors.append("AimCircleRadius must be server-authoritative because the arbiter computes force from DragDistance under RuleVersion.")
    if "AimCircleRadius` является серверным параметром Match" not in tdd or "активную `RuleVersion`" not in tdd:
        errors.append("AimCircleRadius must be documented as an authoritative RuleVersion parameter.")
    force_gradient_row = next((line for line in gdd.splitlines() if "**Положение жёлтой точки градиента**" in line and "`ForceGradientMidpointFraction`" in line), "")
    if not force_gradient_row or "| Клиент | Матч |" not in force_gradient_row:
        errors.append("ForceGradientMidpointFraction must be a client-side Match presentation parameter.")
    if "`ForceGradientMidpointFraction` и `AllInDesaturatedLiquidFraction` относятся к этому набору" not in tdd or "локальный `PresentationConfigHash`" not in tdd:
        errors.append("Aiming-gradient and All-In fuel-gauge parameters must remain local presentation state outside authoritative simulation configuration.")
    all_in_display_row = next((line for line in gdd.splitlines() if "**Обесцвечиваемый объём**" in line and "`AllInDesaturatedLiquidFraction`" in line), "")
    if not all_in_display_row or "| Клиент | Матч |" not in all_in_display_row:
        errors.append("AllInDesaturatedLiquidFraction must be a client-side Match presentation parameter.")
    if "`AllInDesaturatedLiquidFraction` относятся к этому набору" not in tdd or "не меняет его доступность или расход" not in tdd:
        errors.append("AllInDesaturatedLiquidFraction must affect only local fuel-gauge presentation, not authoritative fuel state.")
    if "Фактический остаток, доступность порции и расход не меняются." not in gdd:
        errors.append("The All-In fuel-gauge parameter must explicitly state that it does not change gameplay fuel state.")
    if "Это только визуальное разделение индикатора: весь остаток остаётся доступным для выбора и расходуется по общим правилам." not in gdd:
        errors.append("The All-In fuel-gauge prose must not imply that desaturated fuel is unavailable or reserved.")
    if "Перед вычислением смещение указателя переводится из экранных координат" not in tdd:
        errors.append("Pointer coordinates must be converted to the game coordinate frame before aiming projections.")
    if ("конечность и представимость `ForceAtOverload`" not in tdd
            or "конфигурация с переполнением отклоняется" not in tdd
            or "`RuleVersion`" not in tdd):
        errors.append("ForceAtOverload must be checked for finite representability before RuleVersion activation.")
    overload_row = next((line for line in gdd.splitlines() if "**Граница перегруза**" in line and "`OverloadDragRatio`" in line), "")
    if (not overload_row or "| (1; 2] |" not in overload_row
            or "значение больше 1 сохраняет границу снаружи" not in overload_row):
        errors.append("OverloadDragRatio must keep the dashed overload boundary outside the main aiming circle.")
    if "Неотрицательная осевая проекция отведения назад" not in gdd:
        errors.append("GDD shot strength must use the nonnegative backward axial projection.")
    if "TensionVisualIntensity=clamp" not in tdd or "<mn>111</mn>" not in tdd or "TensionVisualIntensity_i" in tdd:
        errors.append("Tension visual intensity must be one bounded scalar, not an indexed anchor value.")
    if r"q_{pnt}\cdot k(\alpha_{opp})" not in tdd:
        errors.append("Canvas own-paint formula must use the shared k(alpha_opp) rule.")
    if r"\left|d_{\text{back}}\right|" not in tdd or r"\operatorname{atan2}(d_{\text{up}};" not in tdd:
        errors.append("Spin angle must use the magnitude of horizontal drag in atan2.")
    if r"d_{\text{back}}\leq 0" not in tdd or "положительной проекции `BackwardProjection`" not in tdd:
        errors.append("Spin angle must be zero without positive backward drag, including lateral-only and forward drag.")
    spin_command_row = next((line for line in gdd.splitlines() if "`SignedSpinAngleDegrees`" in line), "")
    if "положительном отведении назад" not in spin_command_row or "угол равен нулю" not in spin_command_row:
        errors.append("The GDD shot-command table must state the positive-backward-drag requirement for spin.")
    if "Без положительного отведения назад угол кручения нулевой" not in gdd:
        errors.append("The GDD spin mechanic must explain that lateral-only and forward drag do not create spin.")
    trail_loss_row = next((line for line in gdd.splitlines() if "`TrailLossExponent`" in line), "")
    if ("`DeterministicExpm1`" not in tdd or "показатель должен быть положительным" not in tdd
            or not trail_loss_row or "(0; 10]" not in trail_loss_row):
        errors.append("Exponential spread/loss configuration must be finite, and TrailLossExponent must use stable expm1 evaluation.")
    min_speed_row = next((line for line in gdd.splitlines() if "`MinimumLaunchSpeed`" in line), "")
    max_speed_row = next((line for line in gdd.splitlines() if "`MaximumLaunchSpeed`" in line), "")
    if not min_speed_row or "(0; +∞)" not in min_speed_row or not max_speed_row or "`MinimumLaunchSpeed`" not in max_speed_row:
        errors.append("Launch-speed parameters must retain a positive minimum and a maximum bounded below by that minimum.")
    if "`MaximumLaunchSpeed` не меньше `MinimumLaunchSpeed`" not in tdd:
        errors.append("The TDD configuration dependencies must enforce MaximumLaunchSpeed >= MinimumLaunchSpeed.")
    if r"\mathit{k}_{\text{area}}" not in tdd or r"k_{imp}" not in tdd:
        errors.append("Impact area and impact opacity must use separate coefficients.")
    if "GDD #106" not in tdd or "GDD #107" not in tdd or "Проблема #106" not in gdd or "Проблема #107" not in gdd:
        errors.append("Contact-area and self-shot spin questions must remain linked across GDD/TDD.")
    if "GDD #103" not in tdd or "несоседних сегментов границы" not in tdd:
        errors.append("Fixed-grid self-intersection rejection must remain distinct from future adaptive topology.")
    if "CanvasPixelOwner" not in tdd or "текущие значения непрозрачности сохраняются" not in tdd:
        errors.append("Canvas cleanup must release ownership without erasing the post-clean opacity maps.")
    if "TotalTrailLossMaximumFraction" not in tdd or "AllInShotMaxFraction" not in gdd or "AllInDesaturatedLiquidFraction" not in gdd:
        errors.append("Configured loss and All-In fractions must remain explicit.")
    if "LayerCount × LayerPaintShare = 1" in gdd:
        errors.append("GDD must not leave a standalone layer-share equation embedded in a parameter-table cell.")
    impact_area_row = next((line for line in source.splitlines() if "**ImpactAreaFactor**" in line and "строго положительный коэффициент площади" in line), "")
    if not impact_area_row or "<math" not in impact_area_row or "TotalTrailLossMaximumFraction" in impact_area_row:
        errors.append("ImpactAreaFactor must retain its own mathematical definition, separate from the config-validation table.")
    if "**ImpactOpacityFactor**" not in source:
        errors.append("ImpactOpacityFactor must remain a distinct captured shot coefficient.")
    for section in ("# Окна, представление и непрерывная раскладка", "# Протокол, видимость и восстановление", "# Конфиг, наблюдение и применение параметров"):
        if section not in source:
            errors.append(f"Required technical section was removed: {section}")
    recovery_question = retired_questions.get(("tdd", 81))
    recovery_replacement = recovery_question.get("replacement", "") if recovery_question else ""
    if (not recovery_question or recovery_question.get("retiredIn") != project.get("releaseVersion")
            or "Восстановление состояния" not in recovery_replacement
            or "Синхронизация клеточных дельт" not in recovery_replacement
            or any(term not in source for term in (
                "AuthoritativeRecoverySnapshot", "ClientRecoveryProjection", "VisibilityPolicy",
                "StateHash", "NextContactId", "ProcessedContactIds",
            )) or "Проблема #81" in source):
        errors.append("Retired match-recovery question #81 must remain represented by its approved server/client recovery contracts.")
    contact_heading = "## Идентификаторы и идемпотентность физических контактов"
    if contact_heading not in source:
        errors.append("TDD must define the approved physical-contact identity contract.")
    else:
        contact_contract = source.split(contact_heading, 1)[1].split("\n## ", 1)[0]
        required_contact_terms = (
            "`UInt64`", "`MatchId`", "`NextContactId`", "`ProcessedContactIds`",
            "`EventId`", "`CommandId`", "авторитетный сервер", "не оборачивается",
            "атомарно фиксирует", "окна повторной доставки", "матч завершён",
        )
        if any(term not in contact_contract for term in required_contact_terms):
            errors.append("ContactId must retain match scope, server allocation, event-level deduplication, and snapshot lifecycle.")
        if "Несколько событий одного физического контакта могут иметь общий `ContactId`, но разные `EventId`" not in contact_contract:
            errors.append("Distinct events derived from one contact must not be discarded by ContactId deduplication.")
    territory_heading = "Механика: TerritoryEntry"
    if territory_heading not in source:
        errors.append("TDD must define the TerritoryEntry crossing contract.")
    else:
        territory_contract = source.split(territory_heading, 1)[1].split("\n\n", 1)[0]
        required_territory_terms = (
            "внутрь прямоугольника территории", "обе территории равноправны", "не останавливает снаряд",
            "Начальное положение внутри территории не создаёт вход", "повторный вход", "новый `ContactId`",
            "после исчерпания лимита", "перегруженный снаряд",
            "не выполняет обычное распределение `TerritoryContactPaintFraction`",
        )
        if any(term not in territory_contract for term in required_territory_terms):
            errors.append("TerritoryEntry must cover both permeable territories, initial position, re-entry identity, allocation cap, and overload precedence.")
    if "Границы обеих территорий проницаемы" not in gdd or "на любую из двух территорий" not in gdd:
        errors.append("GDD must define permeable entry into both player territories and the shared paint-allocation scope.")
    if not all(term in source for term in ("`MatchId`", "`NextContactId`", "`ProcessedContactIds`")):
        errors.append("The match snapshot must persist the ContactId namespace, next counter, and processed-ID set.")
    if any(f"<mn>{number}</mn>" not in source for number in range(100, 106)):
        errors.append("TDD equations (100)-(105) must remain present for their documented references.")
    if not all(term in source for term in ("ConfigChangeRequest", "ExpectedConfigRevision", "ConfigChanged", "PresentationConfigHash")):
        errors.append("Server and presentation configuration-change contracts must remain documented.")
    if any(f"<mn>{number}</mn>" not in source for number in range(1, 112)):
        errors.append("The numbered TDD formula sequence (1)-(111) must remain complete.")
    inline_code = re.sub(r"```[\s\S]*?```", "", source)
    math_code_spans = re.findall(r"`([^`\n]+)`", inline_code)
    if any(re.search(r"[αβγΔΣπρλ≤≥≈∑√∫−×÷]|\\\\(?:alpha|beta|Delta|le|ge|cdot|frac|sqrt|sum)|<math", span) for span in math_code_spans):
        errors.append("Mathematical notation must use MathML, not code spans.")
    headings = {
        "gdd": set(re.findall(r"^# (.+)$", gdd, re.MULTILINE)),
        "tdd": set(re.findall(r"^# (.+)$", source, re.MULTILINE)),
    }
    for relation in project.get("sectionRelations", []):
        for side in ("from", "to"):
            endpoint = relation.get(side, {})
            document_id, title = endpoint.get("documentId"), endpoint.get("title")
            if document_id in headings and title not in headings[document_id]:
                errors.append(f"Stale cross-document relation: {document_id} / {title}")
    for document_id, content in (("gdd", gdd), ("tdd", source)):
        linked = {relation[side]["title"] for relation in project.get("sectionRelations", []) for side in ("from", "to") if relation.get(side, {}).get("documentId") == document_id}
        for title in headings[document_id]:
            if title not in linked:
                errors.append(f"Unlinked H1 chapter: {document_id} / {title}")
    for patch in tdd_reviews:
        title = patch.get("target", {}).get("chapterTitle")
        if patch.get("status") == "open" and title and title not in headings["tdd"]:
            errors.append(f"Open TDD review target has no chapter anchor: {title}")
    if "steps.release.outputs.version" not in workflow or "GITHUB_SHA}.zip" in workflow:
        errors.append("Release archive name must use project.json releaseVersion, not the triggering commit SHA.")
    if "В первом прототипе значение 0.50" in gdd or "В прототипе значение 0.50" not in gdd:
        errors.append("The OppositePaintSplitFraction example must use the document-wide prototype wording.")
    if "Канал ограничен пользовательской сессией" in tdd or "logon SID" not in tdd or "DACL" not in tdd or "NT AUTHORITY\\NETWORK" not in tdd:
        errors.append("Named-pipe IPC must explicitly restrict the current logon session through its DACL; it is not session-isolated by default.")
    bibliography_heading = "# Официальные материалы для реализации"
    if bibliography_heading not in source:
        errors.append("TDD must retain its official and technical bibliography.")
    else:
        bibliography_body, bibliography = source.split(bibliography_heading, 1)
        if re.search(r"\[(?:S\d+|\d+)\](?!\()", bibliography_body):
            errors.append("Every in-text TDD source citation must be a clickable link.")
        bibliography_entries = re.findall(r"^\[(S\d+|\d+)\]\((https?://[^)]+)\)", bibliography, re.MULTILINE)
        bibliography_ids = {source_id for source_id, _ in bibliography_entries}
        required_sources = {"1", "2", "3", "4", "5", "6", *(f"S{number}" for number in range(1, 35))}
        if not required_sources.issubset(bibliography_ids):
            errors.append("Every official and technical bibliography entry [1]-[6] and [S1]-[S34] must be a clickable URL.")
        if len(bibliography_entries) != len(bibliography_ids):
            errors.append("Bibliography source IDs must be unique.")
    if "Проблема #108" not in gdd or "GDD #108" not in tdd or "SpinProjectileDensityMultiplier" not in tdd:
        errors.append("Spin density and bounce response must remain explicitly cross-linked as unresolved GDD #108.")
    layer_section = gdd.split("# Четыре слоя кляксы", 1)[1].split("# Очистительные выстрелы", 1)[0]
    fixed_grid_section = gdd.split("### Первая реализация после прототипа: фиксированная прямоугольная сетка", 1)[1].split("### Более поздний этап", 1)[0]
    grid_reference = "../res/media/gdd/next-stage-17x17-platform-grid.svg"
    if grid_reference in layer_section or grid_reference not in fixed_grid_section:
        errors.append("The 17x17 platform-grid figure must be placed in the fixed-grid platform section, not the four-layer paint section.")
    if "`LayerCenterOffset[1..LayerCount-1]`" not in gdd or "`LayerCenterAxis[1..LayerCount-1]`" not in gdd:
        errors.append("Layer-center configuration arrays must contain one entry per transition between adjacent layers.")
    if "LayerCount - 1" not in source or "при `LayerCount = 1` оба массива пусты" not in source:
        errors.append("TDD must define the LayerCount-dependent center-array length, including the one-layer case.")
    self_shot_section = source.split("# Выстрел под себя и усиленная очистка", 1)[1].split("# Загрязнение и ограничение за раунд", 1)[0]
    if "BaseLandingRadius" not in self_shot_section or "SelfShotBaseRadiusMultiplier" not in self_shot_section or "потери в полёте отсутствуют" not in self_shot_section:
        errors.append("TDD must map the self-shot base-radius multiplier and explicitly exclude projectile flight losses.")
    if "Умножает `BaseLandingRadiusDiameters`" not in gdd:
        errors.append("GDD must define SelfShotBaseRadiusMultiplier relative to the shared base landing radius.")
    if "Проблема #109" not in gdd or "GDD #109" not in source or "до первого выстрела раунда" in source:
        errors.append("All-In activation timing and repeat-enable restrictions must remain linked to open GDD #109, not be silently enforced by TDD.")
    if "Проблема #110" not in gdd or "GDD #110" not in source or "формула стоимости и равномерного ослабления" not in source:
        errors.append("All-In shortage scaling must remain explicitly unresolved until its fuel-cost formula is defined.")
    expected_revision = f"Ревизия {project['documentVersion']}"
    if expected_revision not in gdd or expected_revision not in source:
        errors.append("GDD and TDD source revision lines must match the manifest documentVersion.")
    fuel_question = retired_questions.get(("gdd", 113))
    fuel_replacement = fuel_question.get("replacement", "") if fuel_question else ""
    if (not fuel_question or fuel_question.get("retiredIn") != project.get("releaseVersion")
            or "FuelRefillFraction" not in fuel_replacement
            or "`FuelRefillFraction`" not in gdd
            or "RefillPolicy=Partial" not in source
            or "FuelNext=min(FuelCapacityUnits, FuelCurrent+FuelCapacityUnits·FuelRefillFraction)" not in source
            or "Проблема #113" in gdd or "GDD #113" in source):
        errors.append("Retired partial fuel refill question #113 must remain represented by its approved GDD/TDD parameter and additive rule.")
    if "Базовая политика `Draw` завершает матч ничьей" not in source or "альтернативный `ExtraRounds` остаётся" not in source:
        errors.append("TDD must distinguish the selected Draw baseline from the optional ExtraRounds policy.")
    if "Multipeer Connectivity помечен Apple как deprecated в 2026 году" not in source or "Network.framework" not in source:
        errors.append("Apple peer discovery must use Network.framework for new work and mark Multipeer Connectivity deprecated.")
    if "SFML ≥3.0.0" not in source or "Dear ImGui ≥1.91.1, но <1.92.0" not in source:
        errors.append("The ImGui-SFML v3 candidate must retain its documented SFML and Dear ImGui compatibility window.")
    if "https://github.com/getml/reflect-cpp" in source or "https://github.com/munich-data-engineering/reflect-cpp" not in source:
        errors.append("reflect-cpp references must use the current canonical Munich Data Engineering repository.")
    if "Candidate Recommendation Draft, 21 March 2024" not in source:
        errors.append("The W3C blending source must be identified as a Candidate Recommendation Draft, not a final Recommendation.")
    if "OpenGL 3.2–4.6 Core" not in source or "OpenGL 1.0–2.0 Compatibility" not in source:
        errors.append("RenderDoc API support must retain the documented OpenGL Core and compatibility-profile limits.")
    if "восемь линий вращаются" in source or "SpinAimDiameterLineCount" not in source:
        errors.append("Spin-aim presentation tests must follow the configurable line count, not hard-code the default of eight.")
    parameter_keys = set()
    for line in gdd.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 9 and re.fullmatch(r"`[A-Za-z][A-Za-z0-9_.]*`", cells[1]):
            parameter_keys.add(cells[1][1:-1])
    missing_parameter_refs = sorted(key for key in parameter_keys if key not in source)
    if missing_parameter_refs:
        errors.append("TDD is missing GDD tester-parameter references: " + ", ".join(missing_parameter_refs))
    if "включая таймеры эффектов" not in gdd or "включая таймеры эффектов" not in source:
        errors.append("Explicit pause must stop effect timers in both GDD and TDD.")
    if "После завершения раунда центральное окно возвращается" not in source or "а не обычное центрирование после завершения раунда" not in source:
        errors.append("Post-round centering and off-screen recovery must remain distinct window-layout triggers.")
    surface_scene = json.loads((ROOT / "data" / "res" / "diagrams" / "gdd" / "gameplay-surface-and-bottom-control-panel.json").read_text(encoding="utf-8"))
    surface_labels = {shape.get("text") for shape in surface_scene["shapes"] if shape["type"] == "text"}
    if not {"TITLE / DRAG HANDLE", "CANVAS", "STATS", "CAPTURE / TIMER / MENU"}.issubset(surface_labels):
        errors.append("The GDD window-layout figure must show the title, canvas, stats, and lower controls described by GDD/TDD.")
    shot_scene = json.loads((ROOT / "data" / "res" / "diagrams" / "gdd" / "confirmed-shot-presentation-stages.json").read_text(encoding="utf-8"))
    shot_labels = [shape.get("text") for shape in shot_scene["shapes"] if shape["type"] == "text"]
    if "four stages" not in shot_scene["description"] or shot_labels != ["START", "MOVE", "HIT", "RESULT"]:
        errors.append("The confirmed-shot presentation figure must describe its four depicted stages.")

    input_section = source.split("## Окна, ввод и представление", 1)[1].split("##", 1)[0]
    if "`MouseSensitivity`" not in input_section or "`ControlBindings`" not in input_section:
        errors.append("Local mouse sensitivity and control bindings must be defined by the TDD input contract.")
    if "`MouseSensitivity`" not in source or "`ControlBindings`" not in source or "`LiquidMovementEnabled`" not in source:
        errors.append("All GDD player input and liquid-presentation settings must have explicit TDD technical scope.")
    if "Увеличение усиливает или расширяет описанный эффект" in source:
        errors.append("Technical configuration rows must not contain duplicated generic tuning filler.")
    median_row = next((line for line in source.splitlines() if "MedianPaletteSampleCount" in line), "")
    if "медианного цвета" not in median_row or "декоративном сиянии короны" not in median_row:
        errors.append("MedianPaletteSampleCount must explain its role in the palette's crown-glow color.")
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print("Klawing-specific formula and notation checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
