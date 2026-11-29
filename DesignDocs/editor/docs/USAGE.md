# Daily usage

This guide covers a host documentation project after the Windows toolchain has been installed. For a clean machine or a rebuilt model server, follow [the installation guide](LLAMA_CPP_SETUP.md).

## Start the workspace

From the host project root, double-click `Start_DesignDocs.bat`. It starts the configured local llama.cpp server when available, starts the Python workspace, and opens the browser. Always use the local workspace URL; do not open generated HTML with `file://`.

The workspace can still be used for editing and review when llama.cpp is stopped. Translation controls will report that the model is unavailable.

## Edit documents

- Edit only the Markdown files declared by `documents[].source` in `data/project.json`.
- Use native Markdown for headings, paragraphs, emphasis, links, images, tables, and lists. Semantic MathML is the only raw markup retained in canonical document content.
- Keep generated HTML, paragraph numbers, table indexes, review anchors, CSS widths, and wrappers out of Markdown. The build generates them.
- Check dependent documents and reciprocal chapter relations after changing a section. Documents listed in `releaseDocumentIds` share one release revision.
- Follow `../../../AGENTS.md` for repository-wide snapshot, branch, and CI workflow; follow `../../AGENTS.md` for Klawing terminology, formulas, indexes, table layout, cross-document consistency, and document editing/release rules.

The host manifest may declare a GDD/TDD pair or another document set. The editor follows `documents` and `releaseDocumentIds` rather than assuming fixed document names.

## Work with discussions

A new discussion is created from the `+` control or from a text selection. The form asks for one comment. The category is assigned later by the AI workflow.

Only **open** discussions are mapped to the current document. The resolver builds one document index per page, looks up chapter titles in a map, and checks the saved paragraph number inside that chapter. If the paragraph changed, the discussion attaches to the chapter heading. If the chapter cannot be found, the discussion stays in the unlinked list. Accepted and rejected discussions are kept in history when **Only open** is unchecked; they are never included in location matching or inline annotations.

The persistent review file is `data/reviews/<DOCUMENT_ID>.json`. Review edits auto-save to this Git-managed file after each change. The browser also keeps an asynchronous IndexedDB draft and a synchronous localStorage emergency copy; page exit attempts a final beacon. **Save to project** remains an immediate manual flush and reports the server write duration. If the local console/server stops, restart the workspace: an emergency copy is restored automatically when its base review hash still matches the project file. If another writer changed the project file, keep the recovery copy for reconciliation rather than overwriting newer history. Commit the changed review file with the source/document changes. Git stores the history; do not create timestamped copies or a second archive of the same snapshot.

For AI review, use **Copy open reviews for AI** and paste the compact JSON into the chat as context. Apply approved corrections directly to canonical Markdown. There is no response-file import step; use **Save to project** only when the discussion history or status itself changes. See [the AI review protocol](../AI_REVIEW_PROTOCOL.md).

## Parameter previews

Numeric parameters with finite allowed ranges show sliders below their table. These are local tuning previews only; they update the displayed value and persist in browser storage, but do not edit the canonical configuration or send changes to the server. Use **Reset previews** to restore the table defaults.

## Track reading progress

In the GDD, each chapter heading has a chapter checkbox and every paragraph has its own checkbox in the left margin.

- Check paragraph N to mark paragraphs 1 through N in that chapter as read.
- Uncheck paragraph N to clear N and all following paragraphs; earlier paragraphs stay checked.
- Use the chapter checkbox to mark the whole chapter read at once, including paragraphs and table rows, or clear the whole chapter. Each table also has a table-level checkbox and every row has an independent checkbox.
- A changed or newly added paragraph remains unread until checked. Its earlier confirmed paragraphs remain checked; later paragraphs are not shown as read across the gap.
- Existing chapter confirmations migrate automatically to paragraph and table-row checkboxes. Their saved reading baselines are preserved; an explicitly unchecked row also clears the chapter-level confirmation.

Reading progress is stored in `data/reviews/GDD.reading.json` (schema v3) and is separate from discussion/review state. Each change is written to the project file and synchronously mirrored to browser recovery storage before the request; page exit attempts a final beacon. If the console closes before the request completes, restart the workspace to restore the matching emergency copy.

## Translate a document

Choose a language in the document toolbar, then click **Translate into selected language**. The search field filters language names; the native language selector also supports typing the first letter to jump to a matching language. In the current Klawing workspace, Ukrainian is selected by default, Russian opens the canonical source, and English plus the other registered languages are available as translation targets. New projects use English as their source language and Ukrainian as their default target.

The action processes all missing or stale translatable blocks and tables in the current page. A translated paragraph or table receives a subtle progress animation; tables retain their row/column structure and inline formatting. Failed blocks remain visible in the source language and can be retried without stopping the rest of the queue.

The translation cache is separate from review history and is stored locally in `.local/translation/cache.sqlite3`, which is ignored by Git. The browser loads cached records into a bounded in-memory working set and synchronizes successful records with SQLite. Language changes show a loading/rendering status and apply cached blocks in short batches so the interface can repaint between batches. Cache identity uses source and context hashes rather than document version, so unchanged paragraphs are reused across Git revisions. Each document revision and target language receives a local `tv2-...` snapshot with a completion state. JSON export/import is available only for explicitly moving a cache between machines; do not commit cache exports. Review every completed translation before treating it as publishable. Completed blocks are persisted individually to the local SQLite cache, so closing the page or console does not require a final document-wide save.

## Build and validate manually

Run these commands from the host project root:

```powershell
python editor/tools/build_docs.py
python editor/tools/validate_design_docs.py
python -m pytest editor/tests
ruff check editor/tools editor/tests
python -m pip install -r editor/requirements-dev.txt
python -m playwright install chromium
```

Host projects may add their own browser integration tests under `tests/`. Generated HTML files are disposable; the local server rebuilds them when canonical inputs change.

## Git policy

Commit canonical Markdown, illustrations, source code, tests, schemas, project metadata, the configuration example, current review-state files, and concise release notes. Do not commit translation cache databases, snapshots, or exported cache files. Do not commit the machine-local `designdocs.config.json`, generated HTML, Python bytecode/cache, virtual environments, temporary logs, model benchmark experiments, model weights, or the separate llama.cpp/OpenSSL source checkouts.

`.gitignore` does not untrack files already committed in an older revision. If the local config or generated HTML was previously tracked, remove it from the index once while keeping the local file:

```powershell
git rm --cached --ignore-unmatch designdocs.config.json
# If generated HTML was previously committed, untrack the output paths declared in data/project.json.
git add .gitignore designdocs.config.example.json
```

Review the result with `git status --short` before committing. Before a release, validate every document in the release group, inspect changed tables/formulas in the browser, run the automated tests, update one concise file under `changelog/`, and create one complete archive using the host project's naming rule.
