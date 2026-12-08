# Repository snapshot harness

GitHub Actions is the sole source of repository snapshots. Do not use Git Data API trees/blobs, a clone, or an unpinned archive as a substitute.

## Current trigger (temporary for this PR)

The workflow currently uses the established marker-file trigger. From a clean worktree on a non-main branch, run:

```bash
bash DesignDocs/editor/tools/trigger_release_archive.sh
```

The helper adds `.ci/BUILD_RELEASE_ARCHIVE`, commits it with `[run-design-docs-ci]`, and pushes. It then removes the marker in a separate follow-up commit and pushes again. The marker-addition run validates the project, builds the source snapshot from the exact triggering commit, and uploads `repo-snapshot-<commit-sha>`. The marker-removal push is skipped by the job-level commit-message guard.

## Planned trigger after this PR

The config-change one-shot trigger is retained in `.github/ci-config.json` and `.github/scripts/resolve-ci-config.js`, but is deliberately not wired into the workflow yet. After this PR is finished, switch the workflow path filter and helper to the config-change trigger, then remove the marker-file trigger. Do not use the config request until that switch is made.

## Install

Download the artifact ZIP from the marker-addition workflow run. It contains exactly `snapshot.json` and `source.tar.gz`. Install it with:

```bash
bash .ai/harness/fetch_repo_snapshot.sh --artifact repo-snapshot.zip --output ../Klawing_snapshot
```

The manifest records repository, ref, commit SHA, tree SHA, each tracked path, Git mode, Git blob SHA-1 and byte size. The installer checks artifact members, manifest schema, safe paths, archive/manifest file equality, sizes, Git blob SHA-1 values, file count, and executable permissions. Installation is staged and atomically swapped; the result contains no Git history.

Run the fixture test with `bash .ai/harness/fetch_repo_snapshot.sh --self-test`.
