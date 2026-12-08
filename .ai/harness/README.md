# Repository snapshot harness

GitHub Actions is the sole source of repository snapshots. Do not use Git Data API trees/blobs, a clone, or an unpinned archive as a substitute.

## Request an exact-head snapshot

1. Edit `.github/ci-config.json`, changing `"request": null` to `"request": { "mode": "snapshot" }`.
2. Commit and push that config change to the target branch.
3. The path-filtered workflow verifies that the event commit is still the branch head, consumes the one-shot request by committing `request: null`, and checks out that reset commit.
4. CI builds the source snapshot before generated build steps and uploads `repo-snapshot-<commit-sha>`. The artifact contains exactly `snapshot.json` and `source.tar.gz`.
5. Download the artifact ZIP from that workflow run and install it:

```bash
bash .ai/harness/fetch_repo_snapshot.sh --artifact repo-snapshot.zip --output ../Klawing_snapshot
```

The manifest records repository, ref, commit SHA, tree SHA, each tracked path, Git mode, Git blob SHA-1 and byte size. The artifact commit SHA identifies the reset commit whose config has `request: null`.

The config-reset push is filtered into a workflow run, but its `[CI request consumed]` commit message skips the job before a runner is allocated. No marker file is used. Manual `workflow_dispatch` runs validation without creating a snapshot.

## Install

Use `--replace` only for a snapshot directory created by this installer. The installer checks artifact members, manifest schema, safe paths, archive/manifest file equality, sizes, Git blob SHA-1 values, file count, and executable permissions. Installation is staged and atomically swapped. The result contains no Git history.

Run the fixture test with `bash .ai/harness/fetch_repo_snapshot.sh --self-test`.
