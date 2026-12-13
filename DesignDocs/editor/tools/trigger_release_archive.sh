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

CONFIG=".github/ci-config.json"
[[ -f "$CONFIG" && ! -L "$CONFIG" ]] || { printf 'ERROR: CI config missing or symlinked.\n' >&2; exit 2; }
jq -e '.schema_version == 1 and .request == null' "$CONFIG" >/dev/null || {
  printf 'ERROR: CI config is invalid or a snapshot request is already pending.\n' >&2
  exit 2
}

TMP="$(mktemp "\${CONFIG}.XXXXXX")"
trap 'rm -f -- "$TMP"' EXIT
jq '.request = {"mode":"snapshot"}' "$CONFIG" > "$TMP"
mv -- "$TMP" "$CONFIG"
trap - EXIT

git add -- "$CONFIG"
git commit -m "ci: request one-shot DesignDocs snapshot"
git push -u origin "$BRANCH"
printf 'One-shot snapshot request pushed on %s. CI consumes the request and validates the resulting exact branch head.\n' "$BRANCH"
