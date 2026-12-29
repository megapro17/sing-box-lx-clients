#!/usr/bin/env bash
# Publish or update a GitHub Release, retrying transient GitHub API failures.
#
# Usage: publish_release.sh <tag> <title> <prerelease:true|false> <assets_dir> <notes_file>
set -euo pipefail

if [ "$#" -ne 5 ]; then
  echo "usage: $0 <tag> <title> <prerelease> <assets_dir> <notes_file>" >&2
  exit 2
fi

tag="$1"
title="$2"
prerelease="$3"
assets_dir="$4"
notes_file="$5"
: "${GH_TOKEN:?GH_TOKEN is required}"

retry() {
  local description="$1"
  shift
  local attempt
  for attempt in 1 2 3 4 5; do
    if "$@"; then
      return 0
    fi
    if [ "$attempt" -eq 5 ]; then
      echo "::error::${description} failed after ${attempt} attempts" >&2
      return 1
    fi
    echo "::warning::${description} failed (attempt ${attempt}), retrying..." >&2
    sleep $((attempt * 5))
  done
}

edit_args=(--title "$title" --notes-file "$notes_file" --prerelease="$prerelease")

if gh release view "$tag" >/dev/null 2>&1; then
  retry "Update release ${tag}" gh release edit "$tag" "${edit_args[@]}"
else
  # Create can race with a previous partial/retried run; edit handles that case.
  if ! retry "Create release ${tag}" gh release create "$tag" "${edit_args[@]}"; then
    retry "Update release ${tag}" gh release edit "$tag" "${edit_args[@]}"
  fi
fi

# --clobber makes the whole upload idempotent, so retrying after a 502/Unicorn
# response re-uploads files safely and completes a partially uploaded release.
retry "Upload release assets for ${tag}" \
  gh release upload "$tag" "$assets_dir"/* --clobber

expected=$(mktemp)
actual=$(mktemp)
trap 'rm -f "$expected" "$actual"' EXIT
find "$assets_dir" -maxdepth 1 -type f -printf '%f\n' | LC_ALL=C sort > "$expected"
gh release view "$tag" --json assets --jq '.assets[].name' | LC_ALL=C sort > "$actual"
missing=$(LC_ALL=C comm -23 "$expected" "$actual")
if [ -n "$missing" ]; then
  echo "::error::Release ${tag} is missing assets after upload:" >&2
  echo "$missing" >&2
  exit 1
fi
echo "Release ${tag} published with $(wc -l < "$expected") assets."
