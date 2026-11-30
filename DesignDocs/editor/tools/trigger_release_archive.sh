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

TRIGGER=".ci/BUILD_RELEASE_ARCHIVE"
[[ ! -e "$TRIGGER" ]] || { printf 'ERROR: archive trigger already exists.\n' >&2; exit 2; }

mkdir -p .ci
printf 'One-shot DesignDocs CI and archive request for %s at %s\n' "$BRANCH" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$TRIGGER"
git add -- "$TRIGGER"
git commit -m "ci: [run-design-docs-ci] request one-shot DesignDocs validation and release archive"
git push -u origin "$BRANCH"
printf 'Full validation and archive request pushed; GitHub Actions is checking this exact snapshot.\n'

git rm -- "$TRIGGER"
git commit -m "ci: clear one-shot archive trigger"
git push origin "$BRANCH"
printf 'Trigger removed in a follow-up commit. The deletion push skips the CI job; download the ZIP from the first run in Actions → Artifacts.\n'
