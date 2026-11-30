# Aeo DesignFlow

**Collaborative design-document review and AI-assisted revision workspace.** Aeo DesignFlow helps teams collect feedback against evolving documents, preserve discussion history, resolve comments against current chapters, and prepare consistent document revisions with AI assistance.

The current implementation supports Markdown-based GDD/TDD workspaces, MathML formulas, generated HTML presentation, structured discussions with chapter, cumulative paragraph, table, and row reading progress plus automatic E/N revision markers, multi-language local translation with revision-aware SQLite/LRU caching, and Git-backed history. New projects use English as their source language and Ukrainian as their default translation target; existing projects retain the language direction declared in `data/project.json`. The product is designed to support other structured design documents and multi-user review workflows over time.

## Product positioning

Use the searchable category phrase **GDD editor** when describing the current use case. The product name remains broader: **Aeo DesignFlow**. Recommended public descriptor:

> Aeo DesignFlow — a collaborative GDD editor for structured feedback and AI-assisted document revision.

## Start and use

The host documentation project owns its launcher and machine-local configuration. From the host project root, run `Start_DesignDocs.bat`. For daily workflows, see [Usage](docs/USAGE.md). For the reusable Windows installation procedure, see [Installation](docs/LLAMA_CPP_SETUP.md). The host project keeps its machine-specific build record outside the editor.

## Architecture and development

- [Framework and host-project contract](FRAMEWORK.md) — project/editor boundary, paths, generated files, and integration points.
- [Development rules](#development-rules) — code architecture, responsibilities, and verification requirements.
- [Generated project instruction template](AGENTS_TEMPLATE.md) — rules copied into new documentation workspaces.
- [AI review exchange protocol](AI_REVIEW_PROTOCOL.md) — compact discussion exchange, merge, and save workflow.
- [Translation architecture](TRANSLATION_ARCHITECTURE.md) — browser/Python responsibilities, cache contract, and translation pipeline.
- [Guides index](docs/README.md) — usage and installation guides.
- `templates/project-root/` — canonical host integration templates for the launcher, portable config example, ignore rules, and landing page.

## Repository boundary

`editor/` contains reusable implementation only: Python tools, browser assets, schemas, templates, tests, and editor documentation. It must not contain a host project's document sources, illustrations, review-state data, project manifest, or machine-local configuration.

The host project provides the workspace contract:

```text
<project-root>/
├── AGENTS.md
├── README.md
├── Start_DesignDocs.bat
├── designdocs.config.json
├── designdocs.config.example.json
├── data/
│   ├── project.json
│   ├── source/
│   ├── res/
│   └── reviews/
└── editor/                  # Aeo DesignFlow checkout / future Git submodule
```

The editor locates the host project from an explicit `--project-root`, the `DESIGNDOCS_PROJECT_ROOT` environment variable, or the nearest ancestor containing `data/project.json`. Python tools locate their own assets relative to the editor checkout. Generated HTML currently expects the submodule to be mounted at the stable host path `editor/` because its browser asset URLs are relative to `data/*.html`.

No `.gitmodules` entry is added until the editor repository has an actual canonical remote URL. At that point, replace this directory with a submodule at `editor/`; host-project data and configuration remain outside it.

## Create a host project

Use the local editor checkout while the product repository is private or not yet published:

```powershell
python editor/tools/create_project.py starfall --name "Project Name" --output "D:/Projects/Project Name"
```

After publishing the editor repository, pass `--editor-repository <git-url>` to create the host project with `editor/` as a Git submodule.

## Publish the editor as a submodule

Suggested repository slug: `aeo-designflow`. Keep this checkout in `editor/` until the standalone remote exists. Once the editor repository has been created and pushed, replace the tracked directory in the host repository with the submodule at the same path:

```powershell
$EditorRepository = "https://github.com/<owner>/aeo-designflow.git"
git rm -r editor
git submodule add $EditorRepository editor
git add .gitmodules editor
git commit -m "Use Aeo DesignFlow as a submodule"
```

Commit or back up host changes before this operation. The editor's Git history can be imported into its new repository separately; this host repository then records the selected editor commit as a submodule pointer. New projects can use `create_project.py --editor-repository <git-url>` once the remote is published.

## Development checks

Run from the host project root:

```powershell
python editor/tools/build_docs.py
python editor/tools/validate_design_docs.py
python -m pytest editor/tests
ruff check editor/tools editor/tests
python -m pip install -r editor/requirements-dev.txt
python -m playwright install chromium
```

Host-specific browser integration tests and project invariants live in the host repository under `tests/`; they are intentionally excluded from the reusable editor package. Unit/API tests use mocked model responses and do not prove that a live llama.cpp model is available or that a full translation is complete.


## Release packaging

From the project root, rebuild both documents and create a clean release archive with `python editor/tools/build_docs.py` followed by `python editor/tools/package_release.py`. The packager excludes caches, local configuration, model files, and temporary artifacts while retaining the generated HTML required for immediate local viewing.

## Development rules

These rules apply to the reusable editor in this directory. Host-project content and design decisions belong to `DesignDocs/AGENTS.md`; repository-wide Git and CI workflow belongs to the repository-root `../../AGENTS.md`. Do not copy host-specific rules into the editor.

### Architecture boundary

1. Keep the editor independent of any one host project's document content, illustrations, review records, project manifest, and machine-local configuration.
2. Resolve the host project through the project-path resolver or an explicit `--project-root`. Resolve editor assets relative to the editor installation. Never hardcode `<project-root>/editor` as the editor location.
3. Python owns configuration, path resolution, Markdown parsing/building, validation, review persistence/merging, translation prompts/validation/provider transport, and process lifecycle.
4. Browser JavaScript owns DOM extraction/restoration, rendering, browser events, clipboard, navigation, and UI orchestration. Review edits auto-save as independent immutable card/message/change records. The browser sends only deltas; recovery uses asynchronous IndexedDB plus a synchronous localStorage emergency copy, and page exit attempts a final beacon. The visible Save to project button flushes pending records. Reading-progress responses use a three-way per-field merge so local edits made during a request do not overwrite concurrent paragraph or table-row marks returned by the server. Translation records are persisted by the Python SQLite service; do not add a persistent translation cache to browser storage.
5. Each module has one cohesive responsibility and a narrow interface. Do not split code into meaningless one-function files; extract a module when its responsibility has an independent contract and test boundary.
6. Keep one source of truth for every setting. Derive URLs, paths, ports, and other dependent values rather than duplicating them.

### Host-project contract

The host project supplies `data/project.json`, `data/source/`, `data/res/`, `data/reviews/` (append-only review and reading events), root config, launcher, and project-level instructions. The editor supplies build/runtime code, browser assets, schemas, reusable templates, and tests. Generated HTML belongs to the host project's `data/`: it is reproducible and ignored by Git, but included in complete release ZIPs for immediate local viewing.

Do not add host-specific documents, image assets, append-only review/reading record files, model paths, or project IDs to this directory. Generic starter content and reusable templates are allowed.

### Code quality

- Preserve Markdown as the canonical document source. Generate IDs, paragraph/table indexes, wrappers, widths, and visual styles at build time.
- Keep document metadata minimal; generate derived values.
- Keep translation validation strict: reject prompt/context leakage, invalid language direction, missing/reordered/duplicated protected tokens, and malformed table-cell boundaries. A failed block must not abort the rest of a document queue.
- Keep translation persistence local under `.local/translation/`; Git versions canonical Markdown and append-only review/reading events, while content/context hashes and per-revision translation snapshots preserve reusable local work. Never commit the local SQLite database or translation exports.
- Keep document/page IDs stable. Translation identity must be based on page ID, source/context hashes, target language, and prompt version, not the current document revision number.
- Review matching must build one document index and resolve only open discussions. Closed discussions remain stored but are never mapped or annotated.
- Never silently discard data during migration, merge, import, or save. Preserve stable discussion/message IDs, authorship, timestamps, and status.
- Treat external model/API responses as untrusted input. Validate before rendering or persistence.

### Verification

From the host project root, run:

```powershell
python editor/tools/build_docs.py
python editor/tools/validate_design_docs.py
python -m pytest editor/tests
ruff check editor/tools editor/tests
```

Use `editor/requirements-dev.txt` for Playwright. Host-specific browser integration tests belong in the host repository, not in this reusable editor checkout. Report live llama.cpp tests separately.
