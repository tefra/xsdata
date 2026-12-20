#!/usr/bin/env bash
# Report generated output changes in a suite checkout without failing the job.
# Usage: output-diff.sh <repo> <label> <pathspec>...
set -euo pipefail

repo=$1
label=$2
shift 2

# Count new, untracked modules as changes too
git -C "$repo" add --intent-to-add --all -- "$@"
files=$(git -C "$repo" diff --name-only -- "$@")
if [[ -z "$files" ]]; then
  echo "No $label output changes"
  exit 0
fi

total=$(wc -l <<<"$files" | tr -d ' ')
models=$(grep -c '/models/' <<<"$files" || true)
outputs=$((total - models))
message="$models generated models and $outputs outputs changed"

# Saved for the PR comment, see suite-outputs.yml
if [[ -n "${OUTPUT_DIFF_DIR:-}" ]]; then
  mkdir -p "$OUTPUT_DIFF_DIR"
  git -C "$repo" diff -- "$@" >"$OUTPUT_DIFF_DIR/$label.diff"
fi

echo "::warning title=$label output changed::$message, see the job summary"
section=$(mktemp)
{
  echo "### $label"
  echo
  echo "$message."
  echo
  echo "<details><summary>Files</summary>"
  echo
  echo '```'
  git -C "$repo" diff --stat=120 -- "$@"
  echo '```'
  echo
  echo "</details>"
  echo
} >"$section"

# Job summaries are capped at 1MiB per step, the diff gets what the file list leaves
budget=$((1000000 - $(wc -c <"$section") - 1000))
{
  echo "<details><summary>Diff</summary>"
  echo
  echo '```diff'
  # A fence inside a diff line would end the code block early
  git -C "$repo" diff -- "$@" |
    LC_ALL=C awk -v max="$budget" '
      { size += length($0) + 1 }
      size > max { cut = 1; next }
      { print }
      END { if (cut) print "... cut, the diff is too large for the job summary" }
    ' |
    sed -E 's/^( {0,3})(`{3,})/\1\\\2/'
  echo '```'
  echo
  echo "</details>"
} >>"$section"
cat "$section" >>"${GITHUB_STEP_SUMMARY:-/dev/stdout}"
