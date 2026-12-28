"""Browser smoke tests for the offline DesignDocs review editor and section navigation."""
from __future__ import annotations  # noqa: I001

import json
import os
import shutil
import sys
import tempfile
from importlib import import_module
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from playwright.sync_api import Error as PlaywrightError, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EDITOR_ROOT = ROOT / "editor"
sys.path.insert(0, str(EDITOR_ROOT / "tools"))
DATA = ROOT / "data"

PROJECT = json.loads((DATA / "project.json").read_text(encoding="utf-8"))
load_reviews = import_module("reviews.store").load_reviews
reading_store = import_module("reviews.reading")
load_reading_state = reading_store.load_reading_state
save_reading_events = reading_store.save_reading_events
PIXEL = "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGP8//8/AwMDEwMDAwMDAwAkBgMB/DXemwAAAABJRU5ErkJggg=="


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def inline_document(filename: str, capture_navigation: bool = False, translation_fixture: str | None = None,
                    replace_content: bool = False) -> str:
    """Inline runtime assets so the test needs neither a server nor network access."""
    path = DATA / filename
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    if translation_fixture:
        main = soup.select_one("#doc-content")
        fixture = BeautifulSoup(translation_fixture, "html.parser")
        if replace_content:
            main.clear()
        main.append(fixture)
    css_path = "../editor/assets/css/design-docs.css"
    css_link = soup.find("link", href=lambda value: bool(value) and urlparse(value).path == css_path)
    script_paths = [
        "../editor/assets/js/document-language.js",
        "../editor/assets/js/image-viewer.js",
        "../editor/assets/js/external-links.js",
        "../editor/assets/js/review-index.js",
        "../editor/assets/js/review-editor.js",
        "../editor/assets/js/reading-progress.js",
        "../editor/assets/js/parameter-controls.js",
        "../editor/assets/js/translation-context.js",
        "../editor/assets/js/translation-dom-adapter.js",
        "../editor/assets/js/translation-renderer.js",
        "../editor/assets/js/translation-table-dom.js",
        "../editor/assets/js/translation-cache.js",
        "../editor/assets/js/translation-ui.js",
    ]
    script_nodes = [
        soup.find("script", src=lambda value, expected=path: bool(value) and urlparse(value).path == expected)
        for path in script_paths
    ]
    require(css_link is not None and all(script_nodes), f"{filename}: missing editor assets")
    style = soup.new_tag("style")
    style.string = (EDITOR_ROOT / "assets/css/design-docs.css").read_text(encoding="utf-8")
    css_link.replace_with(style)
    for node in script_nodes:
        node.decompose()
    base = soup.new_tag("base", href=f"http://designdocs.test/data/{filename}")
    soup.head.insert(0, base)
    for relative_path in script_paths:
        inline_js = soup.new_tag("script")
        js_text = (EDITOR_ROOT / relative_path.replace("../editor/", "")).read_text(encoding="utf-8")
        if capture_navigation and relative_path.endswith("review-editor.js"):
            js_text = js_text.replace("window.location.assign(url.href);", "window.__lastNavigationUrl = url.href;")
        inline_js.string = js_text
        soup.body.append(inline_js)
    pixel_uri = "data:image/png;base64," + PIXEL
    for image in soup.find_all("img"):
        image["src"] = pixel_uri
    return "<!doctype html>\n" + str(soup)


def js_hash(value: str) -> str:
    h = 2166136261
    encoded = value.encode("utf-16-le", errors="surrogatepass")
    for index in range(0, len(encoded), 2):
        code_unit = encoded[index] | (encoded[index + 1] << 8)
        h ^= code_unit
        h = (h * 16777619) & 0xFFFFFFFF
    return f"{h:08x}"


def run() -> None:
    docs = {item["id"]: item for item in PROJECT["documents"]}
    require({"gdd", "tdd"}.issubset(docs), "Expected GDD and TDD in project manifest")
    doc_tail = PROJECT["documentVersion"].split(".")[-1]
    expected_release = f'{PROJECT["solutionVersion"]}.{PROJECT["editorVersion"]}.{doc_tail}'
    require(PROJECT["releaseVersion"] == expected_release, "Release version must be solution.editor.document")
    require(all(docs[key]["version"] == PROJECT["documentVersion"] for key in ("gdd", "tdd")),
            "GDD and TDD must share the document version")

    gdd_review = load_reviews(ROOT, PROJECT["projectId"], "gdd", docs["gdd"]["version"])
    gdd_store = DATA / "reviews" / "GDD"
    gdd_source_cards = [json.loads(path.read_text(encoding="utf-8")) for path in (gdd_store / "cards").glob("*.json")]
    gdd_source_changes = [json.loads(path.read_text(encoding="utf-8")) for path in (gdd_store / "changes").glob("*.json")]
    gdd_source_messages = [json.loads(path.read_text(encoding="utf-8")) for path in (gdd_store / "messages").glob("*.json")]
    gdd_deleted_ids = {event["patchId"] for event in gdd_source_changes if event.get("type") == "delete"}
    gdd_active_ids = {card["id"] for card in gdd_source_cards} - gdd_deleted_ids
    gdd_active_message_count = sum(message.get("patchId") in gdd_active_ids for message in gdd_source_messages)
    require({patch["id"] for patch in gdd_review} == gdd_active_ids,
            "Materialized GDD reviews must match the append-only active-card set")
    require(sum(len(patch.get("discussion", [])) for patch in gdd_review) == gdd_active_message_count,
            "Every discussion message for an active GDD review must survive materialization")
    gdd_open_count = sum(patch.get("status") == "open" for patch in gdd_review)
    gdd_closed_count = len(gdd_review) - gdd_open_count
    require(not (DATA / "reviews" / "GDD.json").exists()
            and not (DATA / "reviews" / "TDD.json").exists(),
            "Monolithic review snapshots must be removed")

    review = load_reviews(ROOT, PROJECT["projectId"], "tdd", docs["tdd"]["version"])
    tdd_store = DATA / "reviews" / "TDD"
    tdd_source_cards = [json.loads(path.read_text(encoding="utf-8")) for path in (tdd_store / "cards").glob("*.json")]
    tdd_source_changes = [json.loads(path.read_text(encoding="utf-8")) for path in (tdd_store / "changes").glob("*.json")]
    tdd_source_messages = [json.loads(path.read_text(encoding="utf-8")) for path in (tdd_store / "messages").glob("*.json")]
    tdd_deleted_ids = {event["patchId"] for event in tdd_source_changes if event.get("type") == "delete"}
    tdd_active_ids = {card["id"] for card in tdd_source_cards} - tdd_deleted_ids
    tdd_active_message_count = sum(message.get("patchId") in tdd_active_ids for message in tdd_source_messages)
    require({patch["id"] for patch in review} == tdd_active_ids,
            "Materialized TDD reviews must match the append-only active-card set")
    require(sum(len(patch.get("discussion", [])) for patch in review) == tdd_active_message_count,
            "Every discussion message for an active TDD review must survive materialization")
    require(all(patch.get("status") == "open" for patch in review), "TDD review statuses must remain open")
    require(all("anchorId" not in patch["target"] for patch in review),
            "Materialized review state must not store generated HTML anchors")
    initial_patch_count = len(review)
    initial_message_count = sum(len(patch.get("discussion", [])) for patch in review)

    browser_options = {"headless": True, "args": ["--no-sandbox"]}
    executable = os.environ.get("DESIGNDOCS_CHROMIUM")
    if not executable:
        executable = next((shutil.which(name) for name in ("chromium", "chromium-browser", "google-chrome")
                           if shutil.which(name)), None)
    if executable:
        browser_options["executable_path"] = executable

    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(**browser_options)
        except PlaywrightError as error:
            raise SystemExit("Chromium is unavailable. Install it with `python -m playwright install chromium` or set DESIGNDOCS_CHROMIUM.\n" + str(error))

        context = browser.new_context(viewport={"width": 1440, "height": 1100}, accept_downloads=True)
        reading_saves = []
        reading_temp = tempfile.TemporaryDirectory(prefix="designdocs-reading-test-")
        reading_root = Path(reading_temp.name)
        shutil.copytree(DATA / "reviews" / "GDD.reading", reading_root / "data" / "reviews" / "GDD.reading")

        def save_reading(route):
            payload = json.loads(route.request.post_data or "{}")
            reading_saves.append(payload)
            result = save_reading_events(reading_root, payload, PROJECT["projectId"], "gdd", docs["gdd"]["version"])
            route.fulfill(status=200, content_type="application/json", body=json.dumps(result))

        context.route("**/api/reading-progress", save_reading)
        context.add_init_script("""(() => {
          Object.defineProperty(Navigator.prototype, 'clipboard', {
            configurable: true,
            get: () => ({ writeText: async value => { window.__copiedReviewJson = value; } })
          });
        })();""")
        page = context.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))

        index = BeautifulSoup((ROOT / "index.html").read_text(encoding="utf-8"), "html.parser")
        redirect = index.find("meta", attrs={"http-equiv": "refresh"})
        require(redirect is not None and "data/GDD.html" in redirect.get("content", ""),
                "Root index.html must redirect to data/GDD.html")
        require(index.find("a", href="data/GDD.html") is not None, "Root index.html needs a fallback GDD link")

        page.set_content(inline_document("GDD.html"), wait_until="domcontentloaded")
        for document_name in ("GDD.html", "TDD.html"):
            document_soup = BeautifulSoup((DATA / document_name).read_text(encoding="utf-8"), "html.parser")
            misplaced_figures = []
            for figure in document_soup.select("#doc-content p.figure-image"):
                wrapper = figure.find_parent("div", class_="reviewable-wrap")
                previous = wrapper.find_previous_sibling() if wrapper else None
                if previous is None or previous.select_one("p") is None:
                    image = figure.find("img")
                    misplaced_figures.append(image.get("src", "(unknown image)") if image else "(missing image)")
            require(not misplaced_figures,
                    f"{document_name} illustrations must follow an explanatory paragraph, not a table or heading: {misplaced_figures}")
        version_label = page.locator("#workspace-version").inner_text()
        require(f'Release {PROJECT["releaseVersion"]}' in version_label
                and f'Solution {PROJECT["solutionVersion"]}' in version_label
                and f'Aeo DesignFlow {PROJECT["editorVersion"]}' in version_label
                and f'GDD {docs["gdd"]["version"]}' in version_label,
                f"Toolbar does not display all release components: {version_label}")
        require(page.locator(".brand-block #document-nav").count() == 1,
                "Document navigation should share the compact brand row")
        require(page.locator("#save-reviews").inner_text().strip() == "Save to project",
                "The persistent review-save action must be clearly labelled")
        for width in (1440, 1280, 1180, 1061, 1060, 980, 900, 768, 681, 680, 480, 390):
            page.set_viewport_size({"width": width, "height": 1100})
            toolbar_metrics = page.evaluate("""() => {
                const toolbar = document.querySelector(".app-toolbar");
                const bounds = toolbar.getBoundingClientRect();
                const selectors = [".brand-block", ".language-switch-wrap", ".toolbar-actions"];
                const rects = selectors.map(selector => {
                    const rect = document.querySelector(selector).getBoundingClientRect();
                    return {left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom};
                });
                const overlaps = [];
                for (let i = 0; i < rects.length; i++) {
                    for (let j = i + 1; j < rects.length; j++) {
                        const a = rects[i], b = rects[j];
                        if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1
                            && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1) {
                            overlaps.push([i, j]);
                        }
                    }
                }
                const buttons = [...toolbar.querySelectorAll(".toolbar-actions button")]
                    .map(node => node.getBoundingClientRect());
                for (let i = 0; i < buttons.length; i++) {
                    for (let j = i + 1; j < buttons.length; j++) {
                        const a = buttons[i], b = buttons[j];
                        if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1
                            && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1) {
                            overlaps.push(["button", i, j]);
                        }
                    }
                }
                return {
                    overlaps,
                    buttonCount: buttons.length,
                    overflow: toolbar.scrollWidth > toolbar.clientWidth + 1,
                    outOfBounds: rects.some(rect => rect.left < bounds.left - 1 || rect.right > bounds.right + 1)
                };
            }""")
            require(toolbar_metrics["buttonCount"] > 0 and not toolbar_metrics["overlaps"]
                    and not toolbar_metrics["overflow"] and not toolbar_metrics["outOfBounds"],
                    f"Toolbar overlaps or overflows at {width}px: {toolbar_metrics}")
        page.set_viewport_size({"width": 1440, "height": 1100})
        require(page.locator("#review-mode-toggle").count() == 0, "Obsolete edit-mode control is still present")
        require(page.locator("#translation-status").is_visible(), "Translation status must remain visible while controls are collapsed")
        require(page.locator("#translation-all").count() == 1, "One document-wide translation action is missing")
        require(page.locator("#translation-toolbar").is_hidden(), "Translation controls must start collapsed under the menu button")
        page.locator("#translation-menu-toggle").click()
        require(page.locator("#translation-toolbar").is_visible(), "Translation menu button did not reveal the controls")
        page.locator("#translation-menu-toggle").click()
        require(page.locator("#translation-toolbar").is_hidden(), "Translation menu button did not collapse the controls")

        parameter_table = page.locator(".doc-table.table-parameters").first
        require(parameter_table.count() > 0, "GDD tester-parameter tables are missing")
        require(page.locator(".parameter-controls").count() >= 1, "Numeric parameter tables must expose local slider previews")
        require(page.locator(".parameter-control input[type=range]").count() >= 1, "No numeric parameter slider was generated")
        first_slider = page.locator(".parameter-control input[type=range]").first
        slider_default = first_slider.input_value()
        slider_max = first_slider.get_attribute("max")
        first_slider.evaluate("(node, value) => { node.value = value; node.dispatchEvent(new Event('input', { bubbles: true })); }", slider_max)
        require(page.locator(".parameter-control output").first.inner_text() != "",
                "Moving a parameter slider must update its visible value")
        page.locator(".parameter-controls-reset").first.click()
        require(first_slider.input_value() == slider_default, "Reset previews must restore the table default")
        require(page.locator(".table-read-control").count() > 0,
                "GDD chapter tables must expose table-level reading checkboxes")
        require(page.locator(".table-row-read-control").count() > 0,
                "GDD chapter tables must expose independent row reading checkboxes")
        target_table_data = page.evaluate("""() => {
          const root = document.querySelector("#doc-content");
          for (const heading of root.querySelectorAll("h1")) {
            let current = heading.closest(".reviewable-wrap")?.nextElementSibling;
            const wrappers = [];
            while (current && !current.querySelector("h1")) {
              if (current.matches(".table-reviewable-wrap")) wrappers.push(current);
              current = current.nextElementSibling;
            }
            if (wrappers.length) {
              return {
                title: heading.textContent.trim(),
                indexes: wrappers.map(wrapper => [...root.querySelectorAll(".table-reviewable-wrap")].indexOf(wrapper))
              };
            }
          }
          return { title: null, indexes: [] };
        }""")
        target_table_indexes = target_table_data["indexes"]
        target_chapter_title = target_table_data["title"]
        require(target_table_indexes,
                "A chapter with a reviewable table must expose table and row reading controls")
        target_table_rows_total = 0
        for table_index in target_table_indexes:
            table_wrapper = page.locator("#doc-content .table-reviewable-wrap").nth(table_index)
            table_label = table_wrapper.locator(":scope > .table-read-control")
            chapter_table = table_wrapper.locator(":scope > .table-scroll > table")
            require(table_label.count() == 1 and table_label.is_visible(),
                    "Each canvas-result table must show a visible table-level read checkbox")
            source_rows = chapter_table.locator("tr[data-anchor-type='table-row'][data-anchor-id]")
            row_inputs = source_rows.locator(".table-row-read-control input[type=checkbox]")
            table_count = chapter_table.count()
            source_row_count = source_rows.count()
            row_checkbox_count = row_inputs.count()
            require(table_count == 1 and row_checkbox_count == source_row_count,
                    f"Every source row in each canvas-result table must have its own read checkbox "
                    f"(table index {table_index}: tables={table_count}, source rows={source_row_count}, checkboxes={row_checkbox_count})")
            target_table_rows_total += row_inputs.count()
            require(row_inputs.evaluate_all("nodes => nodes.every(node => { const rect = node.getBoundingClientRect(); const style = getComputedStyle(node); return rect.width > 0 && rect.height > 0 && style.visibility !== \"hidden\" && style.display !== \"none\"; })"),
                    "Every canvas-result row checkbox must be visibly rendered")
            last_row_checked = row_inputs.nth(row_inputs.count() - 1).is_checked()
            require(table_label.locator("input").is_checked() == last_row_checked,
                    "Table-level checkbox must match the read-through state of its last row")
            table_label.locator("input").check()
            require(row_inputs.evaluate_all("nodes => nodes.filter(node => node.checked).length") == row_inputs.count(),
                    "Canvas-result table checkbox must mark every row as read")
            row_inputs.first.uncheck()
            require(not table_label.locator("input").is_checked(),
                    "Unchecking a canvas-result row must clear its table checkbox")
            row_inputs.last.check()
            require(table_label.locator("input").is_checked(),
                    "Restoring the last unread row must restore the table-level checkbox")
            require(row_inputs.evaluate_all("nodes => nodes.filter(node => node.checked).length") == row_inputs.count(),
                    "Canvas-result table checkbox must restore all row confirmations")
        page.wait_for_load_state("networkidle")
        saved_canvas_state = load_reading_state(reading_root, PROJECT["projectId"], "gdd", docs["gdd"]["version"])
        saved_canvas_rows = saved_canvas_state["readBlocks"].get(target_chapter_title, [])
        require(len(saved_canvas_rows) == target_table_rows_total,
                "Table-row confirmations must persist to the canonical reading state")
        print("PASS: chapter tables expose visible, synchronized, persistent table and row read controls")
        column_widths = parameter_table.locator("colgroup col").evaluate_all(
            "columns => columns.map(column => column.getBoundingClientRect().width)"
        )
        require(len(column_widths) == 9, "Tester-parameter tables must have nine columns")
        require(column_widths[7] > column_widths[2] * 2
                and column_widths[8] > column_widths[3] * 2,
                "Effect and tuning columns must be wider than compact metadata columns")
        parameter_key_metrics = page.locator(".doc-table.table-parameters td:nth-child(2) code").evaluate_all("""nodes => {
            const candidates = nodes.map(code => ({
              code,
              text: code.textContent,
              parts: code.querySelectorAll(".camel-part").length
            })).filter(item => item.parts > 1).sort((left, right) => right.text.length - left.text.length);
            const code = candidates[0]?.code;
            if (!code) return null;
            return {
              text: code.textContent,
              parts: code.querySelectorAll(".camel-part").length,
              whiteSpace: getComputedStyle(code).whiteSpace,
              rectCount: code.getClientRects().length,
              codeWidth: code.getBoundingClientRect().width,
              cellWidth: code.closest("td").getBoundingClientRect().width
            };
        }""")
        require(parameter_key_metrics is not None and parameter_key_metrics["parts"] > 1,
                "At least one CamelCase JSON key must expose visual word boundaries")
        require(parameter_key_metrics["whiteSpace"] == "nowrap"
                and parameter_key_metrics["rectCount"] == 1
                and parameter_key_metrics["codeWidth"] <= parameter_key_metrics["cellWidth"] + 1,
                f"Long JSON keys must stay on one line inside a content-sized cell: {parameter_key_metrics}")
        unit_hyphenation = page.locator(".doc-table.table-parameters tbody tr td:nth-child(3)").first.evaluate(
            "cell => ({ language: document.documentElement.lang, hyphens: getComputedStyle(cell).hyphens })")
        require(unit_hyphenation["language"] == "ru" and unit_hyphenation["hyphens"] == "auto",
                f"Russian parameter units must use browser hyphenation: {unit_hyphenation}")
        effect_cell = parameter_table.locator("tbody tr").first.locator("td").nth(7)
        effect_wrapping = effect_cell.evaluate("""cell => ({
            language: document.documentElement.lang,
            hyphens: getComputedStyle(cell).hyphens,
            overflowWrap: getComputedStyle(cell).overflowWrap,
            clientWidth: cell.clientWidth,
            scrollWidth: cell.scrollWidth,
            textLength: cell.textContent.trim().length
        })""")
        require(effect_wrapping["language"] == "ru"
                and effect_wrapping["hyphens"] == "auto"
                and effect_wrapping["overflowWrap"] in ("break-word", "anywhere")
                and effect_wrapping["textLength"] > 30
                and effect_wrapping["scrollWidth"] <= effect_wrapping["clientWidth"] + 1,
                f"Long Russian tester-effect descriptions must wrap inside their cells: {effect_wrapping}")
        figure_layout = page.evaluate("""() => {
          const image = [...document.querySelectorAll("#doc-content p.figure-image")].find(candidate => {
            const wrapper = candidate.closest(".reviewable-wrap");
            return Boolean(wrapper?.nextElementSibling?.querySelector("p.figure-caption"));
          });
          const wrapper = image?.closest(".reviewable-wrap");
          const caption = wrapper?.nextElementSibling?.querySelector("p.figure-caption");
          if (!image || !caption) return null;
          const imageStyle = getComputedStyle(image);
          const captionStyle = getComputedStyle(caption);
          return { imageMarginBottom: parseFloat(imageStyle.marginBottom), captionMarginTop: captionStyle.marginTop,
                   captionMarginBottom: parseFloat(captionStyle.marginBottom),
                   captionFontSize: parseFloat(captionStyle.fontSize), bodyFontSize: parseFloat(getComputedStyle(document.body).fontSize),
                   captionColor: captionStyle.color };
        }""")
        require(figure_layout is not None and figure_layout["imageMarginBottom"] <= 2
                and figure_layout["captionMarginTop"] == "0px"
                and figure_layout["captionFontSize"] < figure_layout["bodyFontSize"]
                and figure_layout["captionMarginBottom"] >= figure_layout["bodyFontSize"] * 1.2,
                f"Figure captions must stay close to their image and remain visually secondary: {figure_layout}")
        desktop_table_metrics = parameter_table.evaluate("""table => {
            const wrapper = table.closest(".table-scroll");
            return wrapper && {
                clientWidth: wrapper.clientWidth,
                scrollWidth: wrapper.scrollWidth,
                tableWidth: table.getBoundingClientRect().width
            };
        }""")
        require(desktop_table_metrics is not None
                and desktop_table_metrics["scrollWidth"] >= desktop_table_metrics["clientWidth"],
                "Parameter tables must use their own horizontal scroll container")
        page.set_viewport_size({"width": 390, "height": 1100})
        mobile_table_metrics = parameter_table.evaluate("""table => {
            const wrapper = table.closest(".table-scroll");
            return wrapper && {
                clientWidth: wrapper.clientWidth,
                scrollWidth: wrapper.scrollWidth,
                documentWidth: document.documentElement.scrollWidth
            };
        }""")
        require(mobile_table_metrics is not None
                and mobile_table_metrics["scrollWidth"] > mobile_table_metrics["clientWidth"],
                "Narrow screens must scroll the parameter table inside its wrapper")
        require(mobile_table_metrics["documentWidth"] <= 390,
                "A wide parameter table must not create page-wide mobile overflow")
        page.set_viewport_size({"width": 1440, "height": 1100})
        gdd_binding_summary = page.evaluate("""() => {
            const seed = JSON.parse(document.querySelector("#review-seed").textContent || "[]");
            const patches = Array.isArray(seed) ? seed : (seed.patches || []);
            const root = document.querySelector("#doc-content");
            const clean = (value, limit = 900) => String(value ?? "").replace(/\\s+/g, " ").trim().slice(0, limit);
            const index = window.DesignDocsReviewIndex.create(root, clean);
            const open = patches.filter(patch => patch.status === "open");
            const results = open.map(patch => window.DesignDocsReviewIndex.resolve(patch, index));
            return {
                total: patches.length,
                open: open.length,
                closed: patches.length - open.length,
                linked: results.filter(result => result?.linked).length,
                unlinked: results.filter(result => !result?.linked).length,
                unlinkedIds: open.filter((patch, index) => !results[index]?.linked).map(patch => patch.id)
            };
        }""")
        require(gdd_binding_summary["total"] == gdd_open_count + gdd_closed_count
                and gdd_binding_summary["open"] == gdd_open_count
                and gdd_binding_summary["closed"] == gdd_closed_count
                and gdd_binding_summary["linked"] == gdd_open_count
                and gdd_binding_summary["unlinked"] == 0,
                f"All open GDD discussions must resolve to their block or chapter: {gdd_binding_summary}")
        page.set_viewport_size({"width": 1920, "height": 1100})
        page.locator("#review-panel-toggle").click()
        page.locator(".review-sidebar.is-open").wait_for(state="visible")
        page.wait_for_timeout(220)
        page.locator(".review-card").first.wait_for()
        sidebar_layout = page.evaluate("""() => {
            const documentBox = document.querySelector(".document-layout").getBoundingClientRect();
            const sidebarBox = document.querySelector(".review-sidebar").getBoundingClientRect();
            return { documentRight: documentBox.right, sidebarLeft: sidebarBox.left,
                     gap: sidebarBox.left - documentBox.right, documentWidth: documentBox.width };
        }""")
        require(sidebar_layout["gap"] <= 26 and sidebar_layout["documentWidth"] > 1120,
                f"Wide review layout must use available width instead of leaving a large blank gap: {sidebar_layout}")
        require(page.locator("#review-linked-count").inner_text() == str(gdd_open_count)
                and page.locator("#review-unlinked-count").inner_text() == "0"
                and page.locator("#review-closed-count").inner_text() == str(gdd_closed_count),
                "The GDD review panel must preserve every linked, unlinked, and closed discussion")
        print(f"PASS: GDD review bindings: {gdd_open_count} linked; 0 unlinked; {gdd_closed_count} closed")
        page.locator("#review-panel-toggle").click()
        page.set_viewport_size({"width": 1440, "height": 1100})
        require(page.locator(".chapter-read-control").count() == page.locator("#doc-content h1").count(), "Every chapter must have a read checkbox")
        require(page.locator(".revision-marker--e").count() > 0, "Edited blocks in previously read chapters must receive E markers")
        require(page.locator(".revision-marker--n").count() > 0, "New paragraphs or table rows in previously read chapters must receive N markers")
        require(reading_saves, "Changes to read status must be persisted to the project")
        first_table_label = page.locator(".table-read-control").first
        first_table = first_table_label.locator("xpath=..").locator(".doc-table")
        require(first_table.count() == 1, "Table-level reading control must wrap its table")
        row_control_count = first_table.locator(".table-row-read-control input").count()
        require(row_control_count > 0, "Chapter table must expose independent row reading checkboxes")
        first_table_label.locator("input").check()
        require(first_table.locator(".table-row-read-control input:checked").count()
                == row_control_count, "Table checkbox must confirm every row control")
        first_table.locator(".table-row-read-control input").first.uncheck()
        require(not first_table_label.locator("input").is_checked(),
                "Unchecking one row must clear the table-level checkbox")
        first_table.locator(".table-row-read-control input").last.check()
        page.wait_for_load_state("networkidle")
        saved_reading_events = [event for payload in reading_saves for event in payload.get("events", [])]
        require(any(event.get("type") == "block" and event.get("read") is True
                    for event in saved_reading_events),
                "Table-row confirmations must persist as independent reading events")
        beacon = page.evaluate("""() => {
          const sent = [];
          Object.defineProperty(navigator, 'sendBeacon', { configurable: true,
            value: (url, body) => { sent.push({ url, size: body.size }); return true; } });
          window.dispatchEvent(new Event('pagehide'));
          return sent;
        }""")
        require(any(item["url"] == "/api/reading-progress" and item["size"] > 0 for item in beacon),
                "Page exit must flush a final reading-progress recovery beacon")
        page.wait_for_function("document.querySelectorAll('#doc-content [data-translation-target]').length === document.querySelectorAll('.translation-trigger').length")
        require(page.locator(".translation-trigger").count() == page.locator("#doc-content [data-translation-target]").count(), "Every translatable block must have a persistent per-block translation action")
        image = page.locator("#doc-content img[data-image-zoom='true']").first
        require(image.count() == 1, "Document images must be zoomable by default")
        image.evaluate("el => { el.loading = 'eager'; }")
        image.scroll_into_view_if_needed()
        page.wait_for_function("document.querySelector('#doc-content img[data-image-zoom]')?.naturalWidth > 0")
        image.click()
        require(page.locator("#image-lightbox[open]").count() == 1, "Clicking a document image did not open its lightbox")
        page.locator("#image-lightbox .image-lightbox-close").click()
        external_link = page.locator("#doc-content a[href^='http']").first
        if external_link.count():
            require(external_link.get_attribute("target") == "_blank", "External links must retain native navigation and open safely")
        print("PASS: root index, release versions, one document-wide translation action, image zoom and native links")

        page.set_content(inline_document("TDD.html"), wait_until="domcontentloaded")
        require(page.locator("table[data-translation-target]").count() > 0,
                "TDD tables are not marked as translation units")
        require(page.locator("#translation-all").count() == 1,
                "TDD document-wide translation action is missing")
        require(page.locator("#import-reviews").count() == 0 and page.locator("#review-import-file").count() == 0,
                "The obsolete AI-response import control must be removed")
        page.locator("#review-panel-toggle").click()
        page.locator(".review-card").first.wait_for()
        require(page.locator(".review-card").count() == initial_patch_count, "Saved review state lost patches")
        require(page.locator(".review-card .review-message").count() == initial_message_count,
                "Saved discussion history is incomplete")
        require(page.locator(".review-annotation").count() == initial_patch_count,
                "Every review note must appear inline")
        mapping_probe = page.evaluate("""() => {
          const root = document.getElementById('doc-content');
          const heading = root.querySelector('h1[data-anchor-id]');
          const paragraph = root.querySelector('p[data-anchor-id]');
          const clean = (value) => String(value || '').replace(/\\s+/g, ' ').trim();
          let fullScans = 0;
          const nativeQuery = root.querySelectorAll.bind(root);
          root.querySelectorAll = (selector) => { fullScans += 1; return nativeQuery(selector); };
          const index = window.DesignDocsReviewIndex.create(root, (value) => clean(value).slice(0, 180));
          const patch = { status: 'open', target: {
            chapterTitle: clean(heading.innerText), paragraphNumber: 1,
            blockText: clean(paragraph.innerText), blockHash: window.DesignDocsReviewIndex.hashText(paragraph.innerText),
            blockType: 'paragraph', selectedText: ''
          }};
          let linked = 0;
          for (let i = 0; i < 1000; i++) {
            if (window.DesignDocsReviewIndex.resolve(patch, index)?.linked) linked += 1;
          }
          const row = root.querySelector('tr[data-anchor-id]');
          const rowChapter = row ? index.chapterByNode.get(row) : null;
          const rowPatch = { status: 'open', target: {
            chapterTitle: rowChapter?.title || '', blockText: clean(row?.innerText),
            blockHash: window.DesignDocsReviewIndex.hashText(row?.innerText), blockType: 'table-row'
          }};
          const rowResult = window.DesignDocsReviewIndex.resolve(rowPatch, index);
          const imageParagraph = root.querySelector('p[data-anchor-id]:has(img[alt])');
          const imageText = window.DesignDocsReviewIndex.blockText(imageParagraph);
          const imagePatch = { status: 'open', target: {
            chapterTitle: index.chapterByNode.get(imageParagraph)?.title || '',
            blockText: clean(imageText), blockHash: window.DesignDocsReviewIndex.hashText(imageText), blockType: 'paragraph'
          }};
          const imageResult = window.DesignDocsReviewIndex.resolve(imagePatch, index);
          const changed = window.DesignDocsReviewIndex.resolve({ ...patch, target: {
            ...patch.target, blockText: 'Изменённый абзац', blockHash: window.DesignDocsReviewIndex.hashText('Изменённый абзац')
          }}, index);
          const empty = window.DesignDocsReviewIndex.resolve({ status: 'open', target: {
            chapterTitle: clean(heading.innerText), paragraphNumber: 1, blockText: '', blockHash: ''
          }}, index);
          const closed = window.DesignDocsReviewIndex.resolve({ ...patch, status: 'accepted' }, index);
          return { fullScans, linked, rowAnchored: rowResult?.anchor === row,
            imageAnchored: imageResult?.anchor === imageParagraph,
            changedFallsBackToHeading: changed?.anchor === heading,
            emptyFallsBackToHeading: empty?.anchor === heading, closedIsUnmapped: closed === null };
        }""")
        require(mapping_probe["fullScans"] == 1 and mapping_probe["linked"] == 1000
                and mapping_probe["rowAnchored"] and mapping_probe["imageAnchored"] and mapping_probe["changedFallsBackToHeading"]
                and mapping_probe["emptyFallsBackToHeading"]
                and mapping_probe["closedIsUnmapped"],
                "Review matching must use block hashes for paragraphs/table rows, fall back to the chapter after edits, and skip closed discussions")
        print("PASS: one document index for 1,000 review lookups; closed items bypass matching")
        require(page.locator("#review-linked-count").inner_text() == str(initial_patch_count)
                and page.locator("#review-unlinked-count").inner_text() == "0",
                "Archived discussions must be resolved into the linked list at startup")
        require(page.locator("#review-open-only").is_checked(), "Open-only review filter must be a boolean enabled by default")
        first_patch_id = review[0]["id"]
        first_status = page.locator(f'.review-card[data-patch-id="{first_patch_id}"] select').first
        first_status.select_option("accepted")
        page.wait_for_function(f"document.querySelector('#review-linked-count')?.textContent === '{initial_patch_count - 1}'")
        page.locator("#review-open-only").uncheck()
        require(page.locator("#review-linked-count").inner_text() == str(initial_patch_count - 1)
                and page.locator("#review-closed-count").inner_text() == "1",
                "Closed discussions must remain visible without being remapped")
        page.locator('#review-closed-group summary').click()
        closed_location = page.locator(
            f'#review-closed-list .review-card[data-patch-id="{first_patch_id}"] .review-location')
        require(closed_location.evaluate(
            "element => element.tagName === 'DIV' && !element.hasAttribute('data-anchor-id')"),
            "Closed discussions must render as static, unlinked locations")
        page.locator(f'#review-closed-list .review-card[data-patch-id="{first_patch_id}"] select').select_option("open")
        page.wait_for_function(f"document.querySelector('#review-linked-count')?.textContent === '{initial_patch_count}'")
        page.locator("#review-open-only").check()
        dynamic_index = page.locator("#doc-content p[data-anchor-id]").first
        require(dynamic_index.get_attribute("data-chapter-number") is not None
                and dynamic_index.get_attribute("data-paragraph-number") is not None,
                "Chapter and paragraph indices must be generated dynamically")
        require(page.locator(".review-annotation--correction").count() >= 1,
                "AI-assigned correction categories are missing")
        review_location = page.locator(".review-card .review-location").first.inner_text().strip()
        require(page.locator("#doc-content .review-targeted").count() > 0 and review_location,
                "A discussion must resolve to a current document block and display its dynamic location")
        require(page.locator(".review-annotation-quote").first.evaluate("el => getComputedStyle(el).paddingLeft") != "0px",
                "Inline annotation quote needs a visible left inset")
        print(f"PASS: review display, {initial_patch_count} inline notes, preserved {initial_message_count}-message history")
        page.locator("#review-panel-toggle").click()

        page.evaluate("""() => {
          window.__reviewCommentedAnchors = [];
          window.addEventListener('design-docs-review-commented', event => {
            window.__reviewCommentedAnchors.push(event.detail?.anchorId || null);
          });
        }""")
        first_patch_card = page.locator(".review-card").first
        first_reply = first_patch_card.locator(".review-reply textarea")
        first_reply.fill("Browser test reply via Ctrl+Enter.")
        first_reply.press("Control+Enter")
        current_messages = initial_message_count + 1
        require(page.locator(".review-card .review-message").count() == current_messages,
                "Ctrl+Enter did not add a discussion reply")
        reply_anchor = first_patch_card.locator(".review-location").get_attribute("data-anchor-id")
        require(bool(reply_anchor) and page.evaluate("window.__reviewCommentedAnchors.at(-1)") == reply_anchor,
                "A discussion reply must mark reading progress through its linked review anchor")

        interactive_anchor = page.locator('.reviewable-wrap[data-review-anchor]').first.get_attribute('data-review-anchor')
        require(bool(interactive_anchor), "The current document needs at least one reviewable block")
        add_button = page.locator(f'button[data-add-review="{interactive_anchor}"]')
        review_wrapper = page.locator(f'.reviewable-wrap[data-review-anchor="{interactive_anchor}"]')
        review_wrapper.hover()
        require(add_button.evaluate("el => getComputedStyle(el).visibility") == "visible",
                "The plus button must appear on hover without an edit mode")
        wrapper_box = review_wrapper.bounding_box()
        require(wrapper_box is not None, "Reviewable block has no position")
        page.mouse.move(wrapper_box["x"] - 20, wrapper_box["y"] + 12)
        require(add_button.evaluate("el => getComputedStyle(el).visibility") == "visible",
                "The plus button must remain visible when the pointer enters the left gutter")
        add_button.click()
        form = page.locator(".review-inline-form")
        require(form.count() == 1 and form.locator("textarea").count() == 1,
                "Inline review form must contain exactly one text input")
        review_textarea_min_height = form.locator("textarea").evaluate("el => parseFloat(getComputedStyle(el).minHeight)")
        require(review_textarea_min_height >= 120,
                f"Inline review field must leave enough room for a detailed description: {review_textarea_min_height}")
        require(page.locator(".review-selection-target").count() == 1,
                "The last-clicked paragraph must be highlighted while the inline review is open")
        require(form.locator(".review-type-button").count() == 0,
                "User should not be asked to choose a review category")
        form.locator("textarea").fill("Browser test inline review via Ctrl+Enter.")
        form.locator("textarea").press("Control+Enter")
        current_patch_count = initial_patch_count + 1
        require(page.locator(".review-card").count() == current_patch_count
                and page.locator(".review-annotation").count() == current_patch_count,
                "Ctrl+Enter did not create an inline review")
        require(page.evaluate("window.__reviewCommentedAnchors.at(-1)") == interactive_anchor,
                "Creating a review must mark reading progress through its target anchor")
        print("PASS: hover-only plus button, one-field inline form, AI-owned category selection, Ctrl+Enter")

        formula = page.locator(".math-equation math").first
        if formula.count():
            formula_size = formula.evaluate("el => parseFloat(getComputedStyle(el).fontSize)")
            parent_size = formula.evaluate("el => parseFloat(getComputedStyle(el.parentElement).fontSize)")
            require(formula_size >= parent_size * 2.9, "Block formulas must render at approximately three times the body size")
        source_link = page.locator('#doc-content a.source-reference-link[href^="http"]')
        if source_link.count():
            require(source_link.first.get_attribute("target") == "_blank",
                    "External source citations must be clickable links opening in a new tab")

        # Select a real text node in this project's document instead of relying on Klawing IDs.
        selected = page.evaluate("""() => {
          const paragraphs = [...document.querySelectorAll('#doc-content p[data-anchor-id]')];
          for (const target of paragraphs) {
            const walker = document.createTreeWalker(target, NodeFilter.SHOW_TEXT);
            let node;
            while ((node = walker.nextNode())) {
              const start = 0;
              const length = Math.min(22, node.textContent.trim().length);
              if (length < 10) continue;
              const range = document.createRange();
              range.setStart(node, start); range.setEnd(node, start + length);
              const selection = window.getSelection();
              selection.removeAllRanges(); selection.addRange(range);
              return {anchor: target.dataset.anchorId, text: selection.toString()};
            }
          }
          throw new Error('No selectable paragraph text found');
        }""")
        selected_text = selected["text"]
        require(selected_text, "Browser could not select text in the target paragraph")
        page.locator("#add-selection-review").click()
        selection_form = page.locator(".review-inline-form")
        require(selection_form.count() == 1, "Selected-text review form did not open")
        require(page.locator(".review-selection-target").count() == 1,
                "Selected text target must remain visually highlighted")
        has_highlight = page.evaluate("CSS.highlights ? CSS.highlights.has('design-doc-pending-selection') : false")
        require(has_highlight, "Selected text must use a dedicated browser highlight layer")
        selection_form.locator("textarea").fill("Browser test selected-text review.")
        selection_form.locator("textarea").press("Control+Enter")
        current_patch_count += 1
        require(page.locator(".review-card").count() == current_patch_count,
                "Selected-text review was not created")
        print("PASS: selected-text highlight persists through inline form and submission")

        page.locator("#copy-reviews").click()
        page.wait_for_function("typeof window.__copiedReviewJson === 'string'")
        copied = json.loads(page.evaluate("window.__copiedReviewJson"))
        require(copied["format"] == "designdocs-review-exchange" and copied["schemaVersion"] == 1,
                "Clipboard exchange has the wrong compact schema")
        require(copied["documentVersion"] == docs["tdd"]["version"], "Clipboard exchange lost documentVersion")
        require(len(copied["patches"]) == current_patch_count, "Clipboard exchange omitted open discussions")
        last_patch = copied["patches"][-1]
        require(last_patch["target"]["selectedText"] == selected_text, "Selected text context was not exported")
        require("anchorId" not in last_patch["target"] and "projectId" not in last_patch,
                "AI exchange must omit generated and repeated metadata")
        require(page.locator("#export-reviews").count() == 0 and page.locator("#export-reviews-md").count() == 0,
                "Redundant review file/Markdown export controls must be removed")

        require(page.locator("#copy-reviews").count() == 1, "The open-review copy action should remain available")
        require(page.locator("#import-reviews").count() == 0, "AI-response import must stay removed")
        print("PASS: compact review export; AI responses are now incorporated directly into canonical documents")

        save_requests = []
        page.route("**/api/reviews", lambda route: (save_requests.append(json.loads(route.request.post_data or "{}")),
                   route.fulfill(status=200, content_type="application/json", body=json.dumps({"saved": True, "path": "data/reviews/TDD/", "patchCount": current_patch_count, "stateHash": "mock-state-hash", "elapsedMs": 4.2, "recordsAdded": len(save_requests[-1].get("events", []))}))))
        page.locator("#save-reviews").click()
        page.wait_for_function("document.querySelector('#project-status')?.textContent.includes('Saved')")
        saved = save_requests[0]
        require(saved["format"] == "designdocs-review-events" and saved["schemaVersion"] == 1
                and any(event.get("type") == "create" for event in saved["events"]),
                "Save to project must persist only independent review changes")
        require(all("anchorId" not in event.get("target", {}) for event in saved["events"]
                    if event.get("type") in {"create", "target"}),
                "Saved review events must omit generated anchors")
        first_review = page.locator(".review-card").first
        first_review.locator(".review-reply textarea").fill("Autosave regression message")
        autosave_count = len(save_requests)
        first_review.locator(".review-reply button[type=submit]").click()
        page.wait_for_timeout(900)
        require(len(save_requests) > autosave_count, "A new discussion message must trigger project autosave")
        require(any(event.get("type") == "message" and event.get("message", {}).get("text") == "Autosave regression message"
                    for request in save_requests for event in request.get("events", [])),
                "Review discussion edits must auto-save as independent message records")
        first_review.locator(".review-reply textarea").fill("Page-exit recovery message.")
        first_review.locator(".review-reply button[type=submit]").click()
        review_beacons = page.evaluate("""() => {
          const sent = [];
          Object.defineProperty(navigator, 'sendBeacon', { configurable: true,
            value: (url, body) => { sent.push({ url, size: body.size }); return true; } });
          window.dispatchEvent(new Event('pagehide'));
          return sent;
        }""")
        require(any(item["url"] == "/api/reviews" and item["size"] > 0 for item in review_beacons),
                "Page exit must flush a final review recovery beacon")
        print("PASS: review auto-save, exit recovery beacon, and atomic project-save API")

        navigation_page = context.new_page()
        navigation_page.on("pageerror", lambda error: page_errors.append(str(error)))
        navigation_page.set_content(inline_document("GDD.html", capture_navigation=True), wait_until="domcontentloaded")
        document_tab = navigation_page.locator('#document-nav a[data-doc-link="tdd"]')
        require(document_tab.count() == 1 and document_tab.get_attribute("href"),
                "TDD tab must be a real document link")
        tab_navigation = document_tab.evaluate("""el => {
          const resolved = new URL(el.getAttribute('href'), document.baseURI);
          const nativeAnchor = el.tagName === 'A' && !el.hasAttribute('onclick') && !el.hasAttribute('target');
          let defaultPrevented = null;
          el.addEventListener('click', event => {
            defaultPrevented = event.defaultPrevented;
            event.preventDefault(); // The test harness blocks browser navigation; inspect the native target instead.
          }, { once: true, capture: true });
          el.click();
          return { path: resolved.pathname, nativeAnchor, defaultPrevented };
        }""")
        require(tab_navigation["path"].endswith("/data/TDD.html") and tab_navigation["nativeAnchor"]
                and tab_navigation["defaultPrevented"] is False,
                "TDD tab must remain an ordinary native link to the TDD document")
        navigation_page.set_content(inline_document("GDD.html", capture_navigation=True), wait_until="domcontentloaded")
        heading_candidates = navigation_page.locator('#doc-content h1[data-related-sections]')
        require(heading_candidates.count() >= 1, "GDD has no explicit related-section metadata")
        candidate_relations = [
            json.loads(value or "[]")
            for value in heading_candidates.evaluate_all("els => els.map(el => el.dataset.relatedSections)")
        ]
        selected_heading_index = next((i for i, items in enumerate(candidate_relations) if len(items) > 1), 0)
        heading = heading_candidates.nth(selected_heading_index)
        relations = json.loads(heading.get_attribute("data-related-sections"))
        require(len(relations) >= 1, "GDD heading has no TDD counterpart")
        if len(relations) == 1:
            duplicate = dict(relations[0])
            duplicate["title"] = relations[0]["title"] + " (проверка списка)"
            relations.append(duplicate)
        for relation in relations:
            relation["href"] = f'https://designdocs.test/data/TDD.html#{relation["anchorId"]}'
        heading.evaluate("(el, value) => el.dataset.relatedSections = JSON.stringify(value)", relations)
        heading.scroll_into_view_if_needed()
        button = heading.locator("xpath=..") .locator(".section-cross-link")
        require(button.count() == 1, "Cross-document button is missing next to the section heading")
        button_box = button.bounding_box()
        heading_box = heading.bounding_box()
        require(button_box is not None and heading_box is not None, "Cross-document button or heading has no visible position")
        require(abs(button_box["y"] - heading_box["y"]) < 18,
                "Cross-document button must be vertically aligned with its heading")
        click_x = button_box["x"] + button_box["width"] / 2
        click_y = button_box["y"] + button_box["height"] / 2
        navigation_page.mouse.click(click_x, click_y)
        menu = navigation_page.locator(".section-cross-menu.is-open")
        menu.wait_for(state="visible")
        require(menu.locator(".section-cross-menu-option").count() == len(relations),
                "Related section chooser does not list all destinations")
        menu_titles = menu.locator(".section-cross-menu-option").all_text_contents()
        for relation in relations:
            require(relation["title"] in menu_titles,
                    f"Related section chooser is missing: {relation['title']}")
        menu_box = menu.bounding_box()
        require(menu_box is not None and menu_box["y"] >= click_y,
                "Related section list must open directly below the pointer")
        expected_target = relations[0]["anchorId"]
        menu.locator(".section-cross-menu-option").first.click()
        captured_url = navigation_page.evaluate("window.__lastNavigationUrl")
        require(captured_url is not None, "Selecting a linked heading did not request navigation")
        parsed_target = urlparse(captured_url)
        require(parsed_target.path.endswith("/TDD.html"), "Navigation did not switch to TDD")
        require(parsed_target.fragment == expected_target, f"Navigation did not preserve the exact destination anchor: {captured_url!r} expected {expected_target!r}")
        navigation_page.set_content(inline_document("TDD.html"), wait_until="domcontentloaded")
        target_heading = navigation_page.locator(f'[data-anchor-id="{expected_target}"]')
        require(target_heading.count() == 1, "Destination anchor is missing in TDD")
        target_heading.scroll_into_view_if_needed()
        target_box = target_heading.bounding_box()
        require(target_box is not None and 0 <= target_box["y"] < 800,
                "TDD destination heading cannot be brought into view")
        print("PASS: related-section list opens below its heading button and resolves the exact counterpart heading")

        # Exercise the single document-wide action, source replacement, formatting preservation, and cache export.
        translation_page = context.new_page()
        translation_page.on("pageerror", lambda error: page_errors.append(str(error)))
        translation_fixture_source = "Игрок перемещает окно персонажа во время сетевого раунда."
        translation_request_count = 0
        model_discovery_attempts = 0
        def mock_translation_request(route):
            nonlocal translation_request_count, model_discovery_attempts
            request = route.request
            path = urlparse(request.url).path
            if path.endswith("/api/languages"):
                route.fulfill(status=200, content_type="application/json", body=json.dumps({
                    "defaultLanguage": "uk", "languages": [
                        {"code": "ru", "name": "Русский", "englishName": "Russian", "role": "source"},
                        {"code": "uk", "name": "Українська", "englishName": "Ukrainian", "role": "translation"},
                        {"code": "en", "name": "English", "englishName": "English", "role": "translation"},
                    ]
                }, ensure_ascii=False))
            elif path.endswith("/api/translation-cache/touch"):
                payload = json.loads(request.post_data or "{}")
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"touched": len(payload.get("records", []))}))
            elif path.endswith("/api/translation-cache"):
                if request.method == "GET":
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({"translations": []}))
                else:
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({"stored": True}))
            elif path.endswith("/api/translation-snapshot"):
                if request.method == "GET":
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({"snapshot": None}))
                else:
                    payload = json.loads(request.post_data or "{}")
                    count = len(payload.get("blocks", []))
                    translated = sum(bool(item.get("translated")) for item in payload.get("blocks", []))
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({
                        "translationVersion": "tv2-browser-fixture", "status": "complete" if count == translated else "incomplete",
                        "blockCount": count, "translatedCount": translated,
                    }))
            elif path.endswith("/api/models"):
                model_discovery_attempts += 1
                if model_discovery_attempts < 3:
                    route.fulfill(status=502, content_type="application/json", body=json.dumps({"error": "llama.cpp is still loading"}))
                else:
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({"models": ["mock-translator"]}))
            elif path.endswith("/api/translate-table"):
                translation_request_count += 1
                payload = json.loads(request.post_data or "{}")
                cells = []
                for cell in payload.get("cells", []):
                    tokens = cell.get("tokens", [])
                    cells.append({**{key: cell[key] for key in ("rowIndex", "columnIndex", "tokenPrefix", "source")},
                                  "translation": f"Translated {str(payload.get('targetLanguageCode', '')).upper()} cell " + " ".join(tokens)})
                route.fulfill(status=200, content_type="application/json", body=json.dumps({
                    "model": "mock-translator", "cells": cells, "elapsedMs": 2,
                    "promptTokens": 30, "outputTokens": 12,
                }))
            elif path.endswith("/api/translate"):
                translation_request_count += 1
                payload = json.loads(request.post_data or "{}")
                translated_output = f"Translated {str(payload.get('targetLanguageCode', '')).upper()} text " + " ".join(payload.get("tokens", []))
                route.fulfill(status=200, content_type="application/json", body=json.dumps({
                    "model": "mock-translator", "text": translated_output,
                    "elapsedMs": 1, "promptTokens": 12, "outputTokens": 5,
                }))
            else:
                route.continue_()

        translation_page.route("**/*", mock_translation_request)
        translation_page.add_init_script("try { localStorage.clear(); } catch (error) { /* set_content may use an opaque origin */ }")
        translation_fixture_html = (
            "<div class='reviewable-wrap' data-review-anchor='static-cache-fixture'><p data-anchor-id='static-cache-fixture' data-anchor-type='paragraph' data-translation-target='true'>"
            + translation_fixture_source + "</p></div>"
            "<div class='reviewable-wrap' data-review-anchor='static-cache-fixture-next'><p data-anchor-id='static-cache-fixture-next' data-anchor-type='paragraph' data-translation-target='true'>"
            "Следующий абзац должен получить отдельный перевод после предыдущего.</p></div>"
        )
        translation_page.set_content(inline_document("TDD.html", capture_navigation=True,
                                                       translation_fixture=translation_fixture_html,
                                                       replace_content=True), wait_until="domcontentloaded")
        translation_page.wait_for_function("document.querySelector('#translation-model')?.value === 'mock-translator'")
        require(model_discovery_attempts >= 3, "The model selector did not retry while llama.cpp was still loading")
        translation_page.locator("#translation-menu-toggle").click()
        require(translation_page.locator("#translation-all").count() == 1, "A single document-wide translation action is missing")
        translation_page.wait_for_function("document.querySelectorAll('#doc-content [data-translation-target]').length === document.querySelectorAll('.translation-trigger').length")
        require(translation_page.locator(".translation-trigger").count() == translation_page.locator("#doc-content [data-translation-target]").count(), "Every translatable block must have its own translation button")
        require(translation_page.locator(".translation-trigger").first.inner_text() == "T", "Per-block translation action must fit its compact gutter control")
        require(translation_page.locator(".translation-missing").count() == 0, "Untranslated paragraphs must not receive a missing-state outline class")
        translation_page.locator("#language-switch").select_option("en")
        translation_page.wait_for_function("document.querySelector('#translation-status')?.textContent.includes('EN ready')")
        require(translation_page.locator("#translation-all").is_enabled(), "Selecting a target language should expose the translation action after cache hydration")
        first_button = translation_page.locator(".translation-trigger[data-translation-for='static-cache-fixture']")
        first_button.click()
        translation_page.wait_for_function("document.querySelector('.translation-result-host[data-translation-for=\"static-cache-fixture\"]:not([hidden])') && document.querySelector('[data-anchor-id=\"static-cache-fixture\"]').classList.contains('translation-source-hidden')")
        translation_page.wait_for_function("document.querySelector('#translation-status')?.textContent.includes('Translation complete:')")
        translation_page.wait_for_function("document.querySelector('#translation-cancel')?.hidden === true")
        require("Translated EN text" in translation_page.locator(".translation-result-host[data-translation-for='static-cache-fixture'][data-language='en']").inner_text(),
                "The first English paragraph translation must contain its translated text before switching languages")
        second_button = translation_page.locator(".translation-trigger[data-translation-for='static-cache-fixture-next']")
        second_button.click()
        translation_page.wait_for_function("document.querySelector('.translation-result-host[data-translation-for=\"static-cache-fixture-next\"]:not([hidden])') && document.querySelector('[data-anchor-id=\"static-cache-fixture-next\"]').classList.contains('translation-source-hidden')")
        translation_page.wait_for_function("document.querySelector('#translation-status')?.textContent.includes('Translation complete:')")
        translation_page.wait_for_function("document.querySelector('#translation-cancel')?.hidden === true")
        translation_page.evaluate("""() => {
          const main = document.querySelector('#doc-content');
          [...main.children].forEach(node => { if (!node.querySelector('[data-anchor-id=\"static-cache-fixture\"]') && !node.querySelector('[data-anchor-id=\"static-cache-fixture-next\"]')) node.remove(); });
          const paragraphWrap = document.createElement('div'); paragraphWrap.className = 'reviewable-wrap';
          const paragraph = document.createElement('p'); paragraph.id = 'translation-preservation-test';
          paragraph.dataset.anchorId = 'translation-preservation-test'; paragraph.dataset.translationTarget = 'true';
          paragraph.innerHTML = 'Проверяемый блок сохраняет <strong>жирное выделение</strong> и <em>курсивный фрагмент</em>, <a href="https://example.com/reference">внешний источник</a>, параметр <code>TickRate</code> и формулу <math><mi>n</mi><mo>+</mo><mn>1</mn></math> после перевода.';
          paragraphWrap.append(paragraph); main.append(paragraphWrap);
          const tableWrap = document.createElement('div'); tableWrap.className = 'reviewable-wrap table-reviewable-wrap';
          const table = document.createElement('table'); table.className = 'doc-table';
          table.dataset.anchorId = 'translation-table-fixture'; table.dataset.translationTarget = 'true'; table.dataset.tableKind = 'generic';
          table.innerHTML = '<thead><tr><th><strong>Параметр</strong></th><th>Значение</th></tr></thead><tbody><tr><td>Частота обновления</td><td>60 Гц</td></tr><tr><td>Длительность раунда</td><td>30 секунд</td></tr><tr><td>Размер команды</td><td>2 игрока</td></tr></tbody>';
          tableWrap.append(table);
          const tableTranslateButton = document.createElement('button');
          tableTranslateButton.type = 'button'; tableTranslateButton.className = 'translation-trigger';
          tableTranslateButton.dataset.translationFor = table.dataset.anchorId;
          tableWrap.append(tableTranslateButton); main.append(tableWrap);
        }""")
        translation_page.wait_for_function("!document.querySelector('#translation-all').disabled")
        require(translation_page.locator(".translation-trigger[data-translation-for='translation-preservation-test']").count() == 1,
                "Dynamically inserted translation targets must receive an individual translate control")
        translation_page.locator("#translation-all").click()
        translation_page.wait_for_function("document.querySelector('#translation-status').textContent.includes('Translation complete:')", timeout=60000)
        translation_page.wait_for_function("document.querySelector('#translation-cancel')?.hidden === true")
        require(translation_page.locator(".translation-result-host").count() == 4, "Sequentially translated paragraphs, translated paragraph and translated table should all be rendered")
        translated_paragraph = translation_page.locator(".translation-result-host[data-translation-for='translation-preservation-test'] > p")
        require(translated_paragraph.count() == 1 and translated_paragraph.evaluate("el => el.tagName === 'P'"),
                "The English paragraph should retain the source paragraph element type")
        require(translated_paragraph.get_attribute("data-anchor-id") is None,
                "Translated clones must not duplicate the generated source anchor")
        require(translated_paragraph.locator("a[href='https://example.com/reference']").count() == 1, "A native source link was lost while rendering translated text")
        require(translated_paragraph.locator("math").count() == 1 and translated_paragraph.locator("code").count() == 1, "MathML or a code identifier was lost while rendering translated text")
        require(translated_paragraph.locator("strong").count() == 1 and translated_paragraph.locator("em").count() == 1, "Inline bold/italic formatting was lost while rendering translated text")
        require(translation_page.locator(".translation-table-result .doc-table").count() == 1, "Translated table was not rendered with its original table structure")
        require(translation_page.locator(".translation-table-result strong").count() > 0, "Inline formatting inside translated table cells was lost")
        require(translation_request_count >= 4, "Individual next-paragraph translation or the document-wide action did not translate all prose and table units")
        require(translation_page.locator("#language-switch").input_value() == "en", "Creating the English version did not replace the visible Russian source")
        require(translation_page.locator("[data-anchor-id='translation-preservation-test']").is_hidden(), "The Russian source block should be hidden immediately after its translation is rendered")
        require(translation_page.locator("#translation-all").is_disabled(), "The document-wide action should be complete after every translatable block is covered")
        require(not translation_page.locator("#translation-export").is_disabled(), "Translation cache export did not become available after translations")
        with translation_page.expect_download() as translation_download:
            translation_page.locator("#translation-export").click()
        translation_export_path = Path(tempfile.gettempdir()) / f"translation-cache-test-{os.getpid()}.json"
        translation_download.value.save_as(translation_export_path)
        translation_export = json.loads(translation_export_path.read_text(encoding="utf-8"))
        require(translation_export["format"] == "designdocs-translation-cache", "Translation cache export has the wrong format")
        require(len(translation_export["translations"]) == 4, "Translation cache should preserve each sequential paragraph and table record")
        english_paragraph_record = next((item for item in translation_export["translations"]
                                         if item.get("anchorId") == "static-cache-fixture" and item.get("targetLanguageCode") == "en"), None)
        english_table_record = next((item for item in translation_export["translations"]
                                     if item.get("anchorId") == "translation-table-fixture" and item.get("targetLanguageCode") == "en"), None)
        require(english_paragraph_record and "Translated EN text" in english_paragraph_record.get("translation", ""),
                "The English paragraph translation must remain in the exported cache")
        require(english_table_record and any("Translated EN cell" in cell.get("translation", "") for cell in english_table_record.get("cells", [])),
                "The English table cells must remain in the exported cache")
        require(translation_export["documentVersion"] == PROJECT["documentVersion"], "Translation cache export must retain document provenance")
        require(translation_export["schemaVersion"] == 2, "Translation cache export must use the content-addressed v2 schema")
        translation_export_path.unlink(missing_ok=True)
        translation_page.locator("#language-switch").select_option("uk")
        translation_page.wait_for_function("document.querySelector('#translation-status')?.textContent.includes('UK ready')")
        hidden_english_paragraph = translation_page.locator(".translation-result-host[data-translation-for='static-cache-fixture'][data-language='en']")
        hidden_english_table = translation_page.locator(".translation-result-host[data-translation-for='translation-table-fixture'][data-language='en']")
        require("Translated EN text" in (hidden_english_paragraph.text_content() or ""),
                "Switching to UK must hide, not clear, the cached English paragraph")
        require("Translated EN cell" in (hidden_english_table.text_content() or ""),
                "Switching to UK must hide, not clear, the cached English table")
        ukrainian_label = translation_page.locator("#translation-all").inner_text()
        require(translation_page.locator("[data-anchor-id='static-cache-fixture']").is_visible(),
                "A block without a Ukrainian cache entry must fall back to its visible source text")
        require(translation_page.locator("table[data-anchor-id='translation-table-fixture']").is_visible(),
                "A table without a Ukrainian cache entry must fall back to its visible source table")
        first_button.click()
        translation_page.wait_for_function("document.querySelector('.translation-result-host[data-translation-for=\\\"static-cache-fixture\\\"][data-language=\\\"uk\\\"]:not([hidden])')?.innerText.includes('Translated UK text')")
        translation_page.wait_for_function("document.querySelector('#translation-status')?.textContent.includes('Translation complete:')")
        translation_page.wait_for_function("document.querySelector('#translation-cancel')?.hidden === true")
        require(translation_page.locator("[data-anchor-id='static-cache-fixture']").is_hidden(),
                "The source paragraph remained visible after its Ukrainian translation was rendered")
        table_button = translation_page.locator(".translation-trigger[data-translation-for='translation-table-fixture']")
        table_button.click()
        translation_page.wait_for_function("document.querySelector('.translation-result-host[data-translation-for=\\\"translation-table-fixture\\\"][data-language=\\\"uk\\\"]:not([hidden])')?.innerText.includes('Translated UK cell')")
        translation_page.wait_for_function("document.querySelector('#translation-status')?.textContent.includes('Translation complete:')")
        translation_page.wait_for_function("document.querySelector('#translation-cancel')?.hidden === true")
        translation_page.locator("#language-switch").select_option("en")
        translation_page.wait_for_function("document.querySelector('#translation-status')?.textContent.includes('EN ready')")
        english_label = translation_page.locator("#translation-all").inner_text()
        require("UK" in ukrainian_label and "EN" in english_label and english_label != ukrainian_label,
                "The document-wide translation label did not update when the language changed")
        english_hosts = translation_page.locator(".translation-result-host[data-translation-for='static-cache-fixture'][data-language='en']")
        english_state = translation_page.evaluate("""() => ({
          selectedLanguage: document.querySelector('#language-switch')?.value,
          status: document.querySelector('#translation-status')?.textContent,
          hosts: [...document.querySelectorAll('.translation-result-host[data-translation-for="static-cache-fixture"]')].map(host => ({language: host.dataset.language, hidden: host.hidden, text: host.innerText}))
        })""")
        require(english_hosts.count() == 1 and english_hosts.is_visible() and "Translated EN text" in english_hosts.inner_text(),
                f"Returning to EN did not restore the cached paragraph: {english_state}")
        require(translation_page.locator(".translation-result-host[data-translation-for='static-cache-fixture'][data-language='uk']").is_hidden(),
                "The Ukrainian translation remained visible in the English view")
        require(translation_page.locator(".translation-result-host[data-translation-for='translation-table-fixture'][data-language='uk']").is_hidden(),
                "The Ukrainian table translation remained visible in the English view")
        english_table_hosts = translation_page.locator(".translation-result-host[data-translation-for='translation-table-fixture'][data-language='en']")
        english_table_state = translation_page.evaluate("""() => [...document.querySelectorAll('.translation-result-host[data-translation-for="translation-table-fixture"]')].map(host => ({language: host.dataset.language, hidden: host.hidden, text: host.innerText}))""")
        require(english_table_hosts.count() == 1 and english_table_hosts.is_visible() and "Translated EN cell" in english_table_hosts.inner_text(),
                f"Returning to EN did not restore the cached table: {english_table_state}")
        translation_page.locator("#language-switch").select_option("uk")
        translation_page.wait_for_function("document.querySelector('#translation-status')?.textContent.includes('UK ready')")
        translation_page.wait_for_function("document.querySelector('.translation-result-host[data-translation-for=\"static-cache-fixture\"][data-language=\"uk\"]:not([hidden])')?.innerText.includes('Translated UK text')")
        require(translation_page.locator(".translation-result-host[data-translation-for='static-cache-fixture'][data-language='en']").is_hidden(),
                "The English translation remained visible after switching back to Ukrainian")
        require(translation_page.locator(".translation-result-host[data-translation-for='translation-table-fixture'][data-language='en']").is_hidden(),
                "The English table translation remained visible after switching back to Ukrainian")
        translation_page.wait_for_function("document.querySelector('.translation-result-host[data-translation-for=\"translation-table-fixture\"][data-language=\"uk\"]:not([hidden])')?.innerText.includes('Translated UK cell')")
        print("PASS: delayed model discovery, per-language paragraph/table rendering, language switching, preserved markup, and cache snapshots")

        # The glossary is reference material, not translation payload. Only relevant terms may enter other prompts.
        context_page = context.new_page()
        context_page.set_content(inline_document("GDD.html"), wait_until="domcontentloaded")
        context_result = context_page.evaluate("""() => {
          const main = document.querySelector('#doc-content');
          main.innerHTML = `
            <h2>Glossary</h2>
            <table class="table-glossary"><thead><tr><th>Term</th><th>Definition</th></tr></thead>
              <tbody><tr><td>FixtureToken</td><td>A synthetic concept.</td></tr></tbody></table>
            <h2>Example</h2>
            <p data-translation-target="true">FixtureToken appears in this synthetic example.</p>`;
          const glossaryTable = main.querySelector('table.table-glossary');
          const glossaryContext = DesignDocsTranslationContext.build(glossaryTable, 'FixtureToken');
          const paragraph = main.querySelector('p[data-translation-target]');
          const relevantContext = DesignDocsTranslationContext.build(paragraph, paragraph.textContent);
          let rejectedDetachedSource = false;
          try { DesignDocsTranslationDom.extractProtectedText(document.createElement('p')); }
          catch { rejectedDetachedSource = true; }
          return {
            glossaryContext,
            relevantContext,
            renderedMarkdown: Boolean(main.querySelector('h2') && main.querySelector('table')) && !main.innerHTML.includes('| --- |'),
            rejectedDetachedSource
          };
        }""")
        require("FixtureToken" not in context_result["glossaryContext"], "The glossary must not be injected as context while translating itself")
        require("FixtureToken → A synthetic concept." in context_result["relevantContext"], "Relevant glossary terms should be included for a matching source block")
        require(context_result["renderedMarkdown"], "The page must contain rendered HTML, not raw Markdown syntax")
        require(context_result["rejectedDetachedSource"], "The DOM adapter must reject detached/raw source nodes")
        context_page.close()
        print("PASS: document-derived context excludes the glossary being translated; rendered HTML and DOM-only source extraction")

        # A failed table batch must remain uncached while the queue continues with later blocks.
        failure_page = context.new_page()
        failure_page.on("pageerror", lambda error: page_errors.append(str(error)))
        def mock_failure_request(route):
            request = route.request
            path = urlparse(request.url).path
            if path.endswith("/api/languages"):
                route.fulfill(status=200, content_type="application/json", body=json.dumps({
                    "defaultLanguage": "uk", "languages": [
                        {"code": "ru", "name": "Русский", "englishName": "Russian", "role": "source"},
                        {"code": "uk", "name": "Українська", "englishName": "Ukrainian", "role": "translation"},
                        {"code": "en", "name": "English", "englishName": "English", "role": "translation"},
                    ]
                }, ensure_ascii=False))
            elif path.endswith("/api/translation-cache"):
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"translations": []} if request.method == "GET" else {"stored": True}))
            elif path.endswith("/api/translation-snapshot"):
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"snapshot": None} if request.method == "GET" else {"translationVersion": "tv2-failure", "status": "incomplete", "blockCount": 2, "translatedCount": 1}))
            elif path.endswith("/api/models"):
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"models": ["mock-translator"]}))
            elif path.endswith("/api/translate-table"):
                route.fulfill(status=422, content_type="application/json", body=json.dumps({
                    "error": "Model copied document context into the translation."
                }))
            elif path.endswith("/api/translate"):
                payload = json.loads(request.post_data or "{}")
                output = "The player moves the character window during the round. " + " ".join(payload.get("tokens", []))
                route.fulfill(status=200, content_type="application/json", body=json.dumps({
                    "model": "mock-translator", "text": output,
                    "elapsedMs": 1, "promptTokens": 10, "outputTokens": 8,
                }))
            else:
                route.continue_()
        failure_page.route("**/*", mock_failure_request)
        failure_page.add_init_script("try { localStorage.clear(); } catch (error) { /* set_content may use an opaque origin */ }")
        failure_fixture = (
            "<div class='reviewable-wrap table-reviewable-wrap'><table class='doc-table' data-anchor-id='failing-table' "
            "data-translation-target='true' data-table-kind='generic'><tbody><tr><td>Параметр</td><td>Значение</td></tr></tbody></table></div>"
            "<div class='reviewable-wrap'><p data-anchor-id='later-paragraph' data-translation-target='true'>"
            "Игрок перемещает окно персонажа во время раунда.</p></div>"
        )
        failure_page.set_content(inline_document("TDD.html", capture_navigation=True,
                                                  translation_fixture=failure_fixture,
                                                  replace_content=True), wait_until="domcontentloaded")
        failure_page.wait_for_function("document.querySelector('#translation-model')?.value === 'mock-translator'")
        failure_page.locator("#translation-menu-toggle").click()
        failure_page.locator("#language-switch").select_option("en")
        failure_page.locator("#translation-all").click()
        failure_page.wait_for_function("document.querySelector('#translation-status').textContent.includes('1 succeeded, 1 failed')", timeout=60000)
        require(failure_page.locator(".translation-result-host[data-translation-for='failing-table']").count() == 0,
                "A table batch with text outside cell boundaries must not be cached or rendered")
        require(failure_page.locator(".translation-result-host[data-translation-for='later-paragraph']").count() == 1,
                "A failed table must not stop translation of later document blocks")
        require(failure_page.locator("#translation-all").is_enabled(), "Failed blocks must remain retryable")
        require(failure_page.locator(".translation-trigger").count() == 2, "Per-block translation actions must remain available for failed and retryable blocks")
        failure_page.close()
        print("PASS: invalid table output is rejected, not cached, and does not stop the document-wide queue")

        require(not page_errors, "Browser JavaScript errors: " + "; ".join(page_errors))
        print("PASS: no browser JavaScript errors")
        browser.close()


if __name__ == "__main__":
    run()
