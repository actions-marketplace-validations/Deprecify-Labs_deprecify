#!/usr/bin/env bash
# The Action's check mode: SARIF for code scanning, a job summary, one pull request comment.
set -euo pipefail
# shellcheck source=action/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
fetch_kit
out="$RUNNER_TEMP"

code=0
args=(check "$INPUT_PATH" --format sarif --output "$out/deprecify.sarif")
[[ -n "$INPUT_FAIL_ON" ]] && args+=(--fail-on "$INPUT_FAIL_ON")
deprecify "${args[@]}" || code=$?
if [[ $code -gt 1 ]]; then exit "$code"; fi  # 2: bad input, not a finding
echo "$code" > "$out/deprecify-exit"

deprecify check "$INPUT_PATH" --format markdown --output "$out/deprecify.md"
cat "$out/deprecify.md" >> "$GITHUB_STEP_SUMMARY"
echo "findings=$(deprecify check "$INPUT_PATH" --json | jq '.findings | length')" >> "$GITHUB_OUTPUT"

keep_one_comment "$out/deprecify.md"
