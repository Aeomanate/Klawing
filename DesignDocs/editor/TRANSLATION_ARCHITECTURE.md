# Aeo DesignFlow translation architecture

## Language model

`data/project.json` declares one canonical `sourceLanguage`, a list of permitted `targetLanguages`, and `defaultTargetLanguage`. The current Klawing workspace keeps Russian Markdown as its source, opens in Ukrainian, and offers English plus the other registered target languages. Russian remains selectable as the canonical source view. New projects use English source Markdown and Ukrainian as the default target. The language picker combines a searchable datalist with the native select control; the native control also supports first-letter type-ahead.

The Python language registry (`translation/languages.py`) is the authority for display names and permitted directions. A request is accepted only when both codes are configured and differ. Prompt construction uses the selected language names and sends the exact source/target codes to llama.cpp.

## Git and local translation history

Git remains the source of truth for Markdown and document revisions. The builder computes a SHA-256 hash of each canonical Markdown file and exposes it as `data-source-content-hash`. The local translation store lives at `.local/translation/cache.sqlite3`; `.local/` is ignored by Git and must never be committed or included in release archives.

Translation cache identity is independent of the document version. It consists of project, document, target language, source-text hash, context hash, block type, and prompt version. The same unchanged paragraph therefore reuses its translation after a Git revision. A changed paragraph receives a new identity while the older translation remains available for reverting to an earlier source state. Context participates in identity so identical wording under different technical headings is not blindly conflated.

Every document version and target language receives a local translation snapshot. Its identity includes the project/document IDs, declared document version, source Markdown SHA-256, target language, and a hash of the block manifest including translation hashes. Snapshot status is `incomplete` or `complete`; the UI shows the translation version and translated/total block count. Snapshots are updated as translations are completed. The database stores the local snapshot history and never modifies tracked Markdown or review data.

SQLite is the only persistent translation cache (50,000 records by default, configurable in project metadata). The browser keeps only the records loaded for the current page session in memory. Every completed paragraph and table row is written to SQLite through the local workspace API before it is treated as cached. JSON import/export is an explicit manual transfer mechanism; it is not an active cache.

## Translation pipeline responsibilities

Browser JavaScript owns DOM extraction, protected-token mapping, nearby context, rendering, user interaction, progress, cancellation, and cache lookup. Python owns language validation, prompt construction, model transport, translation validation, persistent cache writes, and snapshot versioning.

- `translation-dom-adapter.js` extracts rendered source blocks and protects MathML, code, links, and inline formatting.
- `translation-context.js` reads nearby headings and relevant terminology from the current document DOM.
- `translation-renderer.js` restores protected fragments and switches source/target visibility.
- `translation-table-dom.js` extracts table cells and renders cell-level results.
- `translation-cache.js` provides pure cache identity, merge, and JSON export/import helpers; persistent translation records live only in project SQLite.
- `translation-ui.js` coordinates selected languages, queue progress, retries, cancellation, local cache synchronization, and translation snapshots.
- `translation/languages.py` defines supported language metadata and validates configured directions.
- `translation/cache_store.py` owns the local SQLite LRU cache and per-document translation snapshots.
- `translation/prompt.py` constructs prompts; `translation/validation.py` checks direction, context leakage, and protected tokens.
- `translation/provider.py` is the only module that communicates with llama.cpp.
- `translation/block.py` translates one document block; `translation/table.py` batches rows and validates cell boundaries.

Tables are translated cell-by-cell, one row per request. Each validated row is merged into an incomplete table cache record, persisted immediately, and rendered into a cloned table before the next row request begins. The clone preserves the source table's layout, column sizing, semantic classes, row structure, cell attributes, and protected inline formatting. Partial table records are renderable but are not counted as complete; subsequent translation resumes only missing rows/cells, and the record becomes complete only after all translatable rows are covered. The canonical source DOM is never rewritten; source and translation layers remain separate siblings so language switching and cache hydration use the same renderer path.

## Translation progress and accessibility

The active paragraph or table wrapper receives a low-contrast outline/background pulse even when the canonical source node is hidden in target-language mode. The current table row is highlighted in both the source and rendered translation layers while its request is in flight. The animation does not move content and is disabled under `prefers-reduced-motion`. Each translatable block always has its own translation action, including after a translation is available. Missing blocks are counted in the toolbar without adding a dashed outline to every paragraph. A validated paragraph is written to SQLite immediately, rendered, and switched into the selected language before the next block starts. Each validated table row is likewise merged into a partial record, committed to SQLite, and rendered immediately before the next row is requested. Queue progress is page-local and is discarded when the page is closed; completed translation records remain in SQLite. Failed fragments remain visible in the source language. Translation status and snapshot identity are announced through live regions.

## Review storage and matching

Review discussions and reading progress are append-only Git records under `data/reviews/`; the storage layout and event formats are documented in [the review and reading-state README](../data/reviews/README.md). Review cards, messages, and status/target/deletion changes are separate immutable records. Reading progress uses independent events for chapter knowledge, baselines, chapter completion, paragraph marks, and table-row marks. The Python stores validate and materialize these records for the generated page; repeated delivery is idempotent, and reused IDs with different content are rejected. Concurrent status or target changes are retained as separate events and materialize deterministically by timestamp, then event ID. Browser IndexedDB is only an asynchronous recovery-draft layer, with localStorage as an emergency copy; neither is canonical project state. Git is the collaboration and merge layer.

The browser builds one dynamic document index per page. It maps chapter titles, paragraph text, and generated HTML anchors once. Only open discussions are resolved. Exact chapter lookup is constant-time; exact-text recovery uses a prebuilt index; the saved paragraph number is checked only inside its chapter. If the paragraph no longer matches, the discussion attaches to the chapter heading. If the chapter cannot be found unambiguously, the discussion remains unlinked. Accepted/rejected discussions are retained for history but are never mapped or rendered inline.

The AI exchange packet contains only open discussions and uses a compact, version-scoped format. The clipboard packet is conversation context only. Accepted corrections are applied directly to canonical Markdown; discussion messages and statuses are saved through `/api/reviews`.

## Future document decomposition

The current `documents[]` manifest entries already act as page nodes: each has a stable `id`, Markdown `source`, generated `output`, and revision. Optional `parentId`, `navGroup`, `navOrder`, and `relatedPageIds` fields establish a future page tree without changing current GDD/TDD files. The generated navigation preserves these attributes so a sidebar/tree renderer can replace the present horizontal navigation. To split GDD or TDD later, add child page entries with their own Markdown files and stable IDs, move the relevant sections, and update page-level relations and release membership. Translation records remain scoped to page ID plus source/context hashes, so unrelated pages and unchanged paragraphs retain their cache identity.

Presentation remains independent of canonical Markdown. A future Obsidian-compatible layout can render the same page graph with a vault-like navigation pane, backlinks, and graph view. Standard Markdown links and optional frontmatter should remain the interchange layer; Obsidian-specific wikilinks or plugins must not become requirements of the source format, build pipeline, or translation database.

## Testing

- `pytest editor/tests` — translation, local cache, snapshot, review, path, and project-starter tests.
- `ruff check editor/tools editor/tests` — static analysis.
- Host projects should keep document-specific browser integration tests under their own `tests/` directory. These tests may use real project documents; they do not belong in the reusable editor package.

### TranslateGemma compatibility

When the selected model ID contains `translategemma`, send the source fragment as the user message content without the generic prose prompt. llama.cpp's TranslateGemma chat template constructs the translation instruction from `chat_template_kwargs.source_lang_code` and `target_lang_code`; wrapping source text in a second generic prompt makes that prompt part of the text to translate. For this model family, nearby document context is retained in cache identity but is not sent to the model because the supported text content schema contains only the source text. Validation failures log the source fragment and a bounded raw model response to the local server console. Generic chat models continue to receive the full context-aware prompt.


Cache hydration is read-only. After rendering, the browser refreshes LRU timestamps for only the records used by the current page in one batch; changing language does not rewrite every cached row.
