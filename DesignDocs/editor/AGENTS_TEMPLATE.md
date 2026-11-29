# Documentation project rules

Read this file before editing the project's documents. Reusable editor implementation rules belong in `editor/README.md`; later explicit user decisions override earlier proposals.

## Document sources and revisions

- Keep canonical documents in `data/source/` as Markdown. Generated HTML in `data/` is a derived view and must be rebuilt, not edited by hand.
- Keep `data/project.json` as the source of truth for document IDs, source paths, output paths, language settings, and release versions.
- Treat all documents listed in `releaseDocumentIds` as one release unit. Validate the complete set after a content or structure change.
- Keep project-specific decisions, terminology, and requirements here. Do not copy them into the reusable editor repository.
- Store release notes in `changelog/`; do not add changelog tables to canonical documents.

## Reviews and feedback

- Keep one current review-state JSON file per document in `data/reviews/`. Git stores its history; do not create timestamped duplicate snapshots.
- Preserve stable discussion/message IDs, authorship, timestamps, and status during import, merge, migration, and save.
- Match and annotate only open discussions. Closed discussions remain in history but must not be rendered as active comments.
- Never silently discard an unmatched comment or patch. Keep it visible for manual resolution.

## Document quality

- Use consistent terminology and define domain-specific terms in the documents where readers need them.
- Describe each rule or mechanic in one canonical place; link to it elsewhere instead of creating competing definitions.
- Distinguish implemented behaviour, current project decisions, and future proposals.
- Keep tables consistent within each document type. Avoid clipping long identifiers or descriptions; allow horizontal scrolling when needed.
- Use semantic MathML for standalone mathematical expressions. Number each complete equation and define its symbols, units, domains, and boundary cases immediately below it.
- Check cross-document references, media paths, formulas, tables, and configuration identifiers after edits.

## Configuration and implementation boundary

- Keep user-adjustable project parameters in the canonical document and identify their exact configuration keys, units, defaults, ranges, and observable effects.
- Keep implementation-only details in technical documentation. Reference canonical parameter identifiers instead of duplicating their values.
- Do not invent values to close an unresolved design decision. Record a defensible baseline with its uncertainty, or preserve the gap as an open issue.
- Keep machine-local paths, model settings, and credentials in ignored local configuration. Commit only portable examples.

## Verification

From the host project root, run:

```powershell
python editor/tools/build_docs.py
python editor/tools/validate_design_docs.py
python -m pytest editor/tests
```

Run project-specific tests as documented in the root README. Report live external services separately from mocked tests.
