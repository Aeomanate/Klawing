#!/usr/bin/env bash
set -Eeuo pipefail
# Authenticated GitHub Connector calls are the network transport. This script
# validates their Git Data API responses and materializes the verified tree.
ACTION="${1:-help}"; (($#)) && shift || true
REPO="Aeomanate/Klawing"; REF="main"; COMMIT_JSON=""; TREE_JSON=""; BUNDLE=""; INPUT=""; OUTPUT=""
usage(){ cat <<'USAGE'
Usage:
  fetch_repo_snapshot.sh prepare --commit-json FILE --tree-json FILE [--repo OWNER/NAME] [--ref REF] --bundle DIR
  fetch_repo_snapshot.sh ingest --bundle DIR --input BLOB_RESPONSES.jsonl
  fetch_repo_snapshot.sh status --bundle DIR
  fetch_repo_snapshot.sh materialize --bundle DIR --output DIR

Use the GitHub Connector for GET /git/ref/heads/{branch}, /git/commits/{sha},
/git/trees/{tree_sha}?recursive=1 and mcp__GitHub__fetch_blob for each SHA in blob_requests.tsv.
The Connector applies its linked credential. This script has no network client
and never receives, reads, exports or logs the Connector token.
USAGE
}
fail(){ printf 'ERROR: %s\n' "$*" >&2; exit 2; }
need(){ command -v "$1" >/dev/null 2>&1 || fail "Required utility missing: $1"; }
parse(){
 while (($#)); do case "$1" in
  --repo) (($#>=2))||fail '--repo requires a value'; REPO="$2"; shift 2;;
  --ref) (($#>=2))||fail '--ref requires a value'; REF="$2"; shift 2;;
  --commit-json) (($#>=2))||fail '--commit-json requires a value'; COMMIT_JSON="$2"; shift 2;;
  --tree-json) (($#>=2))||fail '--tree-json requires a value'; TREE_JSON="$2"; shift 2;;
  --bundle) (($#>=2))||fail '--bundle requires a value'; BUNDLE="$2"; shift 2;;
  --input) (($#>=2))||fail '--input requires a value'; INPUT="$2"; shift 2;;
  --output) (($#>=2))||fail '--output requires a value'; OUTPUT="$2"; shift 2;;
  -h|--help) usage; exit 0;;
  *) fail "Unknown argument: $1";; esac; done
}
valid_sha(){ [[ "$1" =~ ^[0-9a-f]{40}$ ]]; }
valid_path(){
 local p="$1" part
 [[ -n "$p" && "$p" != /* && "$p" != *'\'* && "$p" != *$'\t'* && "$p" != *$'\n'* ]] || return 1
 [[ "$p" != _snapshot_manifest.json && "$p" != .connector_snapshot.json ]] || return 1
 IFS='/' read -r -a parts <<< "$p"
 for part in "${parts[@]}"; do [[ -n "$part" && "$part" != . && "$part" != .. ]] || return 1; done
}
case "$ACTION" in
 prepare)
  parse "$@"; need jq
  [[ -f "$COMMIT_JSON" && -f "$TREE_JSON" && -n "$BUNDLE" ]] || fail 'prepare requires commit JSON, tree JSON and --bundle'
  [[ "$REPO" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || fail "Invalid repository: $REPO"
  mkdir -p "$BUNDLE"; [[ ! -L "$BUNDLE" ]] || fail 'Refusing symlink bundle'
  BUNDLE="$(cd "$BUNDLE" && pwd -P)"; [[ "$BUNDLE" != / ]] || fail 'Refusing filesystem root'
  [[ -z "$(find "$BUNDLE" -mindepth 1 -print -quit)" ]] || fail "Bundle must be empty: $BUNDLE"
  COMMIT_SHA="$(jq -r '.sha // empty' "$COMMIT_JSON")"
  COMMIT_TREE="$(jq -r '.tree.sha // empty' "$COMMIT_JSON")"
  TREE_SHA="$(jq -r '.sha // empty' "$TREE_JSON")"
  valid_sha "$COMMIT_SHA" || fail 'Invalid commit SHA in Connector response'
  valid_sha "$COMMIT_TREE" || fail 'Invalid commit root tree SHA'
  [[ "$TREE_SHA" == "$COMMIT_TREE" ]] || fail "Commit/tree mismatch: $COMMIT_TREE != $TREE_SHA"
  jq -e '.truncated == false and (.tree | type == "array")' "$TREE_JSON" >/dev/null || fail 'Recursive tree is truncated, unmarked or malformed'
  jq -e 'all(.tree[]; (.type == "blob" or .type == "tree") and (.path | type == "string") and (.sha | test("^[0-9a-f]{40}$")))' "$TREE_JSON" >/dev/null || fail 'Tree contains malformed entries or submodules'
  jq -e 'all(.tree[] | select(.type == "blob"); .mode == "100644" or .mode == "100755")' "$TREE_JSON" >/dev/null || fail 'Tree contains symlink or unsupported blob mode'
  jq -e 'all(.tree[] | select(.type == "tree"); .mode == "040000")' "$TREE_JSON" >/dev/null || fail 'Tree directory entry has an unsupported mode'
  jq -e 'all(.tree[]; (.path | test("[\u0000-\u001f]") | not))' "$TREE_JSON" >/dev/null || fail 'Tree contains control characters in paths'
  jq -e '([.tree[]|select(.type=="blob")|.path]|length)==([.tree[]|select(.type=="blob")|.path]|unique|length)' "$TREE_JSON" >/dev/null || fail 'Duplicate blob paths'
  PREV=""
  while IFS= read -r p; do
   valid_path "$p" || fail "Unsafe/reserved path: $p"
   [[ -z "$PREV" || "$p" != "$PREV/"* ]] || fail "Blob path is also a parent directory: $PREV / $p"
   PREV="$p"
  done < <(jq -r '[.tree[]|select(.type=="blob")|.path]|sort[]' "$TREE_JSON")
  while IFS= read -r p; do valid_path "$p" || fail "Unsafe tree path: $p"; done < <(jq -r '.tree[].path' "$TREE_JSON")
  mkdir -p "$BUNDLE/blobs"; cp -- "$COMMIT_JSON" "$BUNDLE/commit.json"; cp -- "$TREE_JSON" "$BUNDLE/tree.json"
  jq --arg repo "$REPO" --arg ref "$REF" --arg commit "$COMMIT_SHA" --arg tree "$TREE_SHA" \
   '{schema_version:1,repository:$repo,requested_ref:$ref,commit_sha:$commit,tree_sha:$tree,truncated:false,blob_count:([.tree[]|select(.type=="blob")]|length),files:[.tree[]|select(.type=="blob")|{path:.path,mode:.mode,sha:.sha}]}' \
   "$TREE_JSON" > "$BUNDLE/.connector_snapshot.json"
  jq -r '.files|unique_by(.sha)[]|[.path,.sha]|@tsv' "$BUNDLE/.connector_snapshot.json" > "$BUNDLE/blob_requests.tsv"
  printf 'Prepared %s@%s tree=%s files=%s unique_blobs=%s\n' "$REPO" "$COMMIT_SHA" "$TREE_SHA" "$(jq -r '.blob_count' "$BUNDLE/.connector_snapshot.json")" "$(wc -l < "$BUNDLE/blob_requests.tsv" | tr -d ' ')"
  printf 'Call Connector fetch_blob for each SHA in blob_requests.tsv; wrap returned text as JSONL records {sha,encoding:utf-8,content}, then run ingest.\n'
  ;;
 ingest)
  parse "$@"; need jq; need base64
  [[ -n "$BUNDLE" && -f "$BUNDLE/.connector_snapshot.json" && -n "$INPUT" && -f "$INPUT" ]] || fail 'ingest requires --bundle and --input JSONL'
  [[ ! -L "$BUNDLE" ]] || fail 'Refusing symlink bundle'; BUNDLE="$(cd "$BUNDLE" && pwd -P)"
  N=0
  while IFS= read -r line || [[ -n "$line" ]]; do
   [[ -n "$line" ]] || continue
   SHA="$(jq -r '.sha // empty' <<< "$line")"; ENC="$(jq -r '.encoding // empty' <<< "$line")"
   valid_sha "$SHA" && [[ "$ENC" == utf-8 || "$ENC" == base64 ]] || fail "Malformed Connector blob record"
   jq -e --arg sha "$SHA" 'any(.files[];.sha==$sha)' "$BUNDLE/.connector_snapshot.json" >/dev/null || fail "Unexpected blob SHA: $SHA"
   if [[ "$ENC" == base64 ]]; then CONTENT64="$(jq -r '.content // empty' <<< "$line" | tr -d '\r\n')"; else CONTENT64="$(jq -j '.content // empty' <<< "$line" | base64 | tr -d '\r\n')"; fi
   printf '%s' "$CONTENT64" | base64 -d >/dev/null 2>&1 || fail "Invalid blob payload: $SHA"
   jq -cn --arg sha "$SHA" --arg content "$CONTENT64" '{sha:$sha,encoding:"base64",content:$content}' > "$BUNDLE/blobs/$SHA.json.tmp"
   mv "$BUNDLE/blobs/$SHA.json.tmp" "$BUNDLE/blobs/$SHA.json"
   N=$((N+1)); printf 'ingested %s\n' "$SHA"
  done < "$INPUT"
  MISSING="$(jq -r '[.files[].sha]|unique[]' "$BUNDLE/.connector_snapshot.json" | while read -r s; do [[ -s "$BUNDLE/blobs/$s.json" ]] || echo "$s"; done | wc -l | tr -d ' ')"
  printf 'Ingested %s responses; missing unique blobs=%s\n' "$N" "$MISSING"
  ;;
 status)
  parse "$@"; need jq
  [[ -n "$BUNDLE" && -f "$BUNDLE/.connector_snapshot.json" ]] || fail 'status requires --bundle'
  [[ ! -L "$BUNDLE" ]] || fail 'Refusing symlink bundle'
  BUNDLE="$(cd "$BUNDLE" && pwd -P)"
  E="$(jq -r '[.files[].sha]|unique|length' "$BUNDLE/.connector_snapshot.json")"
  P="$(jq -r '[.files[].sha]|unique[]' "$BUNDLE/.connector_snapshot.json" | while read -r s; do [[ -s "$BUNDLE/blobs/$s.json" ]] && echo "$s"; done | wc -l | tr -d ' ')"
  printf 'Connector blobs present: %s/%s\n' "$P" "$E"; [[ "$P" == "$E" ]] || exit 1
  ;;
 materialize)
  parse "$@"; need jq; need base64; need git
  [[ -n "$BUNDLE" && -f "$BUNDLE/.connector_snapshot.json" && -n "$OUTPUT" ]] || fail 'materialize requires --bundle and --output'
  [[ ! -L "$BUNDLE" && ! -L "$OUTPUT" ]] || fail 'Refusing symlink bundle/output'
  BUNDLE="$(cd "$BUNDLE" && pwd -P)"; mkdir -p "$OUTPUT"; ROOT="$(cd "$OUTPUT" && pwd -P)"
  [[ "$ROOT" != / ]] || fail 'Refusing filesystem root'
  case "$ROOT/" in "$BUNDLE/"*) fail 'Output cannot be inside bundle';; esac
  case "$BUNDLE/" in "$ROOT/"*) fail 'Output cannot contain bundle';; esac
  [[ -z "$(find "$ROOT" -mindepth 1 -print -quit)" ]] || fail "Output must be empty: $ROOT"
  jq -e '.schema_version==1 and .truncated==false and (.commit_sha|test("^[0-9a-f]{40}$")) and (.tree_sha|test("^[0-9a-f]{40}$"))' "$BUNDLE/.connector_snapshot.json" >/dev/null || fail 'Invalid Connector manifest'
  E="$(jq -r '[.files[].sha]|unique|length' "$BUNDLE/.connector_snapshot.json")"
  P="$(jq -r '[.files[].sha]|unique[]' "$BUNDLE/.connector_snapshot.json" | while read -r s; do [[ -s "$BUNDLE/blobs/$s.json" ]] && echo "$s"; done | wc -l | tr -d ' ')"
  [[ "$P" == "$E" ]] || fail "Incomplete blob bundle: $P/$E"
  CLEAN=1; cleanup(){ [[ "$CLEAN" == 1 ]] && find "$ROOT" -mindepth 1 -delete; }; trap cleanup EXIT
  RECORDS="$ROOT/.snapshot-records.jsonl"; : > "$RECORDS"; COUNT=0; BYTES=0
  while IFS=$'\t' read -r path mode sha; do
   valid_path "$path" && valid_sha "$sha" || fail "Unsafe path/SHA: $path"
   [[ "$mode" == 100644 || "$mode" == 100755 ]] || fail "Unsupported mode: $path ($mode)"
   BLOB="$BUNDLE/blobs/$sha.json"
   [[ "$(jq -r '.sha // empty' "$BLOB")" == "$sha" && "$(jq -r '.encoding // empty' "$BLOB")" == base64 ]] || fail "Blob response metadata mismatch: $path"
   DEST="$ROOT/$path"; mkdir -p "$(dirname "$DEST")"
   jq -r '.content' "$BLOB" | tr -d '\r\n' | base64 -d > "$DEST.tmp"
   ACTUAL="$(git hash-object "$DEST.tmp")"; [[ "$ACTUAL" == "$sha" ]] || fail "Git blob SHA mismatch: $path expected=$sha actual=$ACTUAL"
   mv -- "$DEST.tmp" "$DEST"; [[ "$mode" == 100755 ]] && chmod 755 "$DEST" || chmod 644 "$DEST"
   SIZE="$(wc -c < "$DEST" | tr -d ' ')"
   jq -cn --arg path "$path" --arg mode "$mode" --arg sha "$sha" --argjson size "$SIZE" '{path:$path,mode:$mode,blob_sha:$sha,size:$size}' >> "$RECORDS"
   COUNT=$((COUNT+1)); BYTES=$((BYTES+SIZE)); printf 'verified %s (%s bytes)\n' "$path" "$SIZE"
  done < <(jq -r '.files[]|[.path,.mode,.sha]|@tsv' "$BUNDLE/.connector_snapshot.json")
  EXPECTED="$(jq -r '.blob_count' "$BUNDLE/.connector_snapshot.json")"; [[ "$COUNT" == "$EXPECTED" ]] || fail "File count mismatch: $COUNT/$EXPECTED"
  jq -s --slurpfile src "$BUNDLE/.connector_snapshot.json" --arg at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" --argjson count "$COUNT" --argjson bytes "$BYTES" \
   '{repository:$src[0].repository,requested_ref:$src[0].requested_ref,commit:$src[0].commit_sha,tree:$src[0].tree_sha,retrieved_at_utc:$at,file_count:$count,total_bytes:$bytes,files:.,snapshot_type:"Connector Git Data API snapshot; no Git history"}' \
   "$RECORDS" > "$ROOT/_snapshot_manifest.json.tmp"
  mv "$ROOT/_snapshot_manifest.json.tmp" "$ROOT/_snapshot_manifest.json"; rm -f "$RECORDS"; CLEAN=0; trap - EXIT
  printf 'Materialized %s files (%s bytes)\nManifest: %s/_snapshot_manifest.json\n' "$COUNT" "$BYTES" "$ROOT"
  ;;
 help|-h|--help) usage;;
 *) fail "Unknown action: $ACTION";;
esac
