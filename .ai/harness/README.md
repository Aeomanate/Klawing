# Repository snapshot harness

GitHub Actions is the sole source of repository snapshots. Do not use Git Data API trees/blobs, a clone, or an unpinned archive as a substitute.

## Request an exact-head snapshot

1. Set `.github/ci-config.json` to:
   ```json
   {
     "schema_version": 1,
     "request": { "mode": "snapshot" }
   }
   ```
2. Commit with `[request-repo-snapshot]` in the message and push.
3. CI verifies that the branch still points to the triggering commit, consumes the one-shot request by committing `request: null`, then checks out that exact reset commit.
4. CI uploads `repo-snapshot-<commit-sha>` containing exactly `snapshot.json` and `source.tar.gz`.

The reset commit is the snapshot identity. Stale runs fail. The reset push is not treated as a new request. Manual workflow dispatch snapshots the selected branch HEAD when no request is pending.

## Install

Download the matching Actions artifact ZIP and run:

```bash
bash .ai/harness/fetch_repo_snapshot.sh --artifact repo-snapshot.zip --output ../Klawing_snapshot
```

Use `--replace` only for a snapshot directory created by this installer. The installer checks archive members, manifest schema, safe paths, archive/manifest file equality, sizes, Git blob SHA-1 values, file count, and executable permissions. Installation is staged and atomically swapped. The result contains no Git history.

Run the fixture test with `bash .ai/harness/fetch_repo_snapshot.sh --self-test`.
