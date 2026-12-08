#!/usr/bin/env bash
set -Eeuo pipefail
ARCHIVE="" MANIFEST="" ARTIFACT="" OUTPUT="" REPLACE=0 SELF_TEST=0 ART_TMP="" TMP=""
usage(){ cat <<'USAGE'
Usage: fetch_repo_snapshot.sh --artifact downloaded-artifact.zip --output DIR [--replace]
       fetch_repo_snapshot.sh --archive snapshot.tar.gz --manifest snapshot.json --output DIR [--replace]
       fetch_repo_snapshot.sh --self-test
Installs a latest-commit source mirror. It contains no Git history.
USAGE
}
fail(){ printf 'ERROR: %s\n' "$*" >&2; exit 2; }
need(){ command -v "$1" >/dev/null 2>&1 || fail "Required utility missing: $1"; }
valid_path(){
 local p="$1" part
 [[ -n "$p" && "$p" != /* && "$p" != *'\'* && "$p" != *$'\t'* && "$p" != *$'\n'* ]] || return 1
 IFS='/' read -r -a parts <<< "$p"
 for part in "${parts[@]}"; do [[ -n "$part" && "$part" != . && "$part" != .. ]] || return 1; done
}
while (($#)); do case "$1" in
 --artifact) (($#>=2))||fail '--artifact requires a path'; ARTIFACT="$2"; shift 2;;
 --archive) (($#>=2))||fail '--archive requires a path'; ARCHIVE="$2"; shift 2;;
 --manifest) (($#>=2))||fail '--manifest requires a path'; MANIFEST="$2"; shift 2;;
 --output) (($#>=2))||fail '--output requires a path'; OUTPUT="$2"; shift 2;;
 --replace) REPLACE=1; shift;;
 --self-test) SELF_TEST=1; shift;;
 -h|--help) usage; exit 0;;
 *) fail "Unknown option: $1";;
esac; done
if ((SELF_TEST)); then
 need git; need jq; need tar
 T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
 S="$T/source"; mkdir -p "$S/docs/sub dir"
 git -C "$S" init -q; git -C "$S" config user.name Fixture; git -C "$S" config user.email fixture@example.invalid
 printf '# fixture\n' > "$S/README.md"; printf 'exec\n' > "$S/docs/sub dir/check.sh"; chmod 755 "$S/docs/sub dir/check.sh"
 git -C "$S" add .; git -C "$S" commit -q -m fixture
 git -C "$S" ls-files -z > "$T/paths"; tar -C "$S" -czf "$T/source.tar.gz" --null -T "$T/paths"
 : > "$T/files.jsonl"
 while IFS= read -r -d '' rec; do
  meta="${rec%%$'\t'*}"; path="${rec#*$'\t'}"; read -r mode type sha <<< "$meta"
  size="$(git -C "$S" cat-file -s "$sha")"
  jq -cn --arg path "$path" --arg mode "$mode" --arg blob_sha "$sha" --argjson size "$size" '{path:$path,mode:$mode,blob_sha:$blob_sha,size:$size}' >> "$T/files.jsonl"
 done < <(git -C "$S" ls-tree -r -z HEAD)
 jq -s --arg repository fixture/repo --arg ref fixture --arg commit "$(git -C "$S" rev-parse HEAD)" --arg tree "$(git -C "$S" rev-parse HEAD^{tree})" '{schema_version:1,repository:$repository,ref:$ref,commit:$commit,tree:$tree,files:.}' "$T/files.jsonl" > "$T/snapshot.json"
 bash "$0" --archive "$T/source.tar.gz" --manifest "$T/snapshot.json" --output "$T/mirror"
 cmp "$S/README.md" "$T/mirror/README.md"; cmp "$S/docs/sub dir/check.sh" "$T/mirror/docs/sub dir/check.sh"
 [[ -x "$T/mirror/docs/sub dir/check.sh" ]] || fail 'Executable mode lost'
 bash "$0" --archive "$T/source.tar.gz" --manifest "$T/snapshot.json" --output "$T/mirror" --replace
 printf 'Snapshot installer self-test passed (content, spaces, executable mode, replacement).\n'
 exit 0
fi
[[ -n "$OUTPUT" ]] || { usage >&2; exit 2; }
if [[ -n "$ARTIFACT" ]]; then
 need unzip
 [[ -f "$ARTIFACT" && ! -L "$ARTIFACT" ]] || fail "Artifact missing or symlink: $ARTIFACT"
 ART_TMP="$(mktemp -d)"
 unzip -Z1 "$ARTIFACT" | LC_ALL=C sort > "$ART_TMP/members"
 printf '%s\n' snapshot.json source.tar.gz | LC_ALL=C sort > "$ART_TMP/expected"
 cmp -s "$ART_TMP/members" "$ART_TMP/expected" || fail 'Artifact must contain exactly snapshot.json and source.tar.gz'
 unzip -p "$ARTIFACT" source.tar.gz > "$ART_TMP/source.tar.gz"
 unzip -p "$ARTIFACT" snapshot.json > "$ART_TMP/snapshot.json"
 ARCHIVE="$ART_TMP/source.tar.gz"
 MANIFEST="$ART_TMP/snapshot.json"
fi
[[ -n "$ARCHIVE" && -n "$MANIFEST" ]] || { usage >&2; exit 2; }
need jq; need tar; need git; need sort
[[ -f "$ARCHIVE" && ! -L "$ARCHIVE" ]] || fail "Archive missing or symlink: $ARCHIVE"
[[ -f "$MANIFEST" && ! -L "$MANIFEST" ]] || fail "Manifest missing or symlink: $MANIFEST"
jq -e '.schema_version==1 and (.repository|type=="string" and length>0) and (.ref|type=="string" and length>0) and (.commit|test("^[0-9a-f]{40}$")) and (.tree|test("^[0-9a-f]{40}$")) and (.files|type=="array" and length>0) and all(.files[]; (.path|type=="string" and length>0 and (startswith("/")|not) and (contains("\\")|not) and (contains("\t")|not) and (contains("\n")|not) and (split("/")|all(.[]; .!="" and .!="." and .!=".."))) and (.mode=="100644" or .mode=="100755") and (.blob_sha|test("^[0-9a-f]{40}$")) and (.size|type=="number" and .>=0)) and ([.files[].path]|length)==([.files[].path]|unique|length)' "$MANIFEST" >/dev/null || fail 'Malformed or unsafe snapshot manifest'
PARENT="$(dirname -- "$OUTPUT")"; mkdir -p "$PARENT"; PARENT="$(cd "$PARENT" && pwd -P)"; BASE="$(basename -- "$OUTPUT")"; TARGET="$PARENT/$BASE"
[[ "$BASE" != . && "$BASE" != .. && ! -L "$TARGET" ]] || fail 'Unsafe output path'
if [[ -e "$TARGET" ]]; then ((REPLACE)) || fail "Output exists; use --replace: $TARGET"; [[ -d "$TARGET" && -f "$TARGET/_snapshot_manifest.json" ]] || fail 'Refusing to replace non-snapshot directory'; fi
TMP="$(mktemp -d "$PARENT/.$BASE.snapshot.XXXXXX")"; STAGE="$TMP/tree"; mkdir -p "$STAGE"
cleanup(){ [[ -z "$TMP" ]] || rm -rf -- "$TMP"; [[ -z "$ART_TMP" ]] || rm -rf -- "$ART_TMP"; }
trap cleanup EXIT
tar -tzf "$ARCHIVE" > "$TMP/archive.list" || fail 'Cannot list archive'
jq -r '.files[].path' "$MANIFEST" | LC_ALL=C sort > "$TMP/manifest.list"; LC_ALL=C sort "$TMP/archive.list" > "$TMP/archive.sorted"
cmp -s "$TMP/manifest.list" "$TMP/archive.sorted" || fail 'Archive members differ from manifest'
tar -xzf "$ARCHIVE" -C "$STAGE" --no-same-owner --no-same-permissions || fail 'Extraction failed'
COUNT=0
while IFS=$'\t' read -r path mode sha size; do
 valid_path "$path" || fail "Unsafe path: $path"; FILE="$STAGE/$path"
 [[ -f "$FILE" && ! -L "$FILE" ]] || fail "Missing/non-regular file: $path"
 ACTUAL="$(git hash-object "$FILE")"; [[ "$ACTUAL" == "$sha" ]] || fail "Git blob mismatch: $path"
 ACTUAL_SIZE="$(wc -c < "$FILE" | tr -d ' ')"; [[ "$ACTUAL_SIZE" == "$size" ]] || fail "Size mismatch: $path"
 if [[ "$mode" == 100755 ]]; then chmod 755 "$FILE"; else chmod 644 "$FILE"; fi
 COUNT=$((COUNT+1))
done < <(jq -r '.files[]|[.path,.mode,.blob_sha,.size]|@tsv' "$MANIFEST")
ACTUAL_COUNT="$(find "$STAGE" -type f | wc -l | tr -d ' ')"; [[ "$ACTUAL_COUNT" == "$COUNT" ]] || fail "File count mismatch: $ACTUAL_COUNT/$COUNT"
cp "$MANIFEST" "$STAGE/_snapshot_manifest.json"
BACKUP=""
if [[ -e "$TARGET" ]]; then BACKUP="$PARENT/.$BASE.previous.$$"; mv "$TARGET" "$BACKUP"; fi
if ! mv "$STAGE" "$TARGET"; then [[ -z "$BACKUP" ]] || mv "$BACKUP" "$TARGET"; fail 'Atomic install failed'; fi
[[ -z "$BACKUP" ]] || rm -rf "$BACKUP"
printf 'Installed %s files from %s@%s\nSnapshot: %s\n' "$COUNT" "$(jq -r '.repository' "$MANIFEST")" "$(jq -r '.commit' "$MANIFEST")" "$TARGET"
