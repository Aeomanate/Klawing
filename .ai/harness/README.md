# Klawing exact-head snapshot tools

This directory contains the target-owned source snapshot builder and installer used by `.github/workflows/design-docs.yml`.

The request, trigger, artifact, installation, and integrity contract is documented in [the repository snapshot workflow](../workflows/REPOSITORY_SNAPSHOT.md).

- `build_snapshot.sh` creates the target's `snapshot.json` and `source.tar.gz`.
- `fetch_repo_snapshot.sh` validates and installs the matching Actions artifact; run `--self-test` for its fixture contract.

These scripts are not the shared Harness implementation. Reusable Harness snapshot and work-context tools live in `.harness/tools/harness/`.
