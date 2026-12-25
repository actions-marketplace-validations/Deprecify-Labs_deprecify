#!/usr/bin/env bash
# The Action's check mode with `audit: true`: every kind of problem, as SARIF for code scanning, a
# job summary, one HTML file, and one pull request comment that says what the pull request adds.
set -euo pipefail
# shellcheck source=action/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
fetch_kit
out="$RUNNER_TEMP"

# The same folder as it is on the branch that the pull request goes into. Its code isn't run.
since=()
if [[ -n "${PR_NUMBER:-}" && "${BASE_SHA:-}" =~ ^[0-9a-f]{40,64}$ ]]; then
  top=$(git -C "$INPUT_PATH" rev-parse --show-toplevel)
  inside=$(git -C "$INPUT_PATH" rev-parse --show-prefix)
  if git -C "$top" fetch --quiet --depth=1 origin "$BASE_SHA" \
    && git -C "$top" -c core.hooksPath=/dev/null worktree add --quiet --detach "$out/deprecify-base" "$BASE_SHA" \
    && deprecify audit "$out/deprecify-base/$inside" --output "$out/deprecify-base.json"; then
    since=(--since "$out/deprecify-base.json")
  else
    echo "::notice::Deprecify couldn't read the branch this goes into, so everything is listed."
  fi
  git -C "$top" worktree remove --force "$out/deprecify-base" 2> /dev/null || true
fi

code=0
args=(audit "$INPUT_PATH" ${since[@]+"${since[@]}"} --output "$out/deprecify.sarif"
  --output "$out/deprecify.md" --output "$out/deprecify.json" --output "$out/deprecify.html")
[[ -n "$INPUT_FAIL_ON" ]] && args+=(--fail-on "$INPUT_FAIL_ON")
deprecify "${args[@]}" || code=$?
if [[ $code -gt 1 ]]; then exit "$code"; fi  # 2: bad input, not a finding
echo "$code" > "$out/deprecify-exit"

cat "$out/deprecify.md" >> "$GITHUB_STEP_SUMMARY"
# The path has forward slashes on Windows too: a later Bash step would lose the other kind
{
  echo "findings=$(jq '.problems | length' "$out/deprecify.json")"
  echo "score=$(jq '.score.now' "$out/deprecify.json")"
  echo "report=${out//\\//}/deprecify.html"
} >> "$GITHUB_OUTPUT"
keep_one_comment "$out/deprecify.md"
