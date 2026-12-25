#!/usr/bin/env bash
# The Action's migrate mode: one branch and one pull request per recipe, never merged.
set -euo pipefail
# shellcheck source=action/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
fetch_kit
cd "$GITHUB_WORKSPACE"

base="${INPUT_BASE:-$(gh repo view --json defaultBranchRef --jq .defaultBranchRef.name)}"
git fetch --quiet origin "$base"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
recipes="$INPUT_RECIPES"
if [[ -z "$recipes" ]]; then
  recipes=$(deprecify migrate "$INPUT_PATH" --json | jq -r '[.changes[].recipes[]] | unique | .[]')
fi
verify=()
[[ "$INPUT_VERIFY" == "true" ]] && verify=(--verify)

urls=()
for recipe in $recipes; do
  branch="deprecify/$recipe"
  body="$RUNNER_TEMP/pr-$recipe.md"
  git checkout --quiet -B "$branch" "origin/$base"
  deprecify migrate "$INPUT_PATH" -r "$recipe" ${verify[@]+"${verify[@]}"} --apply -f markdown -o "$body" \
    || [[ $? -eq 1 ]]  # 1: a change broke a test, and what passed is applied; 2: an error
  if [[ -z "$(git status --porcelain)" ]]; then
    echo "::notice::$recipe: nothing to change, or every change broke a test"
    continue
  fi
  # awk reads the whole list: stopping early would end deprecify with SIGPIPE under pipefail
  title="Deprecify: $(deprecify migrate --list | awk -v id="$recipe" '$0 == id && !done { getline; sub(/^ +/, ""); print; done = 1 }')"
  git add -A
  git commit --quiet -m "$title"
  git push --quiet --force origin "$branch"
  url=$(gh pr list --head "$branch" --state open --json url --jq '.[0].url // empty')
  if [[ -n "$url" ]]; then
    gh pr edit "$url" --title "$title" --body-file "$body" > /dev/null
  else
    url=$(gh pr create --base "$base" --head "$branch" --title "$title" --body-file "$body")
  fi
  urls+=("$url")
done
git checkout --quiet "origin/$base"
echo "pull-requests=${urls[*]:-}" >> "$GITHUB_OUTPUT"
