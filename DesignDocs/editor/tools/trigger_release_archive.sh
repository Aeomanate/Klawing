#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || {
  printf 'ERROR: run this script from inside a Klawing Git worktree.\n' >&2
  exit 2
}
cd "$ROOT"

BRANCH="$(git branch --show-current)"
[[ -n "$BRANCH" ]] || { printf 'ERROR: detached HEAD.\n' >&2; exit 2; }
[[ "$BRANCH" != "main" ]] || { printf 'ERROR: use a working branch, not main.\n' >&2; exit 2; }
[[ -z "$(git status --porcelain)" ]] || {
  printf 'ERROR: working tree must be clean; commit or stash changes first.\n' >&2
  exit 2
}
command -v jq >/dev/null 2>&1 || {
  printf 'ERROR: jq is required.\n' >&2
  exit 2
}

CONFIG=".github/ci-config.json"
[[ -f "$CONFIG" && ! -L "$CONFIG" ]] || {
  printf 'ERROR: CI config is missing or is a symlink: %s\n' "$CONFIG" >&2
  exit 2
}
jq -e '.schema_version == 1 and .request == null' "$CONFIG" >/dev/null || {
  printf 'ERROR: CI config is invalid or a snapshot request is already pending.\n' >&2
  exit 2
}

TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
jq '.request = {"mode":"snapshot"}' "$CONFIG" > "$TMP"
mv "$TMP" "$CONFIG"
git add -- "$CONFIG"
git commit -m "ci: request exact-head repository snapshot"
git push -u origin "$BRANCH"

printf 'Snapshot request pushed for %s. GitHub Actions will consume the request, reset it to null, and upload repo-snapshot-<commit-sha>.\n' "$BRANCH"
