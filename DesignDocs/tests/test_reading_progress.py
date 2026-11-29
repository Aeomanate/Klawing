from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
READING_SCRIPT = ROOT / "editor" / "assets" / "js" / "reading-progress.js"
GDD_SOURCE = ROOT / "data" / "source" / "GDD.md"
TDD_SOURCE = ROOT / "data" / "source" / "TDD.md"
PAINT_DIAGRAM_SOURCE = ROOT / "data" / "res" / "diagrams" / "gdd" / "platform-movement-does-not-move-territory-drops.json"
PAINT_DIAGRAM_SVG = ROOT / "data" / "res" / "media" / "gdd" / "platform-movement-does-not-move-territory-drops.svg"


def _hash(text: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9]+", " ", text.lower()).strip()
    value = 2166136261
    for char in normalized:
        value ^= ord(char)
        value = (value * 16777619) & 0xFFFFFFFF
    return f"{value:08x}"


def _run_reading_fixture(current_paragraphs: list[str], baseline_paragraphs: list[str]) -> tuple[bool, bool, list[dict]]:
    chapter = "Chapter A"
    baseline = [{"kind": "heading", "hash": _hash(chapter)}]
    baseline.extend({"kind": "paragraph", "hash": _hash(text)} for text in baseline_paragraphs)
    state = {
        "format": "designdocs-reading-progress",
        "schemaVersion": 1,
        "projectId": "reading-progress-test",
        "documentId": "gdd",
        "documentVersion": "0.89",
        "knownChapters": [chapter],
        "readChapters": [chapter],
        "baselineBlocks": {chapter: baseline},
        "baselineRevisions": {chapter: "0.88"},
    }
    blocks = [
        '<div class="reviewable-wrap" id="chapter-heading"><h1 data-anchor-id="chapter-a">Chapter A</h1></div>'
    ]
    for index, paragraph in enumerate(current_paragraphs):
        blocks.append(
            f'<div class="reviewable-wrap"><p data-anchor-id="paragraph-{index}">{paragraph}</p></div>'
        )
    html = (
        '<!doctype html><html><head><base href="http://designdocs.test/"></head>'
        '<body data-document-id="gdd" data-document-version="0.89" data-project-id="reading-progress-test">'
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
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({"saved": True, "path": "data/reviews/GDD.reading.json", "bytesWritten": 100}),
            )

        page.route("**/api/reading-progress", save_progress)
        page.route(
            "http://designdocs.test/fixture",
            lambda route: route.fulfill(status=200, content_type="text/html", body=html),
        )
        page.goto("http://designdocs.test/fixture", wait_until="domcontentloaded")
        page.add_script_tag(path=str(READING_SCRIPT))
        page.wait_for_function(
            "document.querySelector('#reading-status')?.textContent.includes('Reading progress saved')"
        )
        checked = page.locator(".chapter-read-control input").is_checked()
        heading_marked_edited = page.locator("#chapter-heading .revision-marker--e").count() == 1
        browser.close()
    return checked, heading_marked_edited, saves


def test_deleting_a_paragraph_unchecks_the_read_chapter_and_marks_its_heading():
    checked, heading_marked_edited, saves = _run_reading_fixture(
        current_paragraphs=["Keep this paragraph."],
        baseline_paragraphs=["Keep this paragraph.", "Deleted paragraph."],
    )
    assert not checked
    assert heading_marked_edited
    assert saves and saves[-1]["readChapters"] == []


def test_reordering_unchanged_paragraphs_unchecks_the_read_chapter():
    checked, heading_marked_edited, saves = _run_reading_fixture(
        current_paragraphs=["Second paragraph.", "First paragraph."],
        baseline_paragraphs=["First paragraph.", "Second paragraph."],
    )
    assert not checked
    assert heading_marked_edited
    assert saves and saves[-1]["readChapters"] == []


def test_gdd_non_repaintable_pixel_rule_has_a_matching_tdd_contract():
    gdd = GDD_SOURCE.read_text(encoding="utf-8")
    tdd = TDD_SOURCE.read_text(encoding="utf-8")
    assert "Неперекрашиваемый игровой пиксель" in gdd
    assert "EnemyOpacityBefore == 1" in tdd
    assert "EnemyPixelPaintCostUnits" in tdd
    assert "Очистительные выстрелы регулируются отдельно" in tdd
    assert "территориальная краска остаётся на месте" in gdd.lower()
    assert "территориальные капли остаются в мировых координатах" in gdd.lower()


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
    assert "territorial paint stays fixed" in scene["description"].lower()
    assert sorted(shape["x"] for shape in platforms) == [145, 865]
    assert sorted(shape["x"] for shape in territory_marks) == [255, 945]
    assert '<circle cx="255" cy="385"' in svg
    assert '<circle cx="945" cy="385"' in svg
    assert '<rect x="145" y="190"' in svg
    assert '<rect x="865" y="190"' in svg
