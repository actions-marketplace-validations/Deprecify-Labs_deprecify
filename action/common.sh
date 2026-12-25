# shellcheck shell=bash
# What the Action's scripts share: how Deprecify is started, a provider's kit, and the comment.

# Pinned to a release tag (@v2.0.0), the Action's own copy has no git history to read its
# version from, so the tag gives it.
if [[ "${ACTION_REF:-}" =~ ^v([0-9]+\.[0-9]+\.[0-9]+)$ ]]; then
  export SETUPTOOLS_SCM_PRETEND_VERSION="${BASH_REMATCH[1]}"
fi
# From this checkout, or what DEPRECIFY_SOURCE names, such as a PyPI release, for a copy of
# these scripts published from another repository.
deprecify() {
  uvx --quiet --from "${DEPRECIFY_SOURCE:-$GITHUB_ACTION_PATH}" deprecify "$@" ${kit[@]+"${kit[@]}"}
}

kit=()  # a provider's migration kit: TOML data, read by Deprecify, never run
fetch_kit() {
  if [[ -n "${INPUT_KIT:-}" ]]; then
    curl --fail --silent --show-error --location --proto '=https' "$INPUT_KIT" -o "$RUNNER_TEMP/kit.toml"
    kit=(--kit "$RUNNER_TEMP/kit.toml")
  fi
}

# The pull request's one comment: written the first time, and brought up to date after that.
keep_one_comment() {
  [[ "$INPUT_COMMENT" == "true" && -n "${PR_NUMBER:-}" ]] || return 0
  local marker existing
  marker="<!-- deprecify -->"
  { echo "$marker"; cat "$1"; } > "$RUNNER_TEMP/comment.md"
  existing=$(gh api "repos/$GITHUB_REPOSITORY/issues/$PR_NUMBER/comments" --paginate \
    --jq ".[] | select(.body | startswith(\"$marker\")) | .id" | awk 'NR == 1') || existing=""
  if [[ -n "$existing" ]]; then
    gh api -X PATCH "repos/$GITHUB_REPOSITORY/issues/comments/$existing" -F "body=@$RUNNER_TEMP/comment.md" \
      > /dev/null || echo "::warning::Deprecify couldn't update its comment (pull-requests: write?)"
  else
    gh pr comment "$PR_NUMBER" --body-file "$RUNNER_TEMP/comment.md" \
      || echo "::warning::Deprecify couldn't comment (pull-requests: write?)"
  fi
}
