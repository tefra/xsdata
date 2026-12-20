#!/usr/bin/env bash
# Build the PR comment from the diffs output-diff.sh saved, one <label>.diff per suite.
# Usage: output-comment.sh <dir> <run-url>
set -euo pipefail

dir=$1
run_url=$2
# GitHub rejects comments over 65536 characters
budget=60000
max_lines=300

shopt -s nullglob
files=("$dir"/*.diff)

body="<!-- suite-outputs -->
### Suite output changes
"
if ((${#files[@]} == 0)); then
  printf '%s\nNo suite output changes in the [latest run](%s).\n' "$body" "$run_url"
  exit 0
fi

body+="
Output changes don't fail CI. Check each one is expected. From the [latest run]($run_url).
"
for file in "${files[@]}"; do
  label=$(basename "$file" .diff | tr -cd 'A-Za-z0-9_.-')
  changed=$(grep -c '^diff --git' "$file" || true)
  lines=$(wc -l <"$file" | tr -d ' ')

  # A fence inside a diff line would end the code block early
  diff=$(head -n "$max_lines" "$file" | sed -E 's/^( {0,3})(`{3,})/\1\\\2/')
  note=""
  if ((lines > max_lines)); then
    note="Showing $max_lines of $lines lines."
  fi
  section="
<details><summary><b>$label</b>: $changed files</summary>

\`\`\`diff
$diff
\`\`\`
$note
</details>
"
  if ((${#body} + ${#section} > budget)); then
    section="
<b>$label</b>: $changed files, no room in this comment, see the diff in the [run summary]($run_url).
"
  fi
  body+=$section
done

printf '%s' "$body"
