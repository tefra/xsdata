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

echo "::warning title=$label output changed::$message, see the job summary"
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
} >>"${GITHUB_STEP_SUMMARY:-/dev/stdout}"
