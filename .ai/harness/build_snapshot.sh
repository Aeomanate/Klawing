#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="${GITHUB_WORKSPACE:-$(git rev-parse --show-toplevel)}"
cd "$ROOT"
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
command -v jq >/dev/null 2>&1 || fail 'Required utility missing: jq'
command -v tar >/dev/null 2>&1 || fail 'Required utility missing: tar'
git rev-parse --verify HEAD >/dev/null 2>&1 || fail 'Not inside a Git worktree'
git diff --quiet HEAD -- || fail 'Tracked worktree differs from HEAD; refusing a non-exact snapshot'
git diff --cached --quiet HEAD -- || fail 'Index differs from HEAD; refusing a non-exact snapshot'
: "${GITHUB_REPOSITORY:?GITHUB_REPOSITORY is required}"
: "${GITHUB_REF_NAME:?GITHUB_REF_NAME is required}"
OUT="$ROOT/snapshot"
printf '[snapshot] archive tracked source files from exact HEAD\n'
mkdir -p "$OUT"
git ls-files -z > "$OUT/paths.list"
tar -czf "$OUT/source.tar.gz" --null -T "$OUT/paths.list"
: > "$OUT/files.jsonl"
printf '[snapshot] build Git-blob manifest\n'
while IFS= read -r -d '' record; do
  meta="${record%%$'\t'*}"
  path="${record#*$'\t'}"
  read -r mode type sha <<< "$meta"
  [[ "$type" == blob ]] || fail "Unsupported tracked object: $path ($type)"
  [[ "$mode" == 100644 || "$mode" == 100755 ]] || fail "Unsupported tracked mode: $path ($mode)"
  [[ "$path" != *$'\n'* && "$path" != *$'\r'* && "$path" != *$'\t'* ]] || fail 'Control character in tracked path'
  size="$(git cat-file -s "$sha")"
  jq -cn --arg path "$path" --arg mode "$mode" --arg blob_sha "$sha" --argjson size "$size" '{path:$path,mode:$mode,blob_sha:$blob_sha,size:$size}' >> "$OUT/files.jsonl"
done < <(git ls-tree -r -z --full-tree HEAD)
jq -s --arg repository "$GITHUB_REPOSITORY" --arg ref "$GITHUB_REF_NAME" --arg commit "$(git rev-parse HEAD)" --arg tree "$(git rev-parse 'HEAD^{tree}')" '{schema_version:1,repository:$repository,ref:$ref,commit:$commit,tree:$tree,files:.}' "$OUT/files.jsonl" > "$OUT/snapshot.json"
rm "$OUT/paths.list" "$OUT/files.jsonl"
printf '[snapshot] commit=%s files=%s archive_bytes=%s\n' "$(git rev-parse HEAD)" "$(jq '.files|length' "$OUT/snapshot.json")" "$(wc -c < "$OUT/source.tar.gz" | tr -d ' ')"
