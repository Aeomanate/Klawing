# Aeo DesignFlow framework

The framework separates host-project content from reusable editor code. Project documents and assets live under the host project `data/`; reusable browser/Python implementation lives in this editor checkout. The editor is designed to become a Git submodule mounted at the stable host path `editor/`.

## Canonical and generated files

- `data/source/*.md` — canonical Markdown documents declared by the host manifest. Semantic MathML is the only raw markup retained in document content.
- `data/res/` — project illustrations and media.
- `data/project.json` — project identity, source/target languages, shared document revision, and chapter-title relations.
- `data/reviews/<DOCUMENT_ID>.json` — one compact current review state per document. Git stores history.
- `data/translation/cache/` — approved local translation-cache exports.
- Host-root `designdocs.config.example.json` — portable settings template. Host-root `designdocs.config.json` is machine-local and ignored by Git.
- `data/<DOCUMENT_OUTPUT>.html` — disposable build outputs; never edit or commit them.

## Build pipeline

`build_docs.py` resolves the host project through `runtime/project_paths.py`, renders Markdown, generates disposable HTML anchors and dynamic indices, resolves reciprocal H1 relations by chapter title, injects the current review state, and generates table widths/wrappers and document controls. Editor assets are resolved relative to the editor checkout, never through a hardcoded `<project-root>/editor` path. `markdown_source.py` owns Markdown loading/rendering. There is no HTML-to-Markdown workflow.

## Browser modules

- `document-language.js` — source/target language switching.
- `image-viewer.js` — image lightbox interaction.
- `external-links.js` — safe external-link target/rel attributes.
- `review-index.js` — one-time document index and open-discussion matching.
- `review-editor.js` — review UI and browser interaction orchestration.
- `translation-dom-adapter.js` — source DOM extraction and protected fragments.
- `translation-context.js` — document-derived context.
- `translation-renderer.js` — restore markup and display translated blocks.
- `translation-table-dom.js` — table-cell extraction/rendering only.
- `translation-cache.js` — translation-cache import/export helpers; SQLite is the sole persistent translation cache.
- `translation-ui.js` — translation controls and queue orchestration.

## Python modules

- `runtime/configuration.py` — root configuration validation.
- `runtime/llama_server.py` — model process lifecycle.
- `translation/` — prompt, validation, provider transport, block translation, and table batching.
- `reviews/store.py` — review-state normalization, ID-based merge, hashing, validation, loading, and atomic persistence.
- `serve_docs.py` — local HTTP routes and static document serving.
- `build_docs.py`, `validate_design_docs.py`, and test scripts — build, verification, and regression checks.

Each module must own one cohesive responsibility with a narrow interface. Keep independent business logic out of browser JavaScript. Split a module when it starts coordinating unrelated domains or accumulating unrelated helper functions; avoid one giant utility module.

## Git policy

Commit canonical Markdown, project metadata, illustrations, source code, tests, schemas, configuration example, current review states, and release notes. Ignore the machine-local config, generated HTML, Python caches, virtual environments, logs, temporary files, benchmark experiments, model weights, and external toolchain checkouts. Do not duplicate Git history with timestamped review snapshots.

## Submodule integration

The editor checkout is intentionally content-agnostic. The host project owns `data/`, its root `AGENTS.md`, `README.md`, launcher, and machine-local configuration. Pass the host path with `--project-root` or `DESIGNDOCS_PROJECT_ROOT`; otherwise the runtime searches the current directory and ancestor directories for `data/project.json`. Keep the submodule path stable within the host repository, but do not encode that path into editor code.
