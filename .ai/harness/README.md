# Repository snapshot harness

GitHub Actions is the sole source of repository snapshots. Do not use Git Data API trees/blobs, a clone, or an unpinned archive as a substitute.

## Current trigger

The one-shot request is stored in `.github/ci-config.json`. Keep `request` set to `null` during ordinary work. From a clean worktree on a non-main branch, run:

```bash
bash DesignDocs/editor/tools/trigger_release_archive.sh
```

The helper changes `request` to `{"mode":"snapshot"}`, commits the config change, and pushes once. The workflow runs only when `.github/ci-config.json` changes. Its resolver verifies the request and branch head, clears the request in a `[skip ci]` commit, and passes that commit SHA to the quality job. The quality job checks out that exact commit, builds the source snapshot, and uploads `repo-snapshot-<commit-sha>` with `snapshot.json` and `source.tar.gz`.

A stale request or a branch race fails closed; inspect the branch head and re-arm the request with the helper. Do not manually clear or recreate a pending request. `workflow_dispatch` runs validation without requesting a snapshot.

## Install

Download the matching Actions artifact ZIP. It contains exactly `snapshot.json` and `source.tar.gz`.

```bash
bash .ai/harness/fetch_repo_snapshot.sh --artifact repo-snapshot.zip --output ../Klawing_snapshot
```

The manifest records repository, ref, commit SHA, tree SHA, each tracked path, Git mode, Git blob SHA-1 and byte size. The installer checks artifact members, manifest schema, safe paths, archive/manifest file equality, sizes, Git blob SHA-1 values, file count, and executable permissions. Installation is staged and atomically swapped. The result contains no Git history.

Run the fixture test with `bash .ai/harness/fetch_repo_snapshot.sh --self-test`.
