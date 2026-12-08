# Repository snapshot harness

GitHub Actions is the sole source of repository snapshots. Do not use Git Data API trees/blobs, a clone, or an unpinned archive as a substitute.

## Request an exact-head snapshot

1. From the target branch, run the existing one-shot release-archive trigger procedure: add `.ci/BUILD_RELEASE_ARCHIVE` and commit with `[run-design-docs-ci]` in the message.
2. Push the commit. The existing `.github/workflows/design-docs.yml` workflow runs full validation, builds the source snapshot from that exact checked-out HEAD before build steps can modify generated files, and uploads `repo-snapshot-<commit-sha>`.
3. The artifact contains exactly `snapshot.json` and `source.tar.gz`. The manifest records repository, ref, commit SHA, tree SHA, each tracked path, Git mode, Git blob SHA-1 and byte size.
4. Remove `.ci/BUILD_RELEASE_ARCHIVE` in a separate follow-up commit. The marker-removal push is skipped by the workflow's existing job guard.

The artifact's commit SHA is the snapshot identity. No Git history is included. The snapshot archive is generated from the exact checked-out tracked files; no Git Data API tree/blob retrieval is involved.

## Install

Download the matching Actions artifact ZIP and run:

```bash
bash .ai/harness/fetch_repo_snapshot.sh --artifact repo-snapshot.zip --output ../Klawing_snapshot
```

Use `--replace` only for a snapshot directory created by this installer. The installer checks artifact members, manifest schema, safe paths, archive/manifest file equality, sizes, Git blob SHA-1 values, file count, and executable permissions. Installation is staged and atomically swapped. The result contains no Git history.

Run the fixture test with `bash .ai/harness/fetch_repo_snapshot.sh --self-test`.
