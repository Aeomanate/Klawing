# Klawing repository snapshot

This workflow owns the target-specific source snapshot used for exact-revision inspection. It is separate from the shared Harness work-context package.

## Request a snapshot

The one-shot request is stored in `.github/ci-config.json`. Keep `request` set to `null` during ordinary work.

From a clean worktree on a non-`main` branch, run:

```sh
bash DesignDocs/editor/tools/trigger_release_archive.sh
```

The helper changes `request` to `{"mode":"snapshot"}`, commits the config change, and pushes once. The workflow runs only when `.github/ci-config.json` changes. Its resolver verifies the request and branch head, clears the request in a `[skip ci]` commit, and passes that commit SHA to the quality job.

The quality job checks out that exact commit, builds the source snapshot, and uploads `repo-snapshot-<commit-sha>` with exactly `snapshot.json` and `source.tar.gz`.

A stale request or branch race fails closed. Inspect the branch head and re-arm the request by running the helper again; do not manually edit the request or clear a pending request.

## Install the artifact

Download the matching GitHub Actions artifact ZIP and install it outside the repository:

```sh
bash .ai/harness/fetch_repo_snapshot.sh --artifact repo-snapshot.zip --output ../Klawing_snapshot
```

The manifest records the repository, ref, commit SHA, tree SHA, tracked paths, Git modes, Git blob SHA-1 values, and byte sizes. The installer validates archive members, manifest schema, safe paths, file equality, sizes, blob hashes, file count, and executable permissions. Installation is staged and atomically swapped; the result contains no Git history.

Run the installer fixture test with:

```sh
bash .ai/harness/fetch_repo_snapshot.sh --self-test
```

Do not use Git Data API trees/blobs, `git clone`, `curl`, `wget`, or an unpinned archive as a substitute for the target Actions artifact. Keep downloaded artifacts and materialized snapshots outside the repository; never commit them.

## Ownership

- `.github/workflows/design-docs.yml` owns the trigger, exact checkout, validation, and artifact upload.
- `.github/scripts/resolve-ci-config.js` owns request validation and consumption.
- `.ai/harness/build_snapshot.sh` owns snapshot construction.
- `.ai/harness/fetch_repo_snapshot.sh` owns artifact validation and installation.
- Shared Harness snapshots and generated work-context packages are owned by the `.harness/` submodule.
