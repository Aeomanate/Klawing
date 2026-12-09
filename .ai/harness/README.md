# Repository snapshot harness

GitHub Actions is the sole source of repository snapshots. Do not use Git Data API trees/blobs, a clone, or an unpinned archive as a substitute.

## Current trigger (temporary for this PR)

From a clean worktree on a non-main branch, run:

```bash
bash DesignDocs/editor/tools/trigger_release_archive.sh
```

The helper adds `.ci/BUILD_RELEASE_ARCHIVE`, commits it with `[run-design-docs-ci]`, and pushes once. The quality job checks out that exact triggering commit, validates the project, builds the source snapshot, and uploads `repo-snapshot-<commit-sha>`. A separate cleanup job runs even when quality fails. It removes the marker only when its blob still matches the triggering commit, so a newer request is left for its own run; the deletion is pushed with `[skip ci]`. It retries up to three times if the branch advances during cleanup.

The marker trigger is intentionally temporary while this PR is open. After this PR is finished, switch the workflow and helper to the config-change one-shot request in `.github/ci-config.json` and `.github/scripts/resolve-ci-config.js`, then remove the marker trigger. Do not use the config request before that transition.

## Install

Download the matching Actions artifact ZIP. It contains exactly `snapshot.json` and `source.tar.gz`.

```bash
bash .ai/harness/fetch_repo_snapshot.sh --artifact repo-snapshot.zip --output ../Klawing_snapshot
```

The manifest records repository, ref, commit SHA, tree SHA, each tracked path, Git mode, Git blob SHA-1 and byte size. The installer checks artifact members, manifest schema, safe paths, archive/manifest file equality, sizes, Git blob SHA-1 values, file count, and executable permissions. Installation is staged and atomically swapped. The result contains no Git history.

Run the fixture test with `bash .ai/harness/fetch_repo_snapshot.sh --self-test`.
