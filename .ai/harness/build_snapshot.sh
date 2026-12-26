#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="\${GITHUB_WORKSPACE:-$(git rev-parse --show-toplevel)}"
cd "$ROOT"
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
command -v jq >/dev/null 2>&1 || fail 'Required utility missing: jq'
command -v tar >/dev/null 2>&1 || fail 'Required utility missing: tar'
git rev-parse --verify HEAD >/dev/null 2>&1 || fail 'Not inside a Git worktree'
git diff --quiet HEAD -- || fail 'Tracked worktree differs from HEAD; refusing a non-exact snapshot'
git diff --cached --quiet HEAD -- || fail 'Index differs from HEAD; refusing a non-exact snapshot'
: "\${GITHUB_REPOSITORY:?GITHUB_REPOSITORY is required}"
: "\${GITHUB_REF_NAME:?GITHUB_REF_NAME is required}"
OUT="$ROOT/snapshot"
printf '[snapshot] build exact-head source archive\n'
mkdir -p "$OUT"
: > "$OUT/paths.list"
: > "$OUT/files.jsonl"
: > "$OUT/submodules.jsonl"
printf '[snapshot] build blob manifest and record submodule pins\n'
while IFS= read -r -d '' record; do
  meta="\${record%%$'\\t'*}"
  path="\${record#*$'\\t'}"
  read -r mode type sha <<< "$meta"
  [[ "$path" != *$'\\n'* && "$path" != *$'\\r'* && "$path" != *$'\\t'* ]] || fail 'Control character in tracked path'
  if [[ "$type" == commit ]]; then
    [[ "$mode" == 160000 ]] || fail "Unsupported tree object: $path ($mode $type)"
    jq -cn --arg path "$path" --arg commit "$sha" '{path:$path,commit:$commit}' >> "$OUT/submodules.jsonl"
    continue
  fi
  [[ "$type" == blob ]] || fail "Unsupported tracked object: $path ($type)"
  [[ "$mode" == 100644 || "$mode" == 100755 ]] || fail "Unsupported tracked mode: $path ($mode)"
  printf '%s\\0' "$path" >> "$OUT/paths.list"
  size="$(git cat-file -s "$sha")"
  jq -cn --arg path "$path" --arg mode "$mode" --arg blob_sha "$sha" --argjson size "$size" '{path:$path,mode:$mode,blob_sha:$sha,size:$size}' >> "$OUT/files.jsonl"
done < <(git ls-tree -r -z --full-tree HEAD)
tar -czf "$OUT/source.tar.gz" --null -T "$OUT/paths.list"
jq -s '.' "$OUT/submodules.jsonl" > "$OUT/submodules.json"
jq -s --arg repository "$GITHUB_REPOSITORY" --arg ref "$GITHUB_REF_NAME" --arg commit "$(git rev-parse HEAD)" --arg tree "$(git rev-parse 'HEAD^{tree}')" --slurpfile submodules "$OUT/submodules.json" '{schema_version:1,repository:$repository,ref:$ref,commit:$commit,tree:$tree,files:.,submodules:$submodules[0]}' "$OUT/files.jsonl" > "$OUT/snapshot.json"
rm "$OUT/paths.list" "$OUT/files.jsonl" "$OUT/submodules.jsonl" "$OUT/submodules.json"
printf '[snapshot] commit=%s files=%s submodules=%s archive_bytes=%s\n' "$(git rev-parse HEAD)" "$(jq '.files|length' "$OUT/snapshot.json")" "$(jq '.submodules|length' "$OUT/snapshot.json")" "$(wc -c < "$OUT/source.tar.gz" | tr -d ' ')"
