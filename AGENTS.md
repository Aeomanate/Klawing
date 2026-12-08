# Klawing repository workflow

These rules cover repository-wide work. Design-document content and editor-specific rules remain local to their directories.

## Sources of truth

- Read this file before repository work.
- Before editing GDD/TDD, read [DesignDocs/AGENTS.md](DesignDocs/AGENTS.md), [DesignDocs/README.md](DesignDocs/README.md), [the review/reading record layout](DesignDocs/data/reviews/README.md), and the relevant quality backlog.
- `DesignDocs/data/source/GDD.md` and `DesignDocs/data/source/TDD.md` are canonical. Generated HTML and release ZIPs are build outputs.
- Keep project-specific document rules in `DesignDocs/AGENTS.md`; keep reusable editor rules in `DesignDocs/editor/README.md`.
- Do not invent a WORK_STATUS file or duplicate status summaries. The current open quality backlog and release changelog are the maintained project records.

## Repository snapshot

For a new work session, obtain the repository snapshot only from the GitHub Actions artifact produced by `.github/workflows/design-docs.yml`. The builder is `.ai/harness/build_snapshot.sh`; the installer is `.ai/harness/fetch_repo_snapshot.sh`.

1. From a clean worktree on a non-main branch, run `bash DesignDocs/editor/tools/trigger_release_archive.sh`.
2. The helper adds `.ci/BUILD_RELEASE_ARCHIVE` and commits it with `[run-design-docs-ci]` in the message. Push that commit to start the full validation and snapshot build.
3. The helper removes the marker in a separate follow-up commit and pushes again. The removal push may dispatch the path-filtered workflow, but the job guard skips it before a runner is allocated.
4. Download the snapshot artifact `repo-snapshot-<commit-sha>` from the marker-addition run. It contains exactly `snapshot.json` and `source.tar.gz`.
5. Run `bash .ai/harness/fetch_repo_snapshot.sh --artifact PATH_TO_ARTIFACT.zip --output EMPTY_DIRECTORY`.
6. Treat the manifest's repository, ref, commit, tree, file paths, modes, sizes and Git blob SHA-1 values as the snapshot identity.

Do not use Git Data API trees/blobs, `git clone`, `curl`, `wget`, or an unpinned archive as a snapshot source. Keep downloaded artifacts and materialized snapshots outside the repository; do not commit them. The installer validates the artifact and installs a source mirror without Git history.

## Branch and review workflow

- Work on one dedicated branch per session; do not commit directly to `main`.
- Keep changes reviewable and preserve the repository's existing history.
- Create or update one pull request for the session. Do not merge it on the user's behalf.
- Before finishing, inspect the complete diff, report which checks actually ran, and distinguish CI-pending checks from completed checks.
- Never change the status of a user review item to accepted or rejected without the user's explicit decision.

## Reading progress

Each chapter has a chapter-level checkbox, an independent checkbox beside every paragraph, a table-level checkbox, and an independent checkbox for every table row. Reading progress follows document order across paragraphs and table rows: checking a paragraph or row confirms every earlier paragraph and table row through that block; unchecking it clears that block and every later paragraph and row. A table checkbox marks through its last row when checked and clears from its first row onward when unchecked. The chapter checkbox confirms or clears the entire chapter. A chapter is checked only when every paragraph and table row is confirmed.

- A changed or newly added paragraph or table row is unread until explicitly checked; earlier confirmed blocks remain checked. Later progress is not shown as read across an unread gap.
- Changes to non-paragraph blocks invalidate the chapter checkbox but do not erase paragraph confirmations or explicit row confirmations for unchanged rows.
- Pure deletion of complete blocks and reordering unchanged blocks do not invalidate confirmed content.
- A chapter-title-only rename preserves progress when the remaining content is identical; do not guess when more than one chapter could match.
- Preserve the user's existing chapter confirmations and baseline hashes. Migrate legacy chapter confirmations to all saved paragraph and table-row identities; if a tracked row is explicitly unchecked, clear the chapter confirmation. Never refresh a baseline merely because a new document revision is published.

Implementation details and regression cases belong with the reading-progress editor code and the host tests.

## CI trigger transition

The marker-file trigger is intentionally retained while this PR is open. The config-change one-shot trigger is implemented as a follow-up path, but it is not active in the workflow yet. After this PR is finished, switch the workflow and helper to `.github/ci-config.json`, enable the config-path trigger, and remove the marker-file trigger.

For the current workflow, the marker-addition commit must include `[run-design-docs-ci]`. Manual `workflow_dispatch` runs validation without requesting a snapshot. Ordinary pushes do not start CI.

## Conflict resolution procedure

Treat a Git conflict as a data-reconciliation task, not a choice between "ours" and "theirs".

1. Stop before staging or committing. Inspect the working-tree status, the exact conflicted paths, the merge parents, and the commits on both sides. Read the user's latest commit and compare each conflicted file with both parent versions and the merge base.
2. Preserve the user's latest intentional edits. Also preserve independent incoming work. Merge by semantic ownership: user-controlled state follows the latest explicit user action; append-only history keeps every unique message/ID/timestamp; independent settings and document changes are combined. Do not blindly union values when one side explicitly removed or unchecked something.
3. Never resolve a whole directory with `git add .` or `git add <directory>` before inspecting each conflict. Never choose a side wholesale unless the file is truly generated or one side is demonstrably obsolete.
4. Remove every conflict marker and validate the actual file format. Parse JSON with `jq` (and run the owning schema/semantic validator); rebuild canonical Markdown into HTML; run the relevant tests. For review state, verify IDs, message history, statuses, paragraph/block progress, baseline hashes, and revisions. Do not silently reset progress or change review decisions.
5. Search the complete worktree for conflict markers, inspect the resolved diff against both parents, and confirm only intended paths changed. A successful `git add` only marks a path resolved; it does not prove the content is correct.
6. Commit the resolution as a normal commit on the existing session branch, preserving both sides' history. Push without force. If the branch already contains a merge commit with literal conflict markers, repair it with a new commit on top; do not rewrite or discard the merge history.
7. Report the exact files reconciled, what was preserved from each side, validation results, and any unresolved ambiguity. Do not call the conflict resolved until parsing, semantic checks, and tests pass.

Never run destructive `reset`, `rebase`, `restore`, or force-push operations to "clean up" a user's conflict unless the user explicitly requests that operation.
