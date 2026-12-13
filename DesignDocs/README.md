# Klawing DesignDocs

The canonical design documentation for **Klawing**: the Game Design Document (GDD) and Technical Design Document (TDD), maintained together as one versioned document set.

**Current release: 2.59.150** — character movement contract.

The workspace uses [Aeo DesignFlow](editor/README.md), a reusable documentation review and revision editor. The editor is kept in its own directory so it can be extracted into a separate repository and attached here as a Git submodule without moving Klawing's documents or project data.

## Start here

1. Read the repository-wide [workflow rules](../AGENTS.md) and the local [Klawing document rules](AGENTS.md).
2. Start the local workspace with [`Start_DesignDocs.bat`](Start_DesignDocs.bat).
3. Follow the [daily usage guide](editor/docs/USAGE.md) for editing, discussions, translation, and Git.
4. For the current workstation setup, use the [Klawing environment guides](docs/README.md).
5. Browse reusable editor guides from the [Aeo DesignFlow documentation index](editor/docs/README.md).

## Canonical project files

- [GDD source](data/source/GDD.md) — gameplay, mechanics, states, and player experience.
- [TDD source](data/source/TDD.md) — technical model, algorithms, architecture, data, and verification.
- [Project manifest](data/project.json) — project identity, document revisions, language direction, and chapter relations.
- [Review and reading records](data/reviews/README.md) — append-only per-card, per-message, status-change, and reading-progress events; independent files merge without rewriting a document-wide snapshot.
- [Translation cache policy](data/translation/cache/README.md) — how completed translations are persisted and reviewed.
- [Environment and setup guides](docs/README.md) — local llama.cpp build record and reusable setup instructions.
- [Host-project tests](tests/README.md) — integration checks and Klawing-specific invariants.
- [Release history](changelog/README.md) — concise notes for each solution release.

The Markdown files are canonical; `data/GDD.html` and `data/TDD.html` are reproducible build outputs. They are ignored by Git but included in the complete release ZIP so the workspace opens immediately without a separate build step. Edit Markdown sources and rebuild through Aeo DesignFlow.

## CI and release archive

GitHub Actions does not run on ordinary pull request updates. To run the full lint, build, diagram, unit, issue-lifecycle, and Chromium browser checks and package the exact snapshot, run this from a clean worktree on a non-main branch:

```bash
bash DesignDocs/editor/tools/trigger_release_archive.sh
```

The script changes `.github/ci-config.json` from `request: null` to `{"mode":"snapshot"}`, commits the config change, and pushes once. The workflow runs on that config change; its resolver clears the request in a `[skip ci]` commit and the quality job validates and packages that exact resulting commit. Download the ZIP from the corresponding GitHub Actions run. Ordinary pushes do not run CI; `workflow_dispatch` is validation-only.

## Aeo DesignFlow

Aeo DesignFlow is the reusable editor and local processing framework. Its product description, architecture, development instructions, and editor-specific references are in [editor/README.md](editor/README.md). Repository-wide snapshot, branch, and CI rules are in [`../AGENTS.md`](../AGENTS.md); GDD/TDD content rules remain in this directory's [`AGENTS.md`](AGENTS.md).
