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
printf 'Full validation and exact-head archive request pushed. CI removes the marker after the quality job, including on failure.\n'
printf 'Download the repo-snapshot artifact from this run in Actions → Artifacts.\n'
