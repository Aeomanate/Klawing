from __future__ import annotations

import json
import re
import sys
import unicodedata
from importlib import import_module
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'editor' / 'tools'))
load_reading_state = import_module("reviews.reading").load_reading_state
PROJECT = json.loads((ROOT / 'data' / 'project.json').read_text(encoding='utf-8'))
READING_SCRIPT = ROOT / "editor" / "assets" / "js" / "reading-progress.js"
GDD_SOURCE = ROOT / "data" / "source" / "GDD.md"
TDD_SOURCE = ROOT / "data" / "source" / "TDD.md"
ROOT_README = ROOT.parent / "README.md"
PAINT_DIAGRAM_SOURCE = ROOT / "data" / "res" / "diagrams" / "gdd" / "platform-movement-does-not-move-territory-drops.json"
PAINT_DIAGRAM_SVG = ROOT / "data" / "res" / "media" / "gdd" / "platform-movement-does-not-move-territory-drops.svg"
CROWN_SCENE = ROOT / "data" / "res" / "diagrams" / "gdd" / "crown-appears-above-configured-canvas-share.json"
CROWN_SVG = ROOT / "data" / "res" / "media" / "gdd" / "crown-appears-above-configured-canvas-share.svg"
ACCUMULATION_SCENE = ROOT / "data" / "res" / "diagrams" / "gdd" / "paint-accumulation-anchoring-and-tie-pixel-handling.json"
ACCUMULATION_SVG = ROOT / "data" / "res" / "media" / "gdd" / "paint-accumulation-anchoring-and-tie-pixel-handling.svg"


def _hash(text: str) -> str:
    normalized = unicodedata.normalize("NFC", re.sub(r"\s+", " ", text).strip())
    value = 2166136261
    encoded = normalized.encode("utf-16-le")
    for index in range(0, len(encoded), 2):
        code_unit = encoded[index] | (encoded[index + 1] << 8)
        value ^= code_unit
        value = (value * 16777619) & 0xFFFFFFFF
    return f"{value:08x}"


def _paragraph_keys(paragraphs: list[str]) -> list[str]:
    occurrences: dict[str, int] = {}
    keys = []
    for paragraph in paragraphs:
        digest = _hash(paragraph)
        occurrences[digest] = occurrences.get(digest, 0) + 1
        keys.append(f"{digest}:{occurrences[digest]}")
    return keys


def _run_reading_fixture(
    current_paragraphs: list[str],
    baseline_paragraphs: list[str],
    current_chapter: str = "Chapter A",
    baseline_chapter: str = "Chapter A",
    current_table_rows: list[str] | None = None,
    baseline_table_rows: list[str] | None = None,
    initially_read: bool = True,
    interaction: tuple[str, int] | None = None,
    schema_version: int = 4,
    baseline_exists: bool = True,
    read_current_prefix: int = 0,
    server_state: dict | None = None,
    table_before_paragraphs: bool = False,
) -> dict:
    current_table_rows = current_table_rows or []
    baseline_table_rows = baseline_table_rows or []
    baseline = [{"kind": "heading", "hash": _hash(baseline_chapter)}]
    if table_before_paragraphs:
        baseline.extend({"kind": "table-row", "hash": _hash(text)} for text in baseline_table_rows)
    baseline.extend({"kind": "paragraph", "hash": _hash(text)} for text in baseline_paragraphs)
    if not table_before_paragraphs:
        baseline.extend({"kind": "table-row", "hash": _hash(text)} for text in baseline_table_rows)
    state = {
        "format": "designdocs-reading-progress",
        "schemaVersion": schema_version,
        "projectId": "reading-progress-test",
        "documentId": "gdd",
        "documentVersion": "0.90",
        "knownChapters": [baseline_chapter] if baseline_exists else [],
        "readChapters": [baseline_chapter] if initially_read and baseline_exists else [],
        "baselineBlocks": {baseline_chapter: baseline} if baseline_exists else {},
        "baselineRevisions": {baseline_chapter: "0.88"} if baseline_exists else {},
        "chapterUpdatedAt": {baseline_chapter: "2026-11-01T00:00:00.000Z"} if baseline_exists else {},
    }
    if schema_version >= 2:
        state["readParagraphs"] = (
            {baseline_chapter: _paragraph_keys(baseline_paragraphs)}
            if initially_read and baseline_exists
            else {baseline_chapter: _paragraph_keys(current_paragraphs[:read_current_prefix])}
            if read_current_prefix and baseline_exists
            else {}
        )
    if schema_version >= 3:
        state["readBlocks"] = (
            {baseline_chapter: _paragraph_keys(baseline_table_rows)}
            if initially_read and baseline_exists
            else {}
        )
    blocks = [
        f'<div class="reviewable-wrap" id="chapter-heading"><h1 data-anchor-id="chapter-a">{current_chapter}</h1></div>'
    ]
    paragraph_blocks = [
        f'<div class="reviewable-wrap"><p data-anchor-id="paragraph-{index}">{paragraph}</p></div>'
        for index, paragraph in enumerate(current_paragraphs)
    ]
    table_block = ""
    if current_table_rows:
        rows = [
            f'<tr data-anchor-id="table-row-{index}"><td>{row}</td></tr>'
            for index, row in enumerate(current_table_rows)
        ]
        table_block = '<table><tbody>' + "".join(rows) + '</tbody></table>'
    if table_before_paragraphs and table_block:
        blocks.append(table_block)
    blocks.extend(paragraph_blocks)
    if not table_before_paragraphs and table_block:
        blocks.append(table_block)
    html = (
        '<!doctype html><html><head><base href="http://designdocs.test/"></head>'
        '<body data-document-id="gdd" data-document-version="0.90" data-project-id="reading-progress-test">'
        '<div id="doc-content">' + "".join(blocks) + '</div>'
        '<script id="reading-seed" type="application/json">'
        + json.dumps(state)
        + '</script><div id="reading-status"></div></body></html>'
    )
    saves: list[dict] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, args=["--no-sandbox"])
        page = browser.new_page()

        def save_progress(route):
            saves.append(json.loads(route.request.post_data or "{}"))
            response = {"saved": True, "path": "data/reviews/GDD.reading/events/", "bytesWritten": 100, "stateHash": "fixture-hash"}
            if server_state is not None:
                response["state"] = server_state
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(response),
            )

        page.route("**/api/reading-progress", save_progress)
        page.route(
            "http://designdocs.test/fixture",
            lambda route: route.fulfill(status=200, content_type="text/html", body=html),
        )
        page.goto("http://designdocs.test/fixture", wait_until="domcontentloaded")
        page.add_script_tag(path=str(READING_SCRIPT))
        page.wait_for_function(
            "(() => { const s = document.querySelector('#reading-status')?.textContent || ''; "
            "return s.includes('Reading progress saved') || s.startsWith('Reading progress ·'); })()"
        )
        if interaction:
            action, paragraph_number = interaction
            selector = f'.paragraph-read-control[data-paragraph-index="{paragraph_number}"] input'
            control = page.locator(selector)
            if action == "check":
                control.check()
            elif action == "uncheck":
                control.uncheck()
            elif action == "chapter-check":
                page.locator(".chapter-read-control input").check()
            elif action == "comment":
                anchor_id = f"paragraph-{paragraph_number - 1}"
                page.evaluate("anchorId => window.dispatchEvent(new CustomEvent('design-docs-review-commented', { detail: { anchorId } }))", anchor_id)
            elif action == "comment-table":
                anchor_id = f"table-row-{paragraph_number}"
                page.evaluate("anchorId => window.dispatchEvent(new CustomEvent('design-docs-review-commented', { detail: { anchorId } }))", anchor_id)
            else:
                raise ValueError(f"Unknown reading interaction: {action}")
            page.wait_for_function(
                "document.querySelector('#reading-status')?.textContent.includes('Reading progress saved')"
            )
        result = {
            "checked": page.locator(".chapter-read-control input").is_checked(),
            "paragraph_checked": page.locator(".paragraph-read-control input").evaluate_all(
                "(nodes) => nodes.map(node => node.checked)"
            ),
            "table_row_checked": page.locator(".table-row-read-control input").evaluate_all(
                "(nodes) => nodes.map(node => node.checked)"
            ),
            "heading_edited": page.locator("#chapter-heading .revision-marker--e").count() == 1,
            "heading_new": page.locator("#chapter-heading .revision-marker--n").count() == 1,
            "paragraph_edited": page.locator("#doc-content .reviewable-wrap:has(p) > .revision-marker--e").count(),
            "paragraph_new": page.locator("#doc-content .reviewable-wrap:has(p) > .revision-marker--n").count(),
            "table_edited": page.locator("#doc-content tr .revision-marker--e").count(),
            "table_new": page.locator("#doc-content tr .revision-marker--n").count(),
            "saves": saves,
        }
        browser.close()
    return result



def test_review_comment_marks_prefix_including_table_rows_before_paragraph():
    result = _run_reading_fixture(
        current_paragraphs=["Paragraph above.", "Paragraph target."],
        baseline_paragraphs=["Paragraph above.", "Paragraph target."],
        current_table_rows=["Table row above the paragraphs."],
        baseline_table_rows=["Table row above the paragraphs."],
        initially_read=False,
        interaction=("comment", 2),
        table_before_paragraphs=True,
    )
    assert result["paragraph_checked"] == [True, True]
    assert result["table_row_checked"] == [True]
    assert result["checked"]


def test_review_comment_on_table_row_marks_prior_paragraphs_and_table():
    result = _run_reading_fixture(
        current_paragraphs=["Paragraph above.", "Second paragraph."],
        baseline_paragraphs=["Paragraph above.", "Second paragraph."],
        current_table_rows=["Table row target."],
        baseline_table_rows=["Table row target."],
        initially_read=False,
        interaction=("comment-table", 0),
    )
    assert result["paragraph_checked"] == [True, True]
    assert result["table_row_checked"] == [True]
    assert result["checked"]


def _saved_events(result: dict) -> list[dict]:
    assert result["saves"], "Expected an append-only reading-event save"
    payload = result["saves"][-1]
    assert payload["format"] == "designdocs-reading-events"
    assert payload["schemaVersion"] == 1
    return payload["events"]


def test_server_merge_preserves_concurrent_marks_in_the_same_chapter():
    paragraphs = ["First paragraph.", "Second paragraph.", "Third paragraph."]
    baseline = [{"kind": "heading", "hash": _hash("Chapter A")}]
    baseline.extend({"kind": "paragraph", "hash": _hash(text)} for text in paragraphs)
    server_state = {
        "format": "designdocs-reading-progress",
        "schemaVersion": 4,
        "projectId": "reading-progress-test",
        "documentId": "gdd",
        "documentVersion": "0.90",
        "knownChapters": ["Chapter A"],
        "readChapters": [],
        "readParagraphs": {"Chapter A": _paragraph_keys(paragraphs[:2])},
        "readBlocks": {},
        "baselineBlocks": {"Chapter A": baseline},
        "baselineRevisions": {"Chapter A": "0.88"},
        "chapterUpdatedAt": {"Chapter A": "2026-11-02T00:00:00.000Z"},
    }
    result = _run_reading_fixture(
        current_paragraphs=paragraphs,
        baseline_paragraphs=paragraphs,
        initially_read=False,
        interaction=("check", 1),
        server_state=server_state,
    )
    assert result["paragraph_checked"] == [True, True, False]


def test_deleting_only_a_paragraph_does_not_uncheck_the_read_chapter():
    result = _run_reading_fixture(
        current_paragraphs=["Keep this paragraph."],
        baseline_paragraphs=["Keep this paragraph.", "Deleted paragraph."],
    )
    assert result["checked"]
    assert not result["heading_edited"]
    assert result["paragraph_edited"] == 0
    assert result["saves"] == []


def test_reordering_unchanged_paragraphs_does_not_uncheck_the_read_chapter():
    result = _run_reading_fixture(
        current_paragraphs=["Second paragraph.", "First paragraph."],
        baseline_paragraphs=["First paragraph.", "Second paragraph."],
    )
    assert result["checked"]
    assert not result["heading_edited"]
    assert result["paragraph_edited"] == 0
    assert result["saves"] == []


def test_deleting_only_a_table_row_does_not_uncheck_the_read_chapter():
    result = _run_reading_fixture(
        current_paragraphs=["Unchanged paragraph."],
        baseline_paragraphs=["Unchanged paragraph."],
        current_table_rows=["Keep row"],
        baseline_table_rows=["Keep row", "Deleted row"],
    )
    assert result["checked"]
    assert result["table_edited"] == 0
    assert result["saves"] == []


def test_adding_a_paragraph_unchecks_the_read_chapter_and_marks_new_content():
    result = _run_reading_fixture(
        current_paragraphs=["Keep this paragraph.", "New paragraph."],
        baseline_paragraphs=["Keep this paragraph."],
    )
    assert not result["checked"]
    assert result["paragraph_new"] == 1
    events = _saved_events(result)
    assert any(event["type"] == "chapter" and event["chapterTitle"] == "Chapter A" and event["read"] is False for event in events)


def test_editing_paragraph_text_unchecks_the_read_chapter_and_marks_edited_content():
    result = _run_reading_fixture(
        current_paragraphs=["The edited paragraph."],
        baseline_paragraphs=["The original paragraph."],
    )
    assert not result["checked"]
    assert result["paragraph_edited"] == 1
    events = _saved_events(result)
    assert any(event["type"] == "chapter" and event["chapterTitle"] == "Chapter A" and event["read"] is False for event in events)


def test_punctuation_and_case_changes_count_as_content_changes():
    result = _run_reading_fixture(
        current_paragraphs=["A sentence!"],
        baseline_paragraphs=["a sentence."],
    )
    assert not result["checked"]
    assert result["paragraph_edited"] == 1


def test_changes_after_1200_characters_are_detected():
    original = "a" * 1300
    changed = original[:-1] + "b"
    result = _run_reading_fixture(
        current_paragraphs=[changed],
        baseline_paragraphs=[original],
    )
    assert not result["checked"]
    assert result["paragraph_edited"] == 1


def test_renaming_a_chapter_with_identical_content_preserves_its_read_state():
    result = _run_reading_fixture(
        current_paragraphs=["Second paragraph.", "First paragraph."],
        baseline_paragraphs=["First paragraph.", "Second paragraph."],
        current_chapter="Chapter B",
        baseline_chapter="Chapter A",
    )
    assert result["checked"]
    assert not result["heading_new"]
    assert not result["heading_edited"]
    assert result["saves"]
    events = _saved_events(result)
    assert any(event["type"] == "known" and event["chapterTitle"] == "Chapter A" and event["known"] is False for event in events)
    assert any(event["type"] == "known" and event["chapterTitle"] == "Chapter B" and event["known"] is True for event in events)
    assert any(event["type"] == "baseline" and event["chapterTitle"] == "Chapter A" and event["clear"] is True for event in events)
    assert any(event["type"] == "baseline" and event["chapterTitle"] == "Chapter B" and event["clear"] is False for event in events)
    assert any(event["type"] == "chapter" and event["chapterTitle"] == "Chapter B" and event["read"] is True for event in events)


def test_chapter_rename_with_changed_content_invalidates_the_read_state():
    result = _run_reading_fixture(
        current_paragraphs=["Changed paragraph."],
        baseline_paragraphs=["Original paragraph."],
        current_chapter="Chapter B",
        baseline_chapter="Chapter A",
    )
    assert not result["checked"]
    assert result["heading_new"]
    # The renamed chapter is not guessed to be the old chapter; its old
    # reading record remains available for an explicit restore if needed.

def test_unique_chapter_rename_preserves_partial_paragraph_progress():
    result = _run_reading_fixture(
        current_paragraphs=["Changed first.", "Unchanged second."],
        baseline_paragraphs=["Original first.", "Unchanged second."],
        current_chapter="Chapter B",
        baseline_chapter="Chapter A",
        initially_read=False,
        read_current_prefix=1,
    )
    assert result["paragraph_checked"] == [True, False]
    assert not result["checked"]
    events = _saved_events(result)
    first_key = _hash("Changed first.") + ":1"
    assert any(event["type"] == "paragraph" and event["chapterTitle"] == "Chapter B" and event["key"] == first_key and event["read"] is True for event in events)
    assert any(event["type"] == "paragraph" and event["chapterTitle"] == "Chapter A" and event["key"] == first_key and event["read"] is False for event in events)



def test_checking_paragraph_n_checks_every_paragraph_from_one_through_n():
    result = _run_reading_fixture(
        current_paragraphs=["First.", "Second.", "Third.", "Fourth."],
        baseline_paragraphs=["First.", "Second.", "Third.", "Fourth."],
        initially_read=False,
        interaction=("check", 3),
    )
    assert result["paragraph_checked"] == [True, True, True, False]
    assert not result["checked"]
    events = _saved_events(result)
    read_keys = {
        event["key"] for event in events
        if event["type"] == "paragraph" and event["chapterTitle"] == "Chapter A" and event["read"] is True
    }
    assert read_keys == {
        _hash("First.") + ":1", _hash("Second.") + ":1", _hash("Third.") + ":1"
    }


def test_checking_paragraph_marks_table_rows_above_it_read():
    result = _run_reading_fixture(
        current_paragraphs=["Paragraph above.", "Paragraph below."],
        baseline_paragraphs=["Paragraph above.", "Paragraph below."],
        current_table_rows=["Table row above the paragraphs."],
        baseline_table_rows=["Table row above the paragraphs."],
        initially_read=False,
        interaction=("check", 2),
        table_before_paragraphs=True,
    )
    assert result["paragraph_checked"] == [True, True]
    assert result["table_row_checked"] == [True]


def test_unchecking_paragraph_n_clears_n_and_every_later_paragraph():
    result = _run_reading_fixture(
        current_paragraphs=["First.", "Second.", "Third.", "Fourth."],
        baseline_paragraphs=["First.", "Second.", "Third.", "Fourth."],
        interaction=("uncheck", 2),
    )
    assert result["paragraph_checked"] == [True, False, False, False]
    assert not result["checked"]


def test_changed_paragraph_keeps_earlier_progress_and_blocks_later_checkmarks():
    result = _run_reading_fixture(
        current_paragraphs=["First.", "Changed second.", "Third."],
        baseline_paragraphs=["First.", "Original second.", "Third."],
    )
    assert result["paragraph_checked"] == [True, False, False]
    assert not result["checked"]
    assert result["paragraph_edited"] == 1


def test_checking_changed_paragraph_advances_the_read_prefix():
    result = _run_reading_fixture(
        current_paragraphs=["First.", "Changed second.", "Third."],
        baseline_paragraphs=["First.", "Original second.", "Third."],
        interaction=("check", 2),
    )
    assert result["paragraph_checked"] == [True, True, True]
    assert result["checked"]
    assert result["paragraph_edited"] == 0


def test_chapter_checkbox_marks_every_paragraph_read():
    result = _run_reading_fixture(
        current_paragraphs=["First.", "Second.", "Third."],
        baseline_paragraphs=["First.", "Second.", "Third."],
        initially_read=False,
        interaction=("chapter-check", 1),
    )
    assert result["checked"]
    assert result["paragraph_checked"] == [True, True, True]

def test_new_chapter_can_be_read_progressively_from_its_first_paragraph():
    result = _run_reading_fixture(
        current_paragraphs=["First.", "Second."],
        baseline_paragraphs=[],
        initially_read=False,
        baseline_exists=False,
        interaction=("check", 2),
    )
    assert result["paragraph_checked"] == [True, True]
    assert result["checked"]




def test_reading_event_replay_preserves_marks_when_a_chapter_is_reopened(tmp_path):
    events_dir = tmp_path / "data" / "reviews" / "GDD.reading" / "events"
    events_dir.mkdir(parents=True)
    events = [
        {
            "format": "designdocs-reading-event",
            "schemaVersion": 1,
            "id": "known-1",
            "type": "known",
            "chapterTitle": "Chapter A",
            "createdAt": "2026-01-01T00:00:00Z",
            "known": True,
            "order": 1,
        },
        {
            "format": "designdocs-reading-event",
            "schemaVersion": 1,
            "id": "baseline-1",
            "type": "baseline",
            "chapterTitle": "Chapter A",
            "createdAt": "2026-01-01T00:00:01Z",
            "revision": "rev-1",
            "clear": False,
            "blocks": [
                {"kind": "paragraph", "hash": "aaaaaaaa"},
                {"kind": "table-row", "hash": "bbbbbbbb"},
            ],
        },
        {
            "format": "designdocs-reading-event",
            "schemaVersion": 1,
            "id": "paragraph-1",
            "type": "paragraph",
            "chapterTitle": "Chapter A",
            "createdAt": "2026-01-01T00:00:02Z",
            "key": "aaaaaaaa:1",
            "read": True,
        },
        {
            "format": "designdocs-reading-event",
            "schemaVersion": 1,
            "id": "block-1",
            "type": "block",
            "chapterTitle": "Chapter A",
            "createdAt": "2026-01-01T00:00:03Z",
            "key": "bbbbbbbb:1",
            "read": True,
        },
        {
            "format": "designdocs-reading-event",
            "schemaVersion": 1,
            "id": "chapter-read",
            "type": "chapter",
            "chapterTitle": "Chapter A",
            "createdAt": "2026-01-01T00:00:04Z",
            "read": True,
        },
        {
            "format": "designdocs-reading-event",
            "schemaVersion": 1,
            "id": "paragraph-2",
            "type": "paragraph",
            "chapterTitle": "Chapter A",
            "createdAt": "2026-01-01T00:00:05Z",
            "key": "cccccccc:1",
            "read": True,
        },
        {
            "format": "designdocs-reading-event",
            "schemaVersion": 1,
            "id": "chapter-reopened",
            "type": "chapter",
            "chapterTitle": "Chapter A",
            "createdAt": "2026-01-01T00:00:06Z",
            "read": False,
        },
    ]
    for event in events:
        (events_dir / f'{event["id"]}.json').write_text(
            json.dumps(event), encoding="utf-8"
        )

    state = load_reading_state(tmp_path, "klawing", "gdd", "0.154")

    assert state["readChapters"] == []
    assert state["readParagraphs"] == {
        "Chapter A": ["aaaaaaaa:1", "cccccccc:1"]
    }
    assert state["readBlocks"] == {"Chapter A": ["bbbbbbbb:1"]}


def test_gdd_non_repaintable_pixel_rule_has_a_matching_tdd_contract():
    gdd = GDD_SOURCE.read_text(encoding="utf-8")
    tdd = TDD_SOURCE.read_text(encoding="utf-8")
    assert "Неперекрашиваемый игровой пиксель" in gdd
    assert "EnemyOpacityBefore == 1" in tdd
    assert "EnemyPixelPaintCostUnits" in tdd
    assert "стоит одну единицу топлива" not in tdd
    assert "Очистительные выстрелы регулируются отдельно" in tdd
    assert "территориальная краска остаётся на месте" in gdd.lower()
    assert "территориальные капли остаются в мировых координатах" in gdd.lower()
    blend_mode_row = next(line for line in gdd.splitlines() if "`PaintBlendMode`" in line)
    assert "| Клиент | Старт |" in blend_mode_row
    assert "отдельным клиентским материалом" in tdd


def test_platform_territory_diagram_shows_both_paint_coordinate_spaces():
    scene = json.loads(PAINT_DIAGRAM_SOURCE.read_text(encoding="utf-8"))
    svg = PAINT_DIAGRAM_SVG.read_text(encoding="utf-8")
    platforms = [
        shape for shape in scene["shapes"]
        if shape.get("type") == "rect" and shape.get("y") == 190 and shape.get("w") == 220
    ]
    territory_marks = [
        shape for shape in scene["shapes"]
        if shape.get("type") == "circle" and shape.get("fill") == "teal" and shape.get("y") == 385
    ]
    assert "territory paint remains fixed in world space" in scene["description"].lower()
    assert sorted(shape["x"] for shape in platforms) == [145, 865]
    assert sorted(shape["x"] for shape in territory_marks) == [255, 945]
    assert '<circle cx="255" cy="385"' in svg
    assert '<circle cx="945" cy="385"' in svg
    assert '<rect x="145" y="190"' in svg
    assert '<rect x="865" y="190"' in svg


def test_crown_diagram_uses_the_strict_threshold_condition():
    scene = json.loads(CROWN_SCENE.read_text(encoding="utf-8"))
    svg = CROWN_SVG.read_text(encoding="utf-8")
    first_panel = next(
        shape for shape in scene["shapes"]
        if shape.get("type") == "text" and shape.get("x") == 220 and shape.get("y") == 390
    )
    assert first_panel["text"] == "AT OR BELOW THRESHOLD"
    assert first_panel["size"] == 18
    assert '<text x="220" y="390"' in svg and ">AT OR BELOW THRESHOLD</text>" in svg


def test_accumulation_diagram_description_matches_its_layer_examples():
    scene = json.loads(ACCUMULATION_SCENE.read_text(encoding="utf-8"))
    svg = ACCUMULATION_SVG.read_text(encoding="utf-8")
    assert "Two independent opacity maps" in scene["description"]
    assert "Opacity sums do not determine ownership" in scene["description"]
    assert "Opacity sums do not determine ownership" in svg


def test_readme_round_duration_matches_gdd_and_does_not_offer_an_early_end_button():
    gdd = GDD_SOURCE.read_text(encoding="utf-8")
    readme = ROOT_README.read_text(encoding="utf-8")
    assert "`RoundDurationSeconds`" in gdd and "`TurnDurationSeconds`" in gdd
    assert "60" in gdd and "30" in gdd
    assert "60-second rounds" in readme
    assert "two 30-second player turns" in readme
    assert "End the round early" not in readme and "End the round with the button" not in readme
