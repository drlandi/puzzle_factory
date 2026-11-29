#!/usr/bin/env bash
# Keeps the cost log between GitHub Actions runs on a dedicated branch called "cost-log".
# That branch is NOT covered by the "protect main" ruleset, so workflows can push to it.
#
#   scripts/cost_log.sh fetch <dir>             clone (or create) the cost-log branch into <dir>
#   scripts/cost_log.sh publish <dir> <message> commit and push the csv files in <dir>, if anything changed
#
# Environment: GITHUB_TOKEN and GITHUB_REPOSITORY are set by Actions.
# COST_LOG_REMOTE overrides the remote URL (used by the tests in tests/factory/test_cost_log_script.py).
set -euo pipefail

branch="cost-log"
remote="${COST_LOG_REMOTE:-${GITHUB_SERVER_URL:-https://github.com}/${GITHUB_REPOSITORY:-}.git}"

auth=()
if [ -n "${GITHUB_TOKEN:-}" ]; then
  encoded="$(printf 'x-access-token:%s' "$GITHUB_TOKEN" | base64 -w0)"
  auth=(-c "http.extraheader=AUTHORIZATION: basic ${encoded}")
fi

git_remote() {
  git ${auth[@]+"${auth[@]}"} "$@"
}

command="${1:-}"
dir="${2:-}"
if [ -z "$command" ] || [ -z "$dir" ]; then
  echo "usage: $0 fetch <dir> | publish <dir> <message>" >&2
  exit 2
fi

case "$command" in
  fetch)
    rm -rf "$dir"
    if git_remote ls-remote --exit-code --heads "$remote" "$branch" >/dev/null 2>&1; then
      git_remote clone --quiet --depth 1 --branch "$branch" "$remote" "$dir"
    else
      git init --quiet --initial-branch "$branch" "$dir"
      git -C "$dir" remote add origin "$remote"
    fi
    ;;
  publish)
    message="${3:-update cost log}"
    git -C "$dir" add -A
    if git -C "$dir" diff --cached --quiet; then
      echo "cost log unchanged"
      exit 0
    fi
    git -C "$dir" -c user.name="puzzle-factory-bot" \
      -c user.email="puzzle-factory-bot@users.noreply.github.com" commit --quiet -m "$message"
    git -C "$dir" ${auth[@]+"${auth[@]}"} push --quiet origin "HEAD:${branch}"
    ;;
  *)
    echo "unknown command: $command" >&2
    exit 2
    ;;
esac
